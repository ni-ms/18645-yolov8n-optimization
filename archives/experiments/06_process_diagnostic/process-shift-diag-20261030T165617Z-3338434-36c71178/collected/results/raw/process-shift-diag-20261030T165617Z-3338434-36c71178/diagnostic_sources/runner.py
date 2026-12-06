#!/usr/bin/env python3
"""Separate, frozen-binary ECE diagnostic. Native imports occur only in workers."""
import argparse
import collections
import datetime
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import resource
import shutil
import signal
import statistics
import subprocess
import sys
import tarfile
import time
import traceback
import uuid

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


class Tee:
    def __init__(self, terminal, log):
        self.terminal, self.log = terminal, log

    def write(self, value):
        self.terminal.write(value)
        self.log.write(value)

    def flush(self):
        self.terminal.flush()
        self.log.flush()


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def read(path):
    return json.loads(Path(path).read_text())


def save(path, value):
    with Path(path).open('x') as f:
        json.dump(value, f, indent=2)
        f.write('\n')


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def emit(log, value):
    log.write(json.dumps(value) + '\n')
    log.flush()


def stamp():
    return {'utc_ns': time.time_ns(), 'monotonic_ns': time.perf_counter_ns()}


def target_check():
    require(platform.system() == 'Linux' and platform.machine() == 'x86_64'
            and platform.node().split('.')[0] == 'ece006', 'ECE006 Linux x86_64 only; no local native execution.')
    info = Path('/proc/cpuinfo').read_text()
    require(all(s in info for s in ['E5-2640 v4', ' avx2 ', ' fma ']), 'Broadwell CPU/ISA mismatch.')


def cpus(text):
    result = set()
    for part in text.strip().split(','):
        a = part.split('-')
        result.update(range(int(a[0]), int(a[-1]) + 1))
    return result


def snapshot(selected):
    begin = stamp()
    values = {}
    for line in Path('/proc/stat').read_text().splitlines():
        fields = line.split()
        if fields and fields[0] in {f'cpu{c}' for c in selected}:
            n = list(map(int, fields[1:9]))  # guest already included in user/nice
            values[fields[0][3:]] = {'total': sum(n), 'idle': sum(n[3:5])}
    require(set(values) == {str(c) for c in selected}, 'Missing activity counter.')
    return {'begin': begin, 'end': stamp(), 'ticks': values}


def activity(before, after):
    result = {}
    for cpu, b in before['ticks'].items():
        a = after['ticks'][cpu]
        total = a['total'] - b['total']
        result[cpu] = {'total_ticks': total, 'busy_fraction': None if total <= 0 else
                       max(0., min(1., 1 - (a['idle'] - b['idle']) / total))}
    return result


def quiet(selected, config, log):
    p = config['protocol']
    deadline = time.perf_counter() + p['quiet_wait_max_seconds']
    while time.perf_counter() < deadline:
        before = snapshot(selected)
        time.sleep(p['quiet_window_seconds'])
        after = snapshot(selected)
        busy = activity(before, after)
        passed = all(v['busy_fraction'] is not None and v['busy_fraction'] <= p['quiet_max_fraction'] for v in busy.values())
        emit(log, {'before': before, 'after': after, 'activity': busy, 'passed': passed})
        if passed:
            return
    raise RuntimeError('CPU/sibling remained busy. This attempt is preserved; retry later on the same fixed CPU.')


def verify(config):
    for field in ['build_identities', 'compiled_source_hashes', 'baseline_library_hashes', 'timing_helper_hashes', 'input_hashes']:
        for name, digest in config[field].items():
            require(sha(ROOT / name) == digest, field + ' mismatch: ' + name)
    manifest = read(HERE / 'manifest.json')
    for name, digest in manifest['files'].items():
        require(sha(HERE / name) == digest, 'Diagnostic bundle mismatch: ' + name)
    require(sha(HERE / 'config.json') == config['config_sha256'], 'Attempt config does not match installed protocol.')


def protected_files():
    paths = list((ROOT / 'results/processed').rglob('*'))
    paths += [ROOT / name for name in ['results/latest_target.txt', 'results/raw/validation_native.json',
                                     'configs/alignment_rerun.json', 'configs/unstable_rerun.json']]
    return {str(p.relative_to(ROOT)): sha(p) for p in sorted(paths) if p.is_file()}


