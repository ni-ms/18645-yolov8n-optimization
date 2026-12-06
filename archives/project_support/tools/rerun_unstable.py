#!/usr/bin/env python3
"""Separate ECE-only timing follow-up. Imports native code only in target workers."""
import argparse
import collections
import contextlib
import datetime
import hashlib
import json
import math
import os
import platform
import resource
import shutil
import statistics
import subprocess
import sys
import tarfile
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / 'configs/unstable_rerun.json'


def read(path):
    return json.loads(Path(path).read_text())


def save(path, value):
    Path(path).write_text(json.dumps(value, indent=2) + '\n')


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for data in iter(lambda: f.read(1 << 20), b''):
            h.update(data)
    return h.hexdigest()


def target_check():
    if platform.system() != 'Linux' or platform.machine() != 'x86_64' or platform.node().split('.')[0] != 'ece006':
        raise RuntimeError('ECE006 Linux x86_64 only. No local kernel execution.')
    cpuinfo = Path('/proc/cpuinfo').read_text()
    if 'E5-2640 v4' not in cpuinfo or ' avx2 ' not in cpuinfo or ' fma ' not in cpuinfo:
        raise RuntimeError('Declared Broadwell CPU/ISA mismatch.')


def parse_cpus(text):
    result = set()
    for group in text.strip().split(','):
        ends = group.split('-')
        result.update(range(int(ends[0]), int(ends[-1]) + 1))
    return result


def cpu_snapshot(cpus):
    result = {}
    for line in Path('/proc/stat').read_text().splitlines():
        fields = line.split()
        if fields and fields[0] in {f'cpu{n}' for n in cpus}:
            # guest/guest_nice are already included in user/nice.
            values = list(map(int, fields[1:9]))
            result[int(fields[0][3:])] = {'total': sum(values), 'idle': sum(values[3:5])}
    return result


def fractions(before, after):
    return {str(n): max(0., min(1., 1 - (after[n]['idle'] - before[n]['idle']) / max(1, after[n]['total'] - before[n]['total']))) for n in before}


def quiet_window(cpus, config, log):
    protocol = config['protocol']
    deadline = time.monotonic() + protocol['quiet_wait_max_seconds']
    while time.monotonic() < deadline:
        before = cpu_snapshot(cpus)
        time.sleep(protocol['quiet_window_seconds'])
        busy = fractions(before, cpu_snapshot(cpus))
        passed = all(x <= protocol['quiet_max_fraction'] for x in busy.values())
        log.write(json.dumps({'utc': datetime.datetime.now(datetime.timezone.utc).isoformat(), 'quiet_window_busy_fraction': busy, 'passed': passed}) + '\n')
        log.flush()
        if passed:
            return
    raise RuntimeError('Selected CPU/SMT sibling stayed busy. Attempt preserved; choose a quieter P2_CPU or try later. No timing samples were filtered.')


def verify(config, inputs=False):
    for field in ['build_identities', 'compiled_source_hashes', 'baseline_library_hashes', 'timing_helper_hashes']:
        for path, digest in config[field].items():
            if sha(ROOT / path) != digest:
                raise RuntimeError(f'{field} identity mismatch: {path}; use the original native build and source baseline.')
    if inputs:
        for path, digest in config['input_hashes'].items():
            if sha(ROOT / path) != digest:
                raise RuntimeError('Frozen selected input changed: ' + path)


def usage_snapshot():
    kind = getattr(resource, 'RUSAGE_THREAD', resource.RUSAGE_SELF)
    r = resource.getrusage(kind)
    return {'thread_cpu_ns': time.thread_time_ns(), 'voluntary_context_switches': r.ru_nvcsw,
            'involuntary_context_switches': r.ru_nivcsw, 'minor_faults': r.ru_minflt, 'major_faults': r.ru_majflt}


