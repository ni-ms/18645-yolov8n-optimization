#!/usr/bin/env python3
"""ECE-only amended alignment study. No kernel/baseline rebuild or replacement."""
import argparse
import collections
import csv
import datetime
import json
import math
import os
import shutil
import statistics as st
import subprocess
import sys
import tarfile
import time
import traceback
from pathlib import Path

from rerun_unstable import (target_check, parse_cpus, verify, sha, save, read,
                            quiet_window, usage_snapshot, cpu_snapshot, fractions)

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / 'configs/alignment_rerun.json'
COPY_BASES = ['direct_5x16', 'direct_6x16', 'direct_5x16_panel64']


class Tee:
    def __init__(self, terminal, log):
        self.terminal, self.log = terminal, log

    def write(self, value):
        self.terminal.write(value)
        self.log.write(value)

    def flush(self):
        self.terminal.flush()
        self.log.flush()


def operations(config):
    return config['operation_names']


def write_csv(path, rows):
    with Path(path).open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def decision(a, b):
    threshold = max(.02, a['relative_process_range'], b['relative_process_range'])
    gap = max(a['median_ns'], b['median_ns']) / min(a['median_ns'], b['median_ns']) - 1
    return ('tie' if gap <= threshold else 'first' if a['median_ns'] < b['median_ns'] else 'second'), threshold