def phases(config, case):
    """Each round is counterbalanced by worker; no random or result-dependent selection."""
    p = config['protocol']
    context = []
    for epoch in range(p['fresh_contexts']):
        for batch in range(p['batches']):
            items = [{'phase': 'contexts', 'epoch': epoch, 'batch': batch, 'mode': mode,
                      'slot': 'fixed' if mode == 'fixed' else f'fresh-{epoch}',
                      'input_page_offset': 0, 'output_page_offset': 0, 'variant': name}
                     for name in case['operations'] for mode in ['fixed', 'fresh']]
            context.append(items)
    page = []
    for batch in range(p['batches']):
        items = []
        for name in case['operations']:
            pairs = [(i, o) for i in p['page_offsets'] for o in ([0] if name == 'opencv_4.12' else p['page_offsets'])]
            pairs += [(16, 0)]  # separate mod64 reference, never pooled with the aligned sweep
            items += [{'phase': 'pages', 'epoch': 0, 'batch': batch, 'mode': 'fixed', 'slot': 'fixed',
                       'input_page_offset': i, 'output_page_offset': o, 'variant': name} for i, o in pairs]
        page.append(items)
    return [('contexts', context), ('pages', page)]


def schedule(config, case, repeat, case_index):
    groups = phases(config, case)
    if (repeat + case_index) % 2 == 0:
        groups.reverse()
    for _, rounds in groups:
        for n, items in enumerate(rounds):
            offset = (n + 11 * case_index + 31 * (repeat - 1)) % len(items)
            items = items[offset:] + items[:offset]
            if (n + repeat + case_index) % 2:
                items.reverse()
            yield from items


def count_rows(config):
    return sum(sum(len(items) for _, rounds in phases(config, c) for items in rounds) for c in config['cases'])


def first_index(address, page_size):
    require(page_size % 64 == 0 and address % 4 == 0, 'Unsupported page/float alignment.')
    return ((-address) % page_size) // 4


def usage():
    r = resource.getrusage(resource.RUSAGE_THREAD)
    return {'thread_cpu_ns': time.thread_time_ns(), 'voluntary_context_switches': r.ru_nvcsw,
            'involuntary_context_switches': r.ru_nivcsw, 'minor_faults': r.ru_minflt, 'major_faults': r.ru_majflt}


def measured(f, n, lib, fd, sample, selected):
    a = snapshot(selected)
    before = usage()
    start = stamp()
    dt, cycles, ratio = sample(f, n, lib, fd)  # unchanged original helper and public call boundary
    end = stamp()
    after = usage()
    b = snapshot(selected)
    return {'elapsed_ns': dt, 'ns_per_call': dt/n, 'iterations': n, 'core_cycles_user': cycles,
            'counter_running_ratio': ratio, 'sample_envelope_start': start, 'sample_envelope_end': end,
            'envelope_extra_ns': end['monotonic_ns'] - start['monotonic_ns'] - dt,
            'activity_before': a, 'activity_after': b, 'cpu_activity': activity(a, b),
            **{k: after[k] - before[k] for k in before}}


def address(a):
    n = int(a.ctypes.data)
    return {'address': hex(n), 'mod64': n % 64, 'page_offset': n % os.sysconf('SC_PAGE_SIZE'), 'logical_bytes': int(a.nbytes)}