def worker(out, repeat, config):
    cpu = int(os.environ['P2_CPU'])
    if cpu not in os.sched_getaffinity(0):
        raise RuntimeError('P2_CPU is outside permitted affinity.')
    os.sched_setaffinity(0, {cpu})
    # Import and allocate only after pinning: retain first-touch locality.
    import ctypes as ct
    import numpy as np
    import cv2
    from common import Lib, NAMES, VARIANTS, errors, load_case, make_net, ptr
    from benchmark import calibrate, environment, sample

    out.mkdir(exist_ok=False)
    verify(config)
    cv2.setNumThreads(1)
    cv2.ocl.setUseOpenCL(False)
    lib = Lib(ROOT / 'build/libp2.so')
    assert lib.lib.p2_has_avx2_fma()
    validation = read(ROOT / 'results/raw/validation_native.json')['summary']
    assert validation['passed'] and validation['lib_sha256'] == config['binary_sha256'] and validation['real_cases'] == 500
    meta = environment(lib)
    loaded = {str(Path(path).relative_to(ROOT)): digest for path, digest in meta['baseline_loaded_libraries'].items()}
    assert loaded == config['baseline_library_hashes'], 'Loaded baseline identity differs from the original study.'
    meta.update(protocol=config['protocol'], parent_run=config['parent_run'], repeat=repeat,
                libc_gc_policy='Python GC unchanged', allocator_environment={k: os.environ.get(k) for k in ['MALLOC_ARENA_MAX', 'MALLOC_PERTURB_', 'LD_PRELOAD']},
                context_diagnostics_scope='Thread CPU time and rusage bracket the sample helper, including counter-control overhead outside elapsed_ns.')
    l = lib.lib
    l.p2_cycles_open.restype = ct.c_int
    l.p2_cycles_begin.argtypes = [ct.c_int]
    l.p2_cycles_end.argtypes = [ct.c_int, ct.POINTER(ct.c_ulonglong)]
    l.p2_cycles_close.argtypes = [ct.c_int]
    fd = l.p2_cycles_open()
    meta['hardware_cycle_counter_status'] = 'available' if fd >= 0 else 'unavailable errno ' + str(-fd)
    save(out / 'environment.json', meta)
    case_lookup = {c['case_id']: c for c in read(ROOT / 'data/cases/cases.json')}
    siblings = parse_cpus(Path(f'/sys/devices/system/cpu/cpu{cpu}/topology/thread_siblings_list').read_text())
    raw_count = short_count = accepted_count = 0
    try:
        with (out / 'samples.jsonl').open('x', buffering=1) as raw, (out / 'calibration.jsonl').open('x', buffering=1) as calibration, (out / 'quiet_windows.jsonl').open('x', buffering=1) as quiet:
            for selected in config['cases']:
                # No core is reserved: this checks only the immediately preceding window.
                quiet_window(siblings, config, quiet)
                c = case_lookup[selected['case_id']]
                x, w, b, stored = load_case(c)
                C, S, O = x.shape[1], int(np.prod(x.shape[2:])), w.shape[0]
                Op = (O + 7) // 8 * 8
                y = np.empty_like(stored)
                xp, yp = ptr(x), ptr(y)
                allocation = {name: {'address': hex(int(a.ctypes.data)), 'mod64': int(a.ctypes.data) % 64, 'mod4096': int(a.ctypes.data) % 4096} for name, a in [('x', x), ('w', w), ('b', b), ('y', y)]}
                save(out / (c['case_id'] + '-allocation.json'), {'public_buffers': allocation, 'input_channel_stride_bytes': 4*S, 'internal_context_addresses': 'not exposed by the unchanged ABI', 'alignment_policy': 'unchanged NumPy/public context allocation; addresses recorded, no ASLR or allocator override'})
                with lib.context(x, w, b) as ctx, lib.context(x, w, b, direct_only=True) as direct_ctx:
                    funcs = collections.OrderedDict((NAMES[v], lambda v=v: l.p2_run(ctx.h if VARIANTS[v]['kind'] == 'packed' else direct_ctx.h, xp, yp, v)) for v in range(len(VARIANTS)))
                    for name, f in funcs.items():
                        assert f() == 0
                        assert errors(y, stored)['passed'], (c['case_id'], name)
                    net = make_net(x, w, b)
                    def opencv():
                        net.setInput(x)
                        return net.forward()
                    current = opencv()
                    assert errors(current, stored)['passed']
                    funcs['opencv_4.12'] = opencv
                    assert l.p2_prepare(ctx.h, xp) == 0
                    for v in [6, 7]:
                        funcs[NAMES[v] + '_prepared'] = lambda v=v: l.p2_compute(ctx.h, v)
                    funcs['input_pack_only'] = lambda: l.p2_prepare(ctx.h, xp)
                    funcs['output_unpack_only'] = lambda: l.p2_finish(ctx.h, yp)
                    assert len(funcs) == 44
                    iterations = {}
                    for name, f in funcs.items():
                        for _ in range(5):
                            f()
                        iterations[name] = calibrate(f, config['protocol']['calibration_target_seconds'])
                        calibration.write(json.dumps({'case_id': c['case_id'], 'variant': name, 'iterations': iterations[name], 'calibration_target_seconds': config['protocol']['calibration_target_seconds']}) + '\n')
                    order = list(funcs)
                    for batch in range(config['protocol']['batches']):
                        offset = (batch + selected['representative_index'] + 11*(repeat-1)) % len(order)
                        for name in order[offset:] + order[:offset]:
                            f = funcs[name]
                            for attempt in range(config['protocol']['duration_retries_max']):
                                for _ in range(5):
                                    f()
                                n = iterations[name]
                                before = usage_snapshot()
                                dt, cycles, ratio = sample(f, n, l, fd)
                                after = usage_snapshot()
                                accepted = dt >= config['protocol']['minimum_measured_batch_seconds']*1e9
                                useful = 0 if name.endswith('_only') else 2*O*C*S
                                row = {'case_id': c['case_id'], 'shape_id': c['shape_id'], 'C': C, 'S': S, 'O': O,
                                       'variant': name, 'boundary': 'conversion' if name.endswith('_only') else 'prepared' if name.endswith('_prepared') else 'public',
                                       'repeat': repeat, 'batch': batch, 'duration_attempt': attempt, 'iterations': n, 'elapsed_ns': dt,
                                       'ns_per_call': dt/n, 'useful_flops': useful, 'arithmetic_flops_executed_model': 0 if not useful else 2*(Op if name.startswith('packed') else O)*C*S,
                                       'core_cycles_user': cycles, 'counter_running_ratio': ratio,
                                       'useful_flops_per_user_core_cycle': useful*n/cycles if cycles and useful else None,
                                       'accepted_duration': accepted, 'duration_note': None if accepted else 'short measured batch retained; increase iterations and retry'}
                                row.update({k: after[k]-before[k] for k in before})
                                # Diagnostic flags do not discard slow or interrupted samples.
                                row['possible_descheduling'] = row['thread_cpu_ns'] < .98*dt
                                raw.write(json.dumps(row)+'\n')
                                raw_count += 1
                                if accepted:
                                    accepted_count += 1
                                    break
                                short_count += 1
                                iterations[name] = max(n+1, math.ceil(n*config['protocol']['minimum_measured_batch_seconds']*1e9/dt*1.25))
                            else:
                                raise RuntimeError('Could not meet minimum duration; all attempts retained.')
                    print(c['case_id'], '44 operations complete', flush=True)
        save(out/'complete.json', {'passed': True, 'cases': len(config['cases']), 'operations': 44, 'batches': config['protocol']['batches'], 'accepted_rows': accepted_count, 'total_rows': raw_count, 'short_attempts_retained': short_count})
    finally:
        if fd >= 0:
            l.p2_cycles_close(fd)