def worker(out, repeat, config):
    # All NumPy/OpenCV/native imports and first-touch allocation follow pinning.
    allowed = parse_cpus(os.environ['P2_WORKER_ALLOWED_CPUS'])
    os.sched_setaffinity(0, allowed)
    cpu = int(os.environ['P2_CPU'])
    assert cpu in allowed
    os.sched_setaffinity(0, {cpu})
    import ctypes as ct
    import numpy as np
    import cv2
    from common import Lib, VARIANTS, load_case, errors, ptr, make_net
    from benchmark import environment, calibrate, sample

    out.mkdir(exist_ok=False)
    verify(config, inputs=True)
    validation = read(out.parent / 'validation.json')['summary']
    assert validation['passed'] and validation['real_cases'] == 500
    assert validation['lib_sha256'] == config['binary_sha256']
    cv2.setNumThreads(1)
    cv2.ocl.setUseOpenCL(False)
    lib = Lib(ROOT / 'build/libp2.so')
    l = lib.lib
    assert l.p2_has_avx2_fma()
    meta = environment(lib)
    loaded = {str(Path(p).relative_to(ROOT)): h for p, h in meta['baseline_loaded_libraries'].items()}
    assert loaded == config['baseline_library_hashes'], 'Loaded baseline changed.'
    l.p2_cycles_open.restype = ct.c_int
    l.p2_cycles_begin.argtypes = [ct.c_int]
    l.p2_cycles_end.argtypes = [ct.c_int, ct.POINTER(ct.c_ulonglong)]
    l.p2_cycles_close.argtypes = [ct.c_int]
    fd = l.p2_cycles_open()
    meta.update(repeat=repeat, protocol=config['protocol'],
                core_cycle_counter='hardware user cycles' if fd >= 0 else None,
                hardware_cycle_counter_status='available' if fd >= 0 else 'unavailable errno '+str(-fd),
                copy_boundary='np.copyto(aligned_scratch, current_input) plus p2_run on EVERY timed copy-path call; includes Python wrapper overhead',
                placement_scope='External input/output placements controlled. Internal context addresses are not exposed by the unchanged ABI.')
    save(out / 'environment.json', meta)
    lookup = {c['case_id']: c for c in read(ROOT / 'data/cases/cases.json')}
    siblings = parse_cpus(Path(f'/sys/devices/system/cpu/cpu{cpu}/topology/thread_siblings_list').read_text())
    names = operations(config)
    accepted_count = short_count = 0
    output_checks = []

    def aligned_views(shape, offsets):
        size = math.prod(shape)
        backing = np.empty(size + 32, dtype=np.float32)
        first = ((-int(backing.ctypes.data)) % 64) // 4
        views = {off: backing[first+off//4:first+off//4+size].reshape(shape) for off in offsets}
        for off, a in views.items():
            assert a.flags.c_contiguous and int(a.ctypes.data) % 64 == off
        return backing, views

    try:
        with (out / 'samples.jsonl').open('x', buffering=1) as raw, (out / 'quiet_windows.jsonl').open('x', buffering=1) as quiet, (out / 'output_checks.jsonl').open('x', buffering=1) as check_log:
            for ci, selected in enumerate(config['cases']):
                quiet_window(siblings, config, quiet)
                c = lookup[selected['case_id']]
                x, w, b, reference = load_case(c)
                C, S, O = x.shape[1], int(np.prod(x.shape[2:])), w.shape[0]
                xb, xv = aligned_views(x.shape, [0, 16])
                yb, yv = aligned_views(reference.shape, [0])
                sb, sv = aligned_views(x.shape, [0])
                y, scratch = yv[0], sv[0]
                yp = ptr(y)
                ids = {v['name']: v['id'] for v in VARIANTS}
                net = make_net(x, w, b)
                with lib.context(x, w, b) as ctx, lib.context(x, w, b, direct_only=True) as direct:
                    allocation = {'case_id': c['case_id'], 'C': C, 'S': S, 'O': O,
                                  'input_channel_stride_bytes': 4*S,
                                  'input_backing': hex(int(xb.ctypes.data)), 'output_backing': hex(int(yb.ctypes.data)),
                                  'copy_backing': hex(int(sb.ctypes.data)),
                                  'input_views': {off: {'address': hex(int(a.ctypes.data)), 'mod64': int(a.ctypes.data)%64, 'mod4096': int(a.ctypes.data)%4096} for off, a in xv.items()},
                                  'output_address': hex(int(y.ctypes.data)), 'copy_address': hex(int(scratch.ctypes.data)),
                                  'copy_scratch_logical_bytes': int(scratch.nbytes),
                                  'copy_scratch_backing_bytes': int(sb.nbytes),
                                  'direct_context': hex(direct.h), 'packed_context': hex(ctx.h),
                                  'same_contexts_and_backings_for_both_input_offsets': True,
                                  'output_offset': 0, 'copy_scratch_offset': 0,
                                  'channel_stride_note': 'Base alignment does not imply every channel is aligned when 4*S is not a multiple of 64.'}
                    save(out / (c['case_id']+'-allocation.json'), allocation)
                    funcs = {}
                    for off in [0, 16]:
                        xx, xp = xv[off], ptr(xv[off])
                        fns = collections.OrderedDict()
                        for v in VARIANTS:
                            h = ctx.h if v['kind'] == 'packed' else direct.h
                            fns[v['name']] = lambda h=h, xp=xp, v=v['id']: l.p2_run(h, xp, yp, v)
                        def opencv(xx=xx):
                            net.setInput(xx)
                            return net.forward()
                        fns['opencv_4.12'] = opencv
                        for v in [6, 7]:
                            fns[VARIANTS[v]['name']+'_prepared'] = lambda v=v: l.p2_compute(ctx.h, v)
                        fns['input_pack_only'] = lambda xp=xp: l.p2_prepare(ctx.h, xp)
                        fns['output_unpack_only'] = lambda: l.p2_finish(ctx.h, yp)
                        for name in COPY_BASES:
                            def copy_run(xx=xx, v=ids[name]):
                                np.copyto(scratch, xx)
                                return l.p2_run(direct.h, ptr_scratch, yp, v)
                            fns[name+'_aligned_copy'] = copy_run
                        assert list(fns) == names
                        funcs[off] = fns
                    ptr_scratch = ptr(scratch)

                    def setup(off, name):
                        # The input views overlap; only the chosen view is populated.
                        np.copyto(xv[off], x)
                        if name.endswith('_prepared') or name == 'output_unpack_only':
                            assert l.p2_prepare(ctx.h, ptr(xv[off])) == 0
                            if name == 'output_unpack_only':
                                assert l.p2_compute(ctx.h, 7) == 0

                    def check(off, name, stage):
                        setup(off, name)
                        value = funcs[off][name]()
                        if name == 'opencv_4.12':
                            actual = value
                        else:
                            assert value == 0, (c['case_id'], off, name, stage)
                            actual = y
                            if name.endswith('_prepared'):
                                assert l.p2_finish(ctx.h, yp) == 0
                        # Input pack alone has no convolution output to compare.
                        if name != 'input_pack_only':
                            result = errors(actual, reference)
                            output_checks.append({'case_id': c['case_id'], 'input_offset': off, 'variant': name, 'stage': stage, **result})
                            check_log.write(json.dumps(output_checks[-1])+'\n')
                            assert result['passed'], output_checks[-1]

                    counts = {}
                    for off in [0, 16]:
                        for name in names:
                            check(off, name, 'before')
                            setup(off, name)
                            f = funcs[off][name]
                            for _ in range(5):
                                f()
                            counts[off, name] = calibrate(f, .075)
                    for batch in range(7):
                        # Alternate placement order as well as rotating operations.
                        offsets = [0, 16] if (batch+ci+repeat) % 2 == 0 else [16, 0]
                        order = [(off, name) for name in names for off in offsets]
                        start = (batch + 11*ci + 31*(repeat-1)) % len(order)
                        for off, name in order[start:]+order[:start]:
                            setup(off, name)
                            f = funcs[off][name]
                            for attempt in range(4):
                                for _ in range(5):
                                    f()
                                n = counts[off, name]
                                before = usage_snapshot()
                                dt, cycles, ratio = sample(f, n, l, fd)
                                after = usage_snapshot()
                                accepted = dt >= 50e6
                                conversion = name.endswith('_only')
                                flops = 0 if conversion else 2*C*S*O
                                boundary = ('conversion' if conversion else 'prepared' if name.endswith('_prepared') else
                                            'public_with_alignment_copy' if name.endswith('_aligned_copy') else 'public')
                                row = {'case_id': c['case_id'], 'shape_id': c['shape_id'], 'C': C, 'S': S, 'O': O,
                                       'variant': name, 'input_offset': off, 'output_offset': 0, 'boundary': boundary,
                                       'recurring_external_copy_calls_per_operation': int(name.endswith('_aligned_copy')),
                                       'repeat': repeat, 'batch': batch, 'duration_attempt': attempt, 'iterations': n,
                                       'elapsed_ns': dt, 'ns_per_call': dt/n, 'useful_flops': flops,
                                       'core_cycles_user': cycles, 'counter_running_ratio': ratio,
                                       'accepted_duration': accepted,
                                       **{k: after[k]-before[k] for k in before}}
                                row['possible_descheduling'] = row['thread_cpu_ns'] < .98*dt
                                raw.write(json.dumps(row)+'\n')
                                if accepted:
                                    accepted_count += 1
                                    break
                                short_count += 1
                                counts[off, name] = max(n+1, math.ceil(n*50e6/dt*1.25))
                            else:
                                raise RuntimeError('Minimum duration failed; all attempts retained.')
                    for off in [0, 16]:
                        for name in names:
                            check(off, name, 'after')
                    assert l.p2_packed_bytes(direct.h) == 0
                    for phase in range(3):
                        assert l.p2_layout_calls(direct.h, phase) == 0
                print(c['case_id'], 'both input placements complete', flush=True)
        save(out / 'output_checks.json', {'passed': True, 'records': output_checks})
        save(out / 'complete.json', {'passed': True, 'accepted_rows': accepted_count,
                                    'short_attempts_retained': short_count,
                                    'output_checks_passed': len(output_checks)})
    finally:
        if fd >= 0:
            l.p2_cycles_close(fd)


def summarize(out, config):
    names = operations(config)
    grouped = collections.defaultdict(list)
    all_rows = []
    fingerprints = []
    for i in range(1, 4):
        folder = out / f'repeat-{i}'
        assert read(folder / 'complete.json')['passed']
        assert read(folder / 'output_checks.json')['passed']
        env = read(folder / 'environment.json')
        fingerprints.append(json.dumps({k: env[k] for k in ['lib_sha256', 'baseline_loaded_libraries', 'source_hashes', 'affinity', 'protocol']}, sort_keys=True))
        rows = [json.loads(s) for s in (folder / 'samples.jsonl').read_text().splitlines()]
        accepted = [x for x in rows if x['accepted_duration']]
        expected = {(c['case_id'], off, n, b) for c in config['cases'] for off in [0, 16] for n in names for b in range(7)}
        assert len(accepted) == len(expected)
        assert {(x['case_id'], x['input_offset'], x['variant'], x['batch']) for x in accepted} == expected
        for x in accepted:
            assert x['elapsed_ns'] >= 50e6 and x['repeat'] == i and x['output_offset'] == 0
            grouped[x['case_id'], x['input_offset'], x['variant'], i].append(x)
        all_rows.extend(rows)
    assert len(set(fingerprints)) == 1, 'Build/source/baseline/CPU/protocol changed.'
    perf = []
    for c in config['cases']:
        for off in [0, 16]:
            for name in names:
                groups = [grouped[c['case_id'], off, name, i] for i in range(1, 4)]
                med = [st.median(x['ns_per_call'] for x in xs) for xs in groups]
                center = st.median(med)
                rows = sum(groups, [])
                valid = [x for x in rows if x['core_cycles_user'] is not None and x['counter_running_ratio'] >= .99]
                cycles = st.median(st.median(x['core_cycles_user']/x['iterations'] for x in xs) for xs in groups) if len(valid) == 21 else None
                perf.append({'case_id': c['case_id'], 'input_offset': off, 'output_offset': 0, 'variant': name,
                             'boundary': rows[0]['boundary'], 'median_ns': center,
                             'relative_process_range': (max(med)-min(med))/center,
                             'process_medians_ns': json.dumps(med), 'median_user_cycles_per_call': cycles,
                             'cycle_valid_rows': len(valid), 'useful_GFLOPs': rows[0]['useful_flops']/center,
                             'possible_descheduling_rows': sum(x['possible_descheduling'] for x in rows),
                             'major_faults': sum(x['major_faults'] for x in rows)})
    write_csv(out / 'performance.csv', perf)
    by = {(x['case_id'], x['input_offset'], x['variant']): x for x in perf}
    comparisons = []
    for c in config['cases']:
        for off in [0, 16]:
            pairs = [('5x16_vs_6x16', 'direct_5x16', 'direct_6x16'),
                     ('output_major_vs_panel64', 'direct_5x16', 'direct_5x16_panel64')]
            pairs += [('raw_vs_aligned_copy', n, n+'_aligned_copy') for n in COPY_BASES]
            for label, first, second in pairs:
                a, b = by[c['case_id'], off, first], by[c['case_id'], off, second]
                win, threshold = decision(a, b)
                comparisons.append({'case_id': c['case_id'], 'input_offset': off, 'comparison': label,
                                    'first': first, 'second': second, 'first_ns': a['median_ns'], 'second_ns': b['median_ns'],
                                    'second_over_first': b['median_ns']/a['median_ns'], 'threshold': threshold,
                                    'decision': 'tie' if win == 'tie' else first if win == 'first' else second})
    write_csv(out / 'comparisons.csv', comparisons)
    save(out / 'summary.json', {'passed': True, 'cases': len(config['cases']), 'operations': len(names),
                               'accepted_rows': sum(x['accepted_duration'] for x in all_rows),
                               'short_attempts_retained': sum(not x['accepted_duration'] for x in all_rows),
                               'public_cells_over_10pct': sum(x['relative_process_range'] > .10 and x['boundary'].startswith('public') for x in perf),
                               'pair_decisions_by_input_offset': {off: dict(collections.Counter(x['decision'] for x in comparisons if x['input_offset'] == off and x['comparison'] == '5x16_vs_6x16')) for off in [0, 16]},
                               'original_results_replaced': False,
                               'note': 'Separate alignment conditions, no pooling or outlier trimming. Copy paths include the recurring copy. Hardware mechanism and internal allocation sensitivity still require review.'})


def parent(config, scope):
    cpu = int(os.environ.get('P2_CPU', '4'))
    allowed = set(os.sched_getaffinity(0))
    assert cpu in allowed
    siblings = parse_cpus(Path(f'/sys/devices/system/cpu/cpu{cpu}/topology/thread_siblings_list').read_text())
    observers = allowed - siblings
    assert observers, 'Another physical core is needed for the observer.'
    os.sched_setaffinity(0, observers)
    config = json.loads(json.dumps(config))
    if scope == 'smoke':
        config['cases'] = [c for c in config['cases'] if c['case_id'] == 's320-i001-n121']
        assert len(config['cases']) == 1
    config['scope'] = scope
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    out = ROOT / 'results/raw' / f'alignment-rerun-{scope}-{stamp}-{os.getpid()}'
    out.mkdir(parents=True, exist_ok=False)
    lock = ROOT / 'build/suite.lock'
    try:
        lock.mkdir()
    except FileExistsError:
        save(out / 'failure.json', {'passed': False, 'error': 'Existing build/suite.lock; inspect active processes. No lock removed.'})
        raise
    stages = []
    terminal, error_terminal = sys.stdout, sys.stderr
    console = (out / 'console.log').open('x', buffering=1)
    sys.stdout, sys.stderr = Tee(terminal, console), Tee(error_terminal, console)

    def run(name, argv):
        print('START', name, flush=True)
        start = time.monotonic()
        with (out / (name+'.log')).open('x') as log:
            p = subprocess.Popen(['taskset', '-c', str(cpu), *argv], cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
            try:
                rc = p.wait()
            except BaseException:
                p.terminate()
                try:
                    p.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    p.kill(); p.wait()
                raise
        stages.append({'name': name, 'argv': argv, 'exit_code': rc, 'seconds': time.monotonic()-start})
        save(out / 'stages.json', stages)
        if rc:
            raise RuntimeError(name+' failed; inspect '+str(out / (name+'.log')))
        print('PASS', name, flush=True)

    try:
        print('Alignment-controlled rerun:', out, flush=True)
        print(len(config['cases']), 'shapes, 47 operations, 2 input placements, 3 processes, 7 batches >=50 ms.', flush=True)
        verify(config, inputs=True)
        save(out / 'run_config.json', config)
        save(out / 'host.json', {'cpu': cpu, 'siblings': sorted(siblings), 'observer_cpus': sorted(observers),
                                 'cpuinfo': Path('/proc/cpuinfo').read_text(), 'loadavg': os.getloadavg()})
        for name in list(config['timing_helper_hashes']) + ['configs/alignment_rerun.json', 'docs/ECE_ALIGNMENT_RERUN.txt', 'tools/validate.py', 'tools/prove_layout.py']:
            dest = out / 'driver_sources' / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, dest)
        # Reuse the hash-verified native executables; no rebuild or compiler change.
        run('guard_pages', ['./build/guard_pages'])
        run('sanitizers', ['./build/guard_sanitized'])
        run('numerical', [sys.executable, 'tools/validate.py', '--lib', 'build/libp2.so', '--out', str(out / 'validation.json')])
        run('zero_packing', [sys.executable, 'tools/prove_layout.py', '--lib', 'build/libp2.so', '--out', str(out / 'layout_proof.json')])
        verify(config)
        with (out / 'core_activity.jsonl').open('x', buffering=1) as activity, (out / 'quiet_windows.jsonl').open('x', buffering=1) as quiet:
            for repeat in range(1, 4):
                print('Waiting for a quiet core, then START repeat', repeat, flush=True)
                quiet_window(siblings, config, quiet)
                env = os.environ.copy()
                env['P2_WORKER_ALLOWED_CPUS'] = ','.join(map(str, sorted(allowed)))
                argv = [sys.executable, '-u', __file__, '--worker', '--out', str(out / f'repeat-{repeat}'), '--repeat', str(repeat)]
                with (out / f'repeat-{repeat}.log').open('x', buffering=1) as log:
                    p = subprocess.Popen(argv, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
                    try:
                        before = cpu_snapshot(siblings)
                        while p.poll() is None:
                            time.sleep(1)
                            after = cpu_snapshot(siblings)
                            activity.write(json.dumps({'utc': datetime.datetime.now(datetime.timezone.utc).isoformat(), 'repeat': repeat,
                                                       'worker_pid': p.pid, 'cpu_busy_fraction': fractions(before, after), 'loadavg': os.getloadavg()})+'\n')
                            before = after
                        if p.returncode:
                            raise RuntimeError(f'Worker {repeat} failed; inspect repeat-{repeat}.log')
                    except BaseException:
                        if p.poll() is None:
                            p.terminate()
                            try:
                                p.wait(timeout=10)
                            except subprocess.TimeoutExpired:
                                p.kill(); p.wait()
                        raise
                verify(config, inputs=True)
                print('PASS repeat', repeat, flush=True)
        summarize(out, config)
        save(out / 'complete.json', {'passed': True, 'scope': scope, 'stages': stages, 'original_results_replaced': False})
        package = ROOT / 'results' / (out.name+'.tar.gz')
        with tarfile.open(package, 'w:gz') as t:
            t.add(out, arcname=str(out.relative_to(ROOT)))
        with tarfile.open(package) as t:
            for member in t:
                if member.isfile():
                    with t.extractfile(member) as stream:
                        while stream.read(1 << 20):
                            pass
        digest = sha(package)
        package.with_suffix('.gz.sha256').write_text(digest+'  '+package.name+'\n')
        print('DONE:', package, '\nSHA256:', digest, flush=True)
        print((out / 'summary.json').read_text(), flush=True)
    except BaseException as exc:
        save(out / 'failure.json', {'passed': False, 'error': str(exc), 'traceback': traceback.format_exc(), 'stages': stages})
        if (out / 'complete.json').exists():
            status = read(out / 'complete.json'); status.update(passed=False, error=str(exc)); save(out / 'complete.json', status)
        print('FAILED. Keep:', out, file=sys.stderr, flush=True)
        raise
    finally:
        sys.stdout, sys.stderr = terminal, error_terminal
        console.close()
        lock.rmdir()


def main():
    target_check()  # Must precede native imports and any experimental execution.
    if os.environ.get('P2_USE_WHEEL', '0') != '0':
        raise RuntimeError('Source baseline required.')
    if os.environ.get('P2_BASELINE_CONFIGURATION') != 'verified-source-matched-compiler':
        raise RuntimeError('Use bash tools/rerun_alignment.sh to set the recorded environment.')
    parser = argparse.ArgumentParser()
    parser.add_argument('--scope', choices=['full', 'smoke'], default='full')
    parser.add_argument('--worker', action='store_true')
    parser.add_argument('--out', type=Path)
    parser.add_argument('--repeat', type=int)
    args = parser.parse_args()
    config = read(args.out.parent / 'run_config.json') if args.worker else read(CONFIG)
    p = config['protocol']
    assert p['independent_processes'] == 3 and p['batches'] == 7
    assert p['minimum_measured_batch_seconds'] == .05 and p['calibration_target_seconds'] == .075
    assert p['input_offsets_mod64'] == [0, 16] and p['output_offset_mod64'] == 0
    assert len(config['operation_names']) == 47
    if args.worker:
        worker(args.out, args.repeat, config)
    else:
        parent(config, args.scope)


if __name__ == '__main__':
    main()