def worker(out, repeat, config):
    out.mkdir(exist_ok=False)
    cpu = config['cpu']
    os.sched_setaffinity(0, set(config['allowed_cpus']))
    os.sched_setaffinity(0, {cpu})
    verify(config)
    sys.path.insert(0, str(ROOT / 'tools'))
    import ctypes as ct
    import numpy as np
    import cv2
    from common import Lib, VARIANTS, load_case, make_net, ptr, errors
    from benchmark import environment, calibrate, sample

    cv2.setNumThreads(1)
    cv2.ocl.setUseOpenCL(False)
    require(cv2.__version__ == '4.12.0', 'OpenCV version mismatch.')
    lib = Lib(ROOT / 'build/libp2.so')
    l = lib.lib
    require(l.p2_has_avx2_fma(), 'Native ISA unavailable.')
    validation = read(ROOT / 'results/raw/validation_native.json')['summary']
    require(validation['passed'] and validation['real_cases'] == 500 and validation['lib_sha256'] == config['binary_sha256'], 'Existing validated binary record missing/mismatched.')
    env = environment(lib)
    loaded = {str(Path(p).relative_to(ROOT)): digest for p, digest in env['baseline_loaded_libraries'].items()}
    require(loaded == config['baseline_library_hashes'], 'Loaded OpenCV libraries differ from the source baseline.')
    l.p2_cycles_open.restype = ct.c_int
    l.p2_cycles_begin.argtypes = [ct.c_int]
    l.p2_cycles_end.argtypes = [ct.c_int, ct.POINTER(ct.c_ulonglong)]
    l.p2_cycles_close.argtypes = [ct.c_int]
    fd = l.p2_cycles_open()
    env.update(protocol=config['protocol'], repeat=repeat, pid=os.getpid(), project_root=str(ROOT),
               counter_fd_status=fd, clock=time.get_clock_info('perf_counter').implementation,
               allocator_environment={k: os.environ.get(k) for k in ['MALLOC_ARENA_MAX', 'MALLOC_PERTURB_', 'LD_PRELOAD']},
               internal_buffer_addresses='Unavailable through unchanged ABI; context handle is identity only.',
               sample_timestamp_scope='Wall/monotonic envelope brackets unchanged sample helper, including its counter setup/teardown; elapsed_ns retains its original inner timing boundary.')
    save(out / 'environment.json', env)
    require(fd >= 0, 'Hardware user cycles unavailable; failure preserved, no alternate timing protocol.')
    page_size = os.sysconf('SC_PAGE_SIZE')
    require(page_size == 4096, 'Protocol requires 4096-byte base pages.')
    ids = {v['name']: v['id'] for v in VARIANTS}
    lookup = {c['case_id']: c for c in read(ROOT / 'data/cases/cases.json')}
    p = config['protocol']
    accepted = shorts = 0
    try:
        with (out / 'samples.jsonl').open('x', buffering=1) as raw, (out / 'calibration.jsonl').open('x', buffering=1) as calibration, (out / 'output_checks.jsonl').open('x', buffering=1) as checks, (out / 'quiet_windows.jsonl').open('x', buffering=1) as qlog, (out / 'allocations.jsonl').open('x', buffering=1) as allocations:
            for ci, case in enumerate(config['cases']):
                quiet(config['siblings'], config, qlog)
                x, w, bias, reference = load_case(lookup[case['case_id']])
                require((x.shape[1], math.prod(x.shape[2:]), w.shape[0]) == (case['C'], case['S'], case['O']), 'Case shape mismatch.')

                def views(shape, offsets):
                    backing = np.zeros(math.prod(shape) + 3 * page_size//4, dtype=np.float32)
                    first = first_index(int(backing.ctypes.data), page_size)
                    arrays = {off: backing[first+off//4:first+off//4+math.prod(shape)].reshape(shape) for off in offsets}
                    for off, a in arrays.items():
                        require(a.flags.c_contiguous and int(a.ctypes.data) % page_size == off, 'Page-placement control failed.')
                    return backing, arrays

                xb, xv = views(x.shape, p['page_offsets'] + [16])
                yb, yv = views(reference.shape, p['page_offsets'])
                contexts, nets = {}, {}
                slots = ['fixed'] + [f'fresh-{n}' for n in range(p['fresh_contexts'])]
                try:
                    # All contexts coexist throughout both phases. Allocation count/footprint
                    # cannot grow with the epoch, and allocator recycling cannot alias identities.
                    for slot in slots:
                        start = stamp()
                        contexts[slot] = lib.context(x, w, bias, direct_only=True)
                        nets[slot] = make_net(x, w, bias)
                        emit(allocations, {'case_id': case['case_id'], 'slot': slot,
                             'native_context_id': f'{repeat}:{case["case_id"]}:{slot}',
                             'native_context_handle': hex(contexts[slot].h),
                             'opencv_context_id': f'{repeat}:{case["case_id"]}:{slot}:opencv',
                             'opencv_python_id': hex(id(nets[slot])), 'created_start': start, 'created_end': stamp(),
                             'input_backing': address(xb), 'output_backing': address(yb),
                             'input_views': {off: address(a) for off, a in xv.items()},
                             'output_views': {off: address(a) for off, a in yv.items()},
                             'source_weights': address(w), 'source_bias': address(bias),
                             'internal_context_buffers': 'unexposed; source weight addresses are not owned weight addresses'})
                    require(len({ctx.h for ctx in contexts.values()}) == len(slots), 'Live contexts have duplicate handles.')
                    # Prefault and initialize every live context/net before either phase.
                    np.copyto(xv[0], x)
                    for slot in slots:
                        for name in case['operations']:
                            if name == 'opencv_4.12':
                                nets[slot].setInput(xv[0]); actual = nets[slot].forward()
                            else:
                                require(l.p2_run(contexts[slot].h, ptr(xv[0]), ptr(yv[0]), ids[name]) == 0, 'Native warmup failed.')
                                actual = yv[0]
                            result = errors(actual, reference)
                            emit(checks, {'case_id': case['case_id'], 'slot': slot, 'variant': name, 'stage': 'prefault',
                                          'observed_output_buffer': address(actual), **result})
                            require(result['passed'], 'Context prefault output mismatch.')
                    save(out / (case['case_id'] + '-maps.txt.json'), {'maps': Path('/proc/self/maps').read_text(), 'numa_maps': Path('/proc/self/numa_maps').read_text()})
                    counts, sequence = {}, list(schedule(config, case, repeat, ci))
                    remaining = collections.Counter((r['phase'], r['slot'], r['input_page_offset'], r['output_page_offset'], r['variant']) for r in sequence)
                    for sequence_index, item in enumerate(sequence):
                        slot, name = item['slot'], item['variant']
                        xx, yy = xv[item['input_page_offset']], yv[item['output_page_offset']]
                        np.copyto(xx, x)  # sensitivity setup OUTSIDE every timed batch
                        h, net = contexts[slot].h, nets[slot]
                        xp, yp = ptr(xx), ptr(yy)
                        if name == 'opencv_4.12':
                            def f():
                                net.setInput(xx)
                                return net.forward()
                        else:
                            def f():
                                return l.p2_run(h, xp, yp, ids[name])
                        key = (item['phase'], slot, item['input_page_offset'], item['output_page_offset'], name)

                        def check(stage):
                            value = f()
                            if name == 'opencv_4.12':
                                actual = value
                            else:
                                require(value == 0, 'Native call failed.')
                                actual = yy
                            result = errors(actual, reference)
                            emit(checks, {'case_id': case['case_id'], **item, 'stage': stage,
                                          'observed_output_buffer': address(actual), **result})
                            require(result['passed'], 'Output mismatch; all records preserved.')

                        if key not in counts:
                            check('before')
                            for _ in range(p['warmup_calls']):
                                f()
                            start = stamp()
                            counts[key] = calibrate(f, p['calibration_target_seconds'])
                            emit(calibration, {'case_id': case['case_id'], **item, 'start': start, 'end': stamp(), 'iterations': counts[key]})
                        for attempt in range(p['duration_retries_max']):
                            for _ in range(p['warmup_calls']):
                                f()
                            n = counts[key]
                            row = measured(f, n, l, fd, sample, config['siblings'])
                            duration_ok = row['elapsed_ns'] >= p['minimum_measured_batch_seconds'] * 1e9
                            row.update(case_id=case['case_id'], C=case['C'], S=case['S'], O=case['O'],
                                       repeat=repeat, pid=os.getpid(), sequence_index=sequence_index, **item,
                                       duration_attempt=attempt, accepted_duration=duration_ok,
                                       placement_group='input16_reference' if item['input_page_offset'] == 16 else 'aligned_page_sweep',
                                       input_buffer=address(xx), output_buffer=None if name == 'opencv_4.12' else address(yy),
                                       context_id=f'{repeat}:{case["case_id"]}:{slot}' + (':opencv' if name == 'opencv_4.12' else ''),
                                       context_handle=hex(id(net)) if name == 'opencv_4.12' else hex(h),
                                       context_kind='opencv_python_object' if name == 'opencv_4.12' else 'native_direct_only',
                                       output_placement_controlled=name != 'opencv_4.12', boundary='public',
                                       recurring_alignment_copy=False)
                            row['possible_descheduling'] = row['thread_cpu_ns'] < .98 * row['elapsed_ns']
                            emit(raw, row)
                            require(row['core_cycles_user'] is not None and row['counter_running_ratio'] >= .99, 'Invalid hardware-cycle observation; retained then stopped.')
                            if duration_ok:
                                accepted += 1
                                break
                            shorts += 1
                            counts[key] = max(n+1, math.ceil(n * p['minimum_measured_batch_seconds'] * 1e9 / max(1, row['elapsed_ns']) * 1.25))
                        else:
                            raise RuntimeError('Minimum duration failed; all short attempts preserved.')
                        remaining[key] -= 1
                        if remaining[key] == 0:
                            check('after')
                    for ctx in contexts.values():
                        require(l.p2_packed_bytes(ctx.h) == 0 and all(l.p2_layout_calls(ctx.h, n) == 0 for n in range(3)), 'Direct context packed unexpectedly.')
                finally:
                    for ctx in contexts.values():
                        ctx.close()
                    nets.clear()
                print(case['case_id'], 'complete', flush=True)
        require(accepted == count_rows(config), 'Incomplete accepted grid.')
        save(out / 'complete.json', {'passed': True, 'accepted_rows': accepted, 'short_attempts_retained': shorts})
    finally:
        l.p2_cycles_close(fd)


def archive_attempt(out):
    package = ROOT / 'results' / (out.name + '.tar.gz')
    with package.open('xb') as stream, tarfile.open(fileobj=stream, mode='w:gz') as tar:
        tar.add(out, arcname=str(out.relative_to(ROOT)))
    with tarfile.open(package) as tar:
        for member in tar:
            if member.isfile():
                with tar.extractfile(member) as stream:
                    while stream.read(1 << 20):
                        pass
    digest = sha(package)
    with Path(str(package) + '.sha256').open('x') as f:
        f.write(digest + '  ' + package.name + '\n')
    print('ARCHIVE:', package, '\nSHA256:', digest, flush=True)


def stop_child(child):
    if child is not None and child.poll() is None:
        child.terminate()
        try:
            child.wait(timeout=10)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()


def parent(config):
    stamp_text = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    out = ROOT / 'results/raw' / f'process-shift-diag-{stamp_text}-{os.getpid()}-{uuid.uuid4().hex[:8]}'
    out.mkdir(parents=True, exist_ok=False)
    terminal, error_terminal = sys.stdout, sys.stderr
    console = (out / 'console.log').open('x', buffering=1)
    sys.stdout, sys.stderr = Tee(terminal, console), Tee(error_terminal, console)
    print('ATTEMPT:', out, flush=True)
    lock = ROOT / 'build/suite.lock'
    owned_lock, child, before = False, None, None
    error, summary = None, None
    original_affinity = None
    try:
        target_check()
        config = json.loads(json.dumps(config))
        config['config_sha256'] = sha(HERE / 'config.json')
        config['cpu'] = int(os.environ.get('P2_CPU', '18'))
        allowed = set(os.sched_getaffinity(0))
        original_affinity = allowed
        cpu = config['cpu']
        require(cpu in allowed, 'P2_CPU outside permitted affinity.')
        config['allowed_cpus'] = sorted(allowed)
        config['siblings'] = sorted(cpus(Path(f'/sys/devices/system/cpu/cpu{cpu}/topology/thread_siblings_list').read_text()))
        observers = allowed - set(config['siblings'])
        require(observers, 'An observer CPU outside the worker physical core is required.')
        os.sched_setaffinity(0, {min(observers)})
        save(out / 'run_config.json', config)
        try:
            lock.mkdir()
            owned_lock = True
        except FileExistsError:
            raise RuntimeError('Existing build/suite.lock; no lock removed. Inspect its owner before a later retry.')
        save(lock / 'process_shift_owner.json', {'pid': os.getpid(), 'attempt': str(out), 'start': stamp()})
        verify(config)
        before = protected_files()
        save(out / 'protected_files_before.json', before)
        shutil.copytree(HERE, out / 'diagnostic_sources', ignore=shutil.ignore_patterns('__pycache__'))
        save(out / 'host.json', {'cpu': cpu, 'siblings': config['siblings'], 'observer_affinity': sorted(os.sched_getaffinity(0)),
             'cpuinfo': Path('/proc/cpuinfo').read_text(), 'loadavg': os.getloadavg(),
             'clock_ticks_per_second': os.sysconf('SC_CLK_TCK'), 'page_size': os.sysconf('SC_PAGE_SIZE'),
             'transparent_hugepage': Path('/sys/kernel/mm/transparent_hugepage/enabled').read_text(),
             'physical_page_addresses': 'not observed or controlled'})
        with (out / 'core_activity.jsonl').open('x', buffering=1) as observer, (out / 'quiet_windows.jsonl').open('x', buffering=1) as qlog:
            for repeat in range(1, config['protocol']['independent_processes'] + 1):
                print('Waiting for quiet CPU', cpu, 'siblings', config['siblings'], 'then repeat', repeat, flush=True)
                quiet(config['siblings'], config, qlog)
                env = os.environ.copy()
                with (out / f'repeat-{repeat}.log').open('x', buffering=1) as log:
                    child = subprocess.Popen([sys.executable, '-u', str(HERE / 'runner.py'), '--worker', '--out', str(out / f'repeat-{repeat}'), '--repeat', str(repeat)], cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
                    previous = snapshot(config['siblings'])
                    while child.poll() is None:
                        time.sleep(config['protocol']['observer_interval_seconds'])
                        current = snapshot(config['siblings'])
                        emit(observer, {'repeat': repeat, 'worker_pid': child.pid, 'before': previous, 'after': current, 'activity': activity(previous, current)})
                        previous = current
                    require(child.returncode == 0, f'Worker {repeat} failed; inspect repeat-{repeat}.log.')
                verify(config)
                require(protected_files() == before, 'Protected official results changed during the diagnostic.')
                print('PASS repeat', repeat, flush=True)
        # Analysis reads only this attempt and writes only into its analysis subfolder.
        from analyze import analyze
        summary = analyze(out)
    except BaseException as exc:
        error = exc
        stop_child(child)
        save(out / 'failure.json', {'passed': False, 'error': str(exc), 'traceback': traceback.format_exc(), 'preserved_attempt': str(out)})
        print('FAILED. Keep this attempt:', out, str(exc), file=sys.stderr, flush=True)
    finally:
        stop_child(child)
        try:
            if before is not None:
                after = protected_files()
                save(out / 'protected_files_after.json', after)
                save(out / 'official_results_check.json', {'unchanged': before == after})
                if before != after:
                    error = error or RuntimeError('Protected results changed; inspect preserved hashes.')
        finally:
            if owned_lock:
                (lock / 'process_shift_owner.json').unlink()
                lock.rmdir()
            if original_affinity is not None:
                os.sched_setaffinity(0, original_affinity)
            if error is None and summary is not None:
                save(out / 'complete.json', {'passed': True, 'accepted_rows': summary['accepted_rows'],
                     'official_results_modified': False, 'new_policy_selected': False, 'new_policy_replayed': False})
            sys.stdout, sys.stderr = terminal, error_terminal
            console.close()
            try:
                archive_attempt(out)  # failed/partial attempts are packaged too
            except BaseException:
                print('Archive packaging failed; raw attempt remains:', out, file=sys.stderr)
                if error is None:
                    raise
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
        raise KeyboardInterrupt('Signal ' + str(signum) + '; preserving the attempt.')
    for sig in [signal.SIGTERM, signal.SIGHUP]:
        if signal.getsignal(sig) != signal.SIG_IGN:  # retain nohup's inherited SIGHUP protection
            signal.signal(sig, interrupted)
    if args.worker:
        target_check()
        config = read(args.out.parent / 'run_config.json')
        try:
            worker(args.out, args.repeat, config)
        except BaseException as exc:
            args.out.mkdir(exist_ok=True)
            save(args.out / 'failure.json', {'error': str(exc), 'traceback': traceback.format_exc()})
            raise
    else:
        require(os.environ.get('P2_BASELINE_CONFIGURATION') == 'verified-source-matched-compiler', 'Use bash diagnostics/three_case_v1/run.sh.')
        parent(read(HERE / 'config.json'))


if __name__ == '__main__':
    main()
