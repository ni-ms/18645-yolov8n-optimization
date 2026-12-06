#!/usr/bin/env python3
"""Fixed-context whole-backing intervention; native execution is ECE006-only."""
import argparse
import collections
import datetime
import hashlib
import json
import math
import mmap
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time
import traceback
import uuid

import support as s

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def condition_key(item):
    return item['variant'], item['input_slot'], item['output_slot']


def grid(config, case):
    size = config['protocol']['pool_size']
    return [{'variant': name, 'input_slot': i,
             'output_slot': None if name == 'opencv_4.12' else o}
            for name in case['operations'] for i in range(size)
            for o in ([None] if name == 'opencv_4.12' else range(size))]


def balanced(items, seed):
    offset = seed % len(items)
    result = items[offset:] + items[:offset]
    return list(reversed(result)) if seed % 2 else result


def schedule(config, case, repeat, case_index):
    """Anchors bracket every grid round; each input/output changes independently."""
    for batch in range(config['protocol']['batches']):
        seed = batch + 11 * case_index + 31 * (repeat - 1)
        for role in ['anchor_before', 'grid', 'anchor_after']:
            items = grid(config, case) if role == 'grid' else [
                {'variant': name, 'input_slot': 0,
                 'output_slot': None if name == 'opencv_4.12' else 0}
                for name in case['operations']]
            for item in balanced(items, seed + (role == 'anchor_after')):
                yield dict(item, batch=batch, role=role,
                           input_page_offset=config['protocol']['input_page_offset'],
                           output_page_offset=None if item['output_slot'] is None else
                           config['protocol']['output_page_offset'])


def count_rows(config):
    return sum((len(grid(config, case)) + 2 * len(case['operations'])) *
               config['protocol']['batches'] for case in config['cases'])


def protected_files():
    paths = list((ROOT / 'results/processed').rglob('*'))
    paths += [ROOT / name for name in [
        'completion.json', 'results/latest_target.txt', 'results/raw/validation_native.json',
        'configs/alignment_rerun.json', 'configs/unstable_rerun.json']]
    return {str(p.relative_to(ROOT)): s.sha(p) for p in sorted(paths) if p.is_file()}


def payload_sha(array):
    return hashlib.sha256(array.tobytes(order='C')).hexdigest()


class Pool:
    """Distinct writable mappings stay live throughout a case; no recycled slots."""
    def __init__(self, np, shape, count, offset, source=None):
        self.mappings, self.arrays, self.records = [], [], []
        size = math.prod(shape) * 4
        page = os.sysconf('SC_PAGE_SIZE')
        mapped = math.ceil((size + offset) / page) * page
        try:
            for slot in range(count):
                mem = mmap.mmap(-1, mapped, flags=mmap.MAP_PRIVATE | mmap.MAP_ANONYMOUS,
                                prot=mmap.PROT_READ | mmap.PROT_WRITE)
                self.mappings.append(mem)
                # Write every mapping page before any measurements (not read-only zero-page prefault).
                touch = np.frombuffer(mem, dtype=np.uint8)
                touch.fill(0)
                base = int(touch.ctypes.data)
                del touch
                array = np.ndarray(shape, dtype=np.float32, buffer=mem, offset=offset)
                if source is not None:
                    np.copyto(array, source)
                self.arrays.append(array)
                s.require(int(array.ctypes.data) % page == offset and
                          int(array.ctypes.data) % 64 == offset % 64 and
                          array.flags.c_contiguous, 'Fixed page offset/layout failed.')
                self.records.append(dict(slot=slot, mapping_base=hex(base), mapped_bytes=mapped,
                    allocation_kind='anonymous_private_mmap', **s.address(array)))
        except BaseException:
            self.close()
            raise

    def close(self):
        self.arrays.clear()
        for mapping in self.mappings:
            mapping.close()
        self.mappings.clear()


def disjoint(records):
    spans = sorted((int(a['mapping_base'], 16), int(a['mapping_base'], 16) + a['mapped_bytes'])
                   for a in records)
    return all(a[1] <= b[0] for a, b in zip(spans, spans[1:]))