def summarize(out, config):
    import csv
    grouped = collections.defaultdict(list)
    all_rows = []
    fingerprints = []
    for i in range(1, config['protocol']['independent_processes']+1):
        folder = out/f'repeat-{i}'
        assert read(folder/'complete.json')['passed']
        env = read(folder/'environment.json')
        fingerprints.append(json.dumps({k: env[k] for k in ['lib_sha256', 'source_hashes', 'baseline_loaded_libraries', 'affinity', 'protocol']}, sort_keys=True))
        rows = [json.loads(s) for s in (folder/'samples.jsonl').read_text().splitlines()]
        expected = {(c['case_id'], n, b) for c in config['cases'] for n in config['operation_names'] for b in range(config['protocol']['batches'])}
        accepted = [x for x in rows if x['accepted_duration']]
        assert len(accepted) == len(expected) and {(x['case_id'],x['variant'],x['batch']) for x in accepted} == expected
        for row in accepted:
            grouped[row['case_id'],row['variant'],i].append(row['ns_per_call'])
        all_rows.extend(rows)
    assert len(set(fingerprints)) == 1, 'Binary/source/baseline/CPU/protocol changed between processes.'
    perf = []
    for c in config['cases']:
        for name in config['operation_names']:
            medians = [statistics.median(grouped[c['case_id'],name,i]) for i in range(1,config['protocol']['independent_processes']+1)]
            center = statistics.median(medians)
            xs = [x for x in all_rows if x['case_id']==c['case_id'] and x['variant']==name and x['accepted_duration']]
            perf.append({'case_id': c['case_id'], 'variant': name, 'median_ns': center, 'min_process_median_ns': min(medians), 'max_process_median_ns': max(medians),
                         'relative_process_range': (max(medians)-min(medians))/center, 'still_unstable_over_10pct': (max(medians)-min(medians))/center>.10,
                         'useful_GFLOPs': xs[0]['useful_flops']/center, 'descheduling_flags': sum(x['possible_descheduling'] for x in xs),
                         'involuntary_context_switches': sum(x['involuntary_context_switches'] for x in xs), 'major_faults': sum(x['major_faults'] for x in xs),
                         'process_medians_ns': json.dumps(medians)})
    with (out/'performance.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(perf[0]));w.writeheader();w.writerows(perf)
    pairs=[];by={(x['case_id'],x['variant']):x for x in perf}
    for c in config['cases']:
        a,b=by[c['case_id'],'direct_5x16'],by[c['case_id'],'direct_6x16']
        threshold=max(.02,a['relative_process_range'],b['relative_process_range'])
        gap=max(a['median_ns'],b['median_ns'])/min(a['median_ns'],b['median_ns'])-1
        pairs.append({'case_id': c['case_id'],'5x16_ns':a['median_ns'],'6x16_ns':b['median_ns'],'threshold':threshold,'decision':'tie' if gap<=threshold else '5x16' if a['median_ns']<b['median_ns'] else '6x16'})
    with (out/'comparison_5x16_6x16.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(pairs[0]));w.writeheader();w.writerows(pairs)
    save(out/'summary.json', {'parent_run': config['parent_run'], 'followup_only': True, 'original_results_replaced': False,
         'accepted_rows': sum(x['accepted_duration'] for x in all_rows), 'short_attempts_retained':sum(not x['accepted_duration'] for x in all_rows),
         'public_cells_still_over_10pct':sum(x['still_unstable_over_10pct'] and x['variant'] in config['public_operation_names'] for x in perf),
         'pair_decisions':dict(collections.Counter(x['decision'] for x in pairs)), 'note':'All duration-qualified slow/interrupted samples are retained in the summary. No outlier trimming; causes require review.'})


def parent(config):
    target_check()
    if os.environ.get('P2_USE_WHEEL','0') != '0':
        raise RuntimeError('Source baseline required.')
    cpu=int(os.environ.get('P2_CPU','4'))
    if cpu not in os.sched_getaffinity(0):
        raise RuntimeError('P2_CPU is not allowed.')
    siblings=parse_cpus(Path(f'/sys/devices/system/cpu/cpu{cpu}/topology/thread_siblings_list').read_text())
    # Keep the observer off this physical core so it does not compete with workers.
    initial_allowed=set(os.sched_getaffinity(0))
    observers=initial_allowed-siblings
    if not observers:
        raise RuntimeError('Need another permitted physical core for the observer.')
    os.sched_setaffinity(0,observers)
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    out=ROOT/'results/raw'/f'unstable-followup-{stamp}-{os.getpid()}'
    out.mkdir(parents=True,exist_ok=False)
    lock=ROOT/'build/suite.lock'
    lock.mkdir()  # Never remove an existing lock automatically.
    try:
        terminal=sys.stdout
        print('Timing follow-up folder:',out,flush=True)
        print('16 selected shapes, all 44 operations; five processes, seven batches >=50 ms.',flush=True)
        for name in ['tools/rerun_unstable.py','tools/rerun_unstable.sh','tools/common.py','tools/benchmark.py','configs/unstable_rerun.json']:
            dest=out/'driver_sources'/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/name,dest)
        with (out/'console.log').open('x',buffering=1) as console, contextlib.redirect_stdout(console), contextlib.redirect_stderr(console):
            print('Timing follow-up folder:',out,flush=True)
            print('Selected CPU:',cpu,'SMT siblings:',sorted(siblings),'observer CPUs:',sorted(observers),flush=True)
            verify(config,inputs=True)
            validation=read(ROOT/'results/raw/validation_native.json')['summary']
            assert validation['passed'] and validation['lib_sha256']==config['binary_sha256']
            config=dict(config)
            variants=read(ROOT/'configs/variants.json')
            config['public_operation_names']=[d['name'] for d in variants]+['opencv_4.12']
            config['operation_names']=config['public_operation_names']+['packed_4x8_prepared','packed_12x8_prepared','input_pack_only','output_unpack_only']
            save(out/'run_config.json',config)
            save(out/'host.json', {'host':platform.node(),'cpu':cpu,'siblings':sorted(siblings),'observer_cpus':sorted(observers),'loadavg':os.getloadavg(),'topology':subprocess.getoutput('lscpu'),'cpuinfo':Path('/proc/cpuinfo').read_text()})
            with (out/'core_activity.jsonl').open('x',buffering=1) as activity, (out/'quiet_windows.jsonl').open('x',buffering=1) as quiet:
                for repeat in range(1,config['protocol']['independent_processes']+1):
                    print('Waiting for a quiet core, then START repeat',repeat,file=terminal,flush=True)
                    quiet_window(siblings,config,quiet)
                    argv=[sys.executable,'-u',str(ROOT/'tools/rerun_unstable.py'),'--worker','--out',str(out/f'repeat-{repeat}'),'--repeat',str(repeat)]
                    with (out/f'repeat-{repeat}.log').open('x',buffering=1) as log:
                        # Parent affinity excludes the worker core; worker restores the allowed
                        # set passed through an explicit environment before selecting its CPU.
                        env=os.environ.copy();env['P2_WORKER_ALLOWED_CPUS']=','.join(map(str,sorted(initial_allowed)))
                        p=subprocess.Popen(argv,cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT)
                        try:
                            before=cpu_snapshot(siblings)
                            while p.poll() is None:
                                time.sleep(1)
                                after=cpu_snapshot(siblings)
                                activity.write(json.dumps({'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'repeat':repeat,'worker_pid':p.pid,'cpu_busy_fraction':fractions(before,after),'loadavg':os.getloadavg()})+'\n');before=after
                            if p.returncode:
                                raise RuntimeError(f'Worker {repeat} failed; see repeat-{repeat}.log')
                        except BaseException:
                            if p.poll() is None:
                                p.terminate()
                                try:p.wait(timeout=10)
                                except subprocess.TimeoutExpired:p.kill();p.wait()
                            raise
                    verify(config)
                    print('PASS repeat',repeat,flush=True)
                    print('PASS repeat',repeat,file=terminal,flush=True)
            summarize(out,config)
            save(out/'complete.json',{'passed':True,'parent_run':config['parent_run'],'case_count':len(config['cases']),'protocol':config['protocol'],'original_results_replaced':False})
        package=ROOT/'results'/(out.name+'.tar.gz')
        with tarfile.open(package,'w:gz') as t:
            t.add(out,arcname=str(out.relative_to(ROOT)))
        digest=sha(package)
        package.with_suffix(package.suffix+'.sha256').write_text(digest+'  '+package.name+'\n')
        with tarfile.open(package) as t:
            for m in t:
                if m.isfile():
                    with t.extractfile(m) as stream:
                        while stream.read(1<<20):
                            pass
        print('DONE:',package,flush=True)
        print('SHA256:',digest,flush=True)
        print((out/'summary.json').read_text(),flush=True)
    except BaseException as exc:
        save(out/'failure.json',{'passed':False,'error':str(exc),'traceback':traceback.format_exc(),'preserved_attempt':str(out)})
        if (out/'complete.json').exists():
            status=read(out/'complete.json');status.update(passed=False,error=str(exc));save(out/'complete.json',status)
        print('FAILED. Keep this attempt:',out,file=sys.stderr,flush=True)
        raise
    finally:
        lock.rmdir()


def main():
    target_check()  # Before any imports/loads of the experimental library.
    parser=argparse.ArgumentParser();parser.add_argument('--worker',action='store_true');parser.add_argument('--out',type=Path);parser.add_argument('--repeat',type=int)
    args=parser.parse_args();config=read(CONFIG)
    if args.worker:
        allowed=parse_cpus(os.environ['P2_WORKER_ALLOWED_CPUS'])
        os.sched_setaffinity(0,allowed)
        worker(args.out,args.repeat,config)
    else:
        parent(config)


if __name__=='__main__':
    main()