def worker(out, repeat, config):
    out.mkdir(exist_ok=False)
    os.sched_setaffinity(0, {config['cpu']})
    s.verify(config)
    sys.path.insert(0, str(ROOT / 'tools'))
    import ctypes as ct
    import numpy as np
    import cv2
    from common import Lib, VARIANTS, load_case, make_net, ptr, errors
    from benchmark import environment, calibrate, sample

    cv2.setNumThreads(1)
    cv2.ocl.setUseOpenCL(False)
    s.require(cv2.__version__ == '4.12.0', 'OpenCV version mismatch.')
    lib = Lib(ROOT / 'build/libp2.so')
    native = lib.lib
    s.require(native.p2_has_avx2_fma(), 'Native ISA unavailable.')
    validation = s.read(ROOT / 'results/raw/validation_native.json')['summary']
    s.require(validation['passed'] and validation['real_cases'] == 500 and
              validation['lib_sha256'] == config['binary_sha256'], 'Validated binary mismatch.')
    env = environment(lib)
    loaded = {str(Path(p).relative_to(ROOT)): h for p, h in env['baseline_loaded_libraries'].items()}
    s.require(loaded == config['baseline_library_hashes'], 'Loaded source OpenCV baseline mismatch.')
    native.p2_cycles_open.restype = ct.c_int
    native.p2_cycles_begin.argtypes = [ct.c_int]
    native.p2_cycles_end.argtypes = [ct.c_int, ct.POINTER(ct.c_ulonglong)]
    native.p2_cycles_close.argtypes = [ct.c_int]
    fd = native.p2_cycles_open()
    env.update(repeat=repeat, pid=os.getpid(), project_root=str(ROOT), protocol=config['protocol'], counter_fd_status=fd,
        allocator_environment={k: os.environ.get(k) for k in ['MALLOC_ARENA_MAX', 'MALLOC_PERTURB_', 'LD_PRELOAD']},
        internal_buffer_addresses='Unexposed by unchanged ABI; source weight addresses are not owned-weight addresses.')
    s.save(out / 'environment.json', env)
    s.require(fd >= 0, 'Hardware user cycles unavailable; attempt preserved.')
    s.require(os.sysconf('SC_PAGE_SIZE') == 4096, 'Requires 4096-byte base pages.')
    lookup = {c['case_id']: c for c in s.read(ROOT / 'data/cases/cases.json')}
    ids = {v['name']: v['id'] for v in VARIANTS}
    p = config['protocol']
    accepted = shorts = 0
    try:
        with (out / 'samples.jsonl').open('x', buffering=1) as raw, \
             (out / 'calibration.jsonl').open('x', buffering=1) as calibration, \
             (out / 'output_checks.jsonl').open('x', buffering=1) as checks, \
             (out / 'allocations.jsonl').open('x', buffering=1) as allocations, \
             (out / 'quiet_windows.jsonl').open('x', buffering=1) as qlog, \
             (out / 'input_integrity.jsonl').open('x', buffering=1) as integrity:
            for ci, case in enumerate(config['cases']):
                s.quiet(config['siblings'], config, qlog)
                x, w, bias, reference = load_case(lookup[case['case_id']])
                s.require((x.shape[1], math.prod(x.shape[2:]), w.shape[0]) ==
                          (case['C'], case['S'], case['O']), 'Case shape mismatch.')
                expected_payload = config['input_payload_sha256'][case['case_id']]
                s.require(payload_sha(x) == expected_payload, 'Source input payload mismatch.')
                ctx, net, inputs, outputs = None, None, None, None
                # Closures/temporary ndarray references are released before closing mappings.
                f = xx = yy = actual = None
                try:
                    created = s.stamp()
                    ctx = lib.context(x, w, bias, direct_only=True)
                    net = make_net(x, w, bias)
                    inputs = Pool(np, x.shape, p['pool_size'], p['input_page_offset'], x)
                    outputs = Pool(np, reference.shape, p['pool_size'], p['output_page_offset'])
                    s.require(disjoint(inputs.records + outputs.records), 'Input/output mappings overlap.')
                    identity = {'case_id': case['case_id'], 'native_context_handle': hex(ctx.h),
                        'opencv_python_id': hex(id(net)), 'created_start': created, 'created_end': s.stamp(),
                        'inputs': inputs.records, 'outputs': outputs.records,
                        'input_payload_sha256': expected_payload,
                        'source_weights': s.address(w), 'source_bias': s.address(bias),
                        'physical_pages': 'unobserved', 'owned_context_buffers': 'unexposed'}
                    s.emit(allocations, identity)

                    def operation(item):
                        xx = inputs.arrays[item['input_slot']]
                        if item['variant'] == 'opencv_4.12':
                            def call():
                                net.setInput(xx)
                                return net.forward()
                            return call, xx, None
                        yy = outputs.arrays[item['output_slot']]
                        xp, yp, variant = ptr(xx), ptr(yy), ids[item['variant']]
                        def call():
                            return native.p2_run(ctx.h, xp, yp, variant)
                        return call, xx, yy

                    def check(item, stage):
                        call, check_x, check_y = operation(item)
                        value = call()
                        if item['variant'] == 'opencv_4.12':
                            actual = value
                        else:
                            s.require(value == 0, 'Native output-check call failed.')
                            actual = check_y
                        result = errors(actual, reference)
                        s.emit(checks, dict(case_id=case['case_id'], stage=stage,
                            observed_output_buffer=s.address(actual), **item, **result))
                        s.require(result['passed'], 'Output mismatch; preserve all records.')

                    # Initialize all pairings before the first timed round; pool size stays fixed.
                    for item in grid(config, case):
                        check(item, 'prefault')
                    s.save(out / (case['case_id'] + '-maps-before.json'), {
                        'maps': Path('/proc/self/maps').read_text(),
                        'numa_maps': Path('/proc/self/numa_maps').read_text()})
                    sequence = list(schedule(config, case, repeat, ci))
                    remaining = collections.Counter(condition_key(item) for item in sequence)
                    counts = {}
                    for sequence_index, item in enumerate(sequence):
                        key = condition_key(item)
                        f, xx, yy = operation(item)
                        if key not in counts:
                            check(item, 'before')
                            for _ in range(p['warmup_calls']):
                                f()
                            begin = s.stamp()
                            counts[key] = calibrate(f, p['calibration_target_seconds'])
                            s.emit(calibration, dict(case_id=case['case_id'], **item,
                                start=begin, end=s.stamp(), iterations=counts[key]))
                        for attempt in range(p['duration_retries_max']):
                            for _ in range(p['warmup_calls']):
                                f()
                            n = counts[key]
                            row = s.measured(f, n, native, fd, sample, config['siblings'])
                            duration_ok = row['elapsed_ns'] >= p['minimum_measured_batch_seconds'] * 1e9
                            opencv = item['variant'] == 'opencv_4.12'
                            row.update(case_id=case['case_id'], C=case['C'], S=case['S'], O=case['O'],
                                repeat=repeat, pid=os.getpid(), sequence_index=sequence_index, **item,
                                duration_attempt=attempt, accepted_duration=duration_ok,
                                input_buffer=s.address(xx), output_buffer=None if opencv else s.address(yy),
                                context_id=f'{repeat}:{case["case_id"]}:fixed' + (':opencv' if opencv else ''),
                                context_handle=hex(id(net)) if opencv else hex(ctx.h),
                                context_kind='opencv_python_object' if opencv else 'native_direct_only',
                                output_placement_controlled=not opencv, boundary='public',
                                recurring_alignment_copy=False,
                                allocation_inside_timing=False)
                            row['possible_descheduling'] = row['thread_cpu_ns'] < .98 * row['elapsed_ns']
                            s.emit(raw, row)
                            s.require(row['core_cycles_user'] is not None and
                                      row['counter_running_ratio'] >= .99,
                                      'Invalid hardware cycles; row retained then stopped.')
                            if duration_ok:
                                accepted += 1
                                break
                            shorts += 1
                            counts[key] = max(n + 1, math.ceil(n * p['minimum_measured_batch_seconds'] *
                                1e9 / max(1, row['elapsed_ns']) * 1.25))
                        else:
                            raise RuntimeError('Minimum duration failed; short attempts retained.')
                        remaining[key] -= 1
                        if remaining[key] == 0:
                            check(item, 'after')
                    for slot, array in enumerate(inputs.arrays):
                        digest = payload_sha(array)
                        s.emit(integrity, {'case_id': case['case_id'], 'input_slot': slot,
                            'expected_payload_sha256': expected_payload, 'actual_payload_sha256': digest,
                            'passed': digest == expected_payload})
                        s.require(digest == expected_payload, 'Input changed during case.')
                    # Do not retain the loop's exported mapping view during cleanup.
                    array = None
                    s.require(native.p2_packed_bytes(ctx.h) == 0 and
                              all(native.p2_layout_calls(ctx.h, n) == 0 for n in range(3)),
                              'Direct context unexpectedly packed.')
                    s.save(out / (case['case_id'] + '-maps-after.json'), {
                        'maps': Path('/proc/self/maps').read_text(),
                        'numa_maps': Path('/proc/self/numa_maps').read_text()})
                finally:
                    f = xx = yy = actual = array = None
                    net = None
                    if ctx is not None:
                        ctx.close()
                    if inputs is not None:
                        inputs.close()
                    if outputs is not None:
                        outputs.close()
                print(case['case_id'], 'complete', flush=True)
        s.require(accepted == count_rows(config), 'Incomplete accepted grid.')
        s.save(out / 'complete.json', {'passed': True, 'accepted_rows': accepted,
                                      'short_attempts_retained': shorts})
    finally:
        native.p2_cycles_close(fd)


def parent(config):
    timestamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    out = ROOT / 'results/raw' / f'whole-backing-diag-{timestamp}-{os.getpid()}-{uuid.uuid4().hex[:8]}'
    out.mkdir(parents=True, exist_ok=False)
    terminal, error_terminal = sys.stdout, sys.stderr
    console = (out / 'console.log').open('x', buffering=1)
    sys.stdout, sys.stderr = s.Tee(terminal, console), s.Tee(error_terminal, console)
    print('ATTEMPT:', out, flush=True)
    lock = ROOT / 'build/suite.lock'
    owned_lock, child, before = False, None, None
    error, summary, original_affinity = None, None, None
    try:
        config = json.loads(json.dumps(config))
        config['config_sha256'] = s.sha(HERE / 'config.json')
        # Copy the protocol even when later identity/gate checks fail.
        shutil.copytree(HERE, out / 'diagnostic_sources', ignore=shutil.ignore_patterns('__pycache__'))
        s.target_check()
        config['cpu'] = int(os.environ.get('P2_CPU', str(config['protocol']['default_cpu'])))
        allowed = set(os.sched_getaffinity(0))
        original_affinity = allowed
        s.require(config['cpu'] in allowed, 'P2_CPU outside permitted affinity.')
        config['allowed_cpus'] = sorted(allowed)
        config['siblings'] = sorted(s.cpus(Path(
            f'/sys/devices/system/cpu/cpu{config["cpu"]}/topology/thread_siblings_list').read_text()))
        observers = allowed - set(config['siblings'])
        s.require(observers, 'Observer CPU outside worker physical core required.')
        os.sched_setaffinity(0, {min(observers)})
        s.save(out / 'run_config.json', config)
        try:
            lock.mkdir()
            owned_lock = True
        except FileExistsError:
            raise RuntimeError('Existing build/suite.lock; it is preserved. Inspect its owner before retrying.')
        s.save(lock / 'whole_backing_owner.json', {'pid': os.getpid(), 'attempt': str(out), 'start': s.stamp()})
        before = protected_files()
        s.save(out / 'protected_files_before.json', before)
        s.verify(config)
        s.save(out / 'host.json', {'cpu': config['cpu'], 'siblings': config['siblings'],
            'observer_affinity': sorted(os.sched_getaffinity(0)), 'cpuinfo': Path('/proc/cpuinfo').read_text(),
            'clock_ticks_per_second': os.sysconf('SC_CLK_TCK'), 'page_size': os.sysconf('SC_PAGE_SIZE'),
            'transparent_hugepage': Path('/sys/kernel/mm/transparent_hugepage/enabled').read_text(),
            'physical_page_addresses': 'unobserved and uncontrolled'})
        with (out / 'core_activity.jsonl').open('x', buffering=1) as observer, \
             (out / 'quiet_windows.jsonl').open('x', buffering=1) as qlog:
            for repeat in range(1, config['protocol']['independent_processes'] + 1):
                print('Quiet gate on CPU', config['cpu'], 'siblings', config['siblings'],
                      'then repeat', repeat, flush=True)
                s.quiet(config['siblings'], config, qlog)
                with (out / f'repeat-{repeat}.log').open('x', buffering=1) as log:
                    child = subprocess.Popen([sys.executable, '-u', str(HERE / 'runner.py'), '--worker',
                        '--out', str(out / f'repeat-{repeat}'), '--repeat', str(repeat)],
                        cwd=ROOT, env=os.environ.copy(), stdout=log, stderr=subprocess.STDOUT)
                    previous = s.snapshot(config['siblings'])
                    while child.poll() is None:
                        time.sleep(config['protocol']['observer_interval_seconds'])
                        current = s.snapshot(config['siblings'])
                        s.emit(observer, {'repeat': repeat, 'worker_pid': child.pid,
                            'before': previous, 'after': current, 'activity': s.activity(previous, current)})
                        previous = current
                    s.require(child.returncode == 0, f'Worker {repeat} failed; keep repeat-{repeat}.log.')
                s.verify(config)
                s.require(protected_files() == before, 'Protected official results changed.')
                print('PASS repeat', repeat, flush=True)
        from analyze import analyze
        summary = analyze(out)
    except BaseException as exc:
        error = exc
        s.stop_child(child)
        s.save(out / 'failure.json', {'passed': False, 'error': str(exc),
            'traceback': traceback.format_exc(), 'preserved_attempt': str(out)})
        print('FAILED. Keep this attempt:', out, str(exc), file=sys.stderr, flush=True)
    finally:
        s.stop_child(child)
        try:
            if before is not None:
                after = protected_files()
                s.save(out / 'protected_files_after.json', after)
                unchanged = before == after
                s.save(out / 'official_results_check.json', {'unchanged': unchanged})
                if not unchanged:
                    error = error or RuntimeError('Protected official results changed.')
                # A final identity check also protects binary, baseline, sources and tensors.
                try:
                    s.verify(config)
                    s.save(out / 'identity_after.json', {'passed': True})
                except BaseException as exc:
                    s.save(out / 'identity_after.json', {'passed': False, 'error': str(exc)})
                    error = error or exc
        finally:
            if owned_lock:
                (lock / 'whole_backing_owner.json').unlink()
                lock.rmdir()
            if original_affinity is not None:
                os.sched_setaffinity(0, original_affinity)
            if error is None and summary is not None:
                s.save(out / 'complete.json', {'passed': True, 'accepted_rows': summary['accepted_rows'],
                    'official_results_modified': False, 'new_policy_selected': False})
            elif error is not None and not (out / 'failure.json').exists():
                s.save(out / 'failure.json', {'passed': False, 'error': str(error),
                    'stage': 'final_checks', 'preserved_attempt': str(out)})
            sys.stdout, sys.stderr = terminal, error_terminal
            console.close()
            s.archive_attempt(out)
    if error is not None:
        raise error
    print('DONE:', out, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worker', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--out', type=Path, help=argparse.SUPPRESS)
    parser.add_argument('--repeat', type=int, help=argparse.SUPPRESS)
    args = parser.parse_args()

    def interrupted(signum, frame):
        raise KeyboardInterrupt('Signal ' + str(signum) + '; preserving attempt.')
    for sig in [signal.SIGTERM, signal.SIGHUP]:
        if signal.getsignal(sig) != signal.SIG_IGN:
            signal.signal(sig, interrupted)
    if args.worker:
        s.target_check()
        config = s.read(args.out.parent / 'run_config.json')
        try:
            worker(args.out, args.repeat, config)
        except BaseException as exc:
            args.out.mkdir(exist_ok=True)
            s.save(args.out / 'failure.json', {'error': str(exc), 'traceback': traceback.format_exc()})
            raise
    else:
        s.require(os.environ.get('P2_BASELINE_CONFIGURATION') == 'verified-source-matched-compiler',
                  'Use bash diagnostics/whole_backing_v1/run.sh.')
        parent(s.read(HERE / 'config.json'))


if __name__ == '__main__':
    main()
