import collections
import ctypes as ct
import math
import mmap
import os
from pathlib import Path
import sys
import time

import support as s
from plan import grid, schedule, condition, count_rows

ROOT = Path(__file__).resolve().parents[2]


class Buffers:
    def __init__(self, np, x, reference):
        self.maps, self.inputs, self.output = [], {}, None
        for slot in range(2):
            mem = mmap.mmap(-1, x.nbytes + 4096, flags=mmap.MAP_PRIVATE | mmap.MAP_ANONYMOUS,
                            prot=mmap.PROT_READ | mmap.PROT_WRITE)
            self.maps.append(mem)
            touch = np.frombuffer(mem, dtype=np.uint8); touch.fill(0); del touch
            for offset in ([0, 16] if slot == 0 else [0]):
                array = np.ndarray(x.shape, dtype=np.float32, buffer=mem, offset=offset)
                self.inputs[slot, offset] = array
                s.require(s.address(array)['page_offset'] == offset, 'Input offset control failed.')
        mem = mmap.mmap(-1, math.ceil(reference.nbytes / 4096) * 4096,
            flags=mmap.MAP_PRIVATE | mmap.MAP_ANONYMOUS, prot=mmap.PROT_READ | mmap.PROT_WRITE)
        self.maps.append(mem)
        self.output = np.ndarray(reference.shape, dtype=np.float32, buffer=mem); self.output.fill(0)
        s.require(s.address(self.output)['page_offset'] == 0, 'Output offset control failed.')

    def close(self):
        self.inputs.clear(); self.output = None
        for mem in self.maps:
            mem.close()
        self.maps.clear()


def worker(out, repeat, config):
    s.target_check(); out.mkdir(exist_ok=False)
    os.sched_setaffinity(0, {config['cpu']}); s.verify(config)
    sys.path.insert(0, str(ROOT / 'tools'))
    import numpy as np
    import cv2
    from common import Lib, load_case, make_net, ptr, errors
    from benchmark import environment, calibrate, sample
    from candidate import Candidate
    cv2.setNumThreads(1); cv2.ocl.setUseOpenCL(False)
    identity = s.read(out.parent / 'build/identity.json')
    validation = s.read(out.parent / 'candidate_validation.json')
    s.require(validation['passed'] and validation['checks'] == 560 and
              validation['candidate_sha256'] == identity['libpanel5_candidate.so'], 'Candidate validation missing.')
    original = Lib(ROOT / 'build/libp2.so'); lib = original.lib
    original_validation = s.read(ROOT / 'results/raw/validation_native.json')['summary']
    s.require(original_validation['passed'] and original_validation['lib_sha256'] == config['binary_sha256'], 'Original validation missing.')
    candidate = Candidate(out.parent / 'build/libpanel5_candidate.so', identity['libpanel5_candidate.so'])
    frozen_orientation = Candidate(ROOT / config['frozen_orientation']['library'],config['frozen_orientation']['sha256'],expected_variants=config['frozen_orientation']['variant_count'])
    frozen_layout = Candidate(ROOT/config['frozen_layout']['library'],config['frozen_layout']['sha256'],expected_variants=config['frozen_layout']['variant_count'])
    frozen_tile = Candidate(ROOT/config['frozen_tile']['library'],config['frozen_tile']['sha256'],expected_variants=config['frozen_tile']['variant_count'])
    frozen_compact=Candidate(ROOT/config['frozen_compact']['library'],config['frozen_compact']['sha256'],expected_variants=config['frozen_compact']['variant_count'])
    frozen_tail=Candidate(ROOT/config['frozen_tail']['library'],config['frozen_tail']['sha256'],expected_variants=config['frozen_tail']['variant_count'])
    env = environment(original)
    loaded = {str(Path(p).relative_to(ROOT)): digest for p, digest in env['baseline_loaded_libraries'].items()}
    s.require(loaded == config['baseline_library_hashes'] and cv2.__version__ == '4.12.0', 'Baseline mismatch.')
    lib.p2_cycles_open.restype = ct.c_int
    lib.p2_cycles_begin.argtypes = [ct.c_int]
    lib.p2_cycles_end.argtypes = [ct.c_int, ct.POINTER(ct.c_ulonglong)]
    lib.p2_cycles_close.argtypes = [ct.c_int]
    fd = lib.p2_cycles_open()
    env.update(repeat=repeat, pid=os.getpid(), project_root=str(ROOT), protocol=config['protocol'],
               candidate_sha256=identity['libpanel5_candidate.so'], frozen_orientation_sha256=config['frozen_orientation']['sha256'], frozen_layout_sha256=config['frozen_layout']['sha256'], frozen_tile_sha256=config['frozen_tile']['sha256'], frozen_compact_sha256=config['frozen_compact']['sha256'], frozen_tail_sha256=config['frozen_tail']['sha256'], counter_fd_status=fd,
               allocator_environment={k: os.environ.get(k) for k in ['LD_PRELOAD', 'LD_LIBRARY_PATH', 'MALLOC_ARENA_MAX', 'MALLOC_PERTURB_']})
    s.save(out / 'environment.json', env)
    s.require(fd >= 0, 'Hardware user cycles unavailable.')
    p = config['protocol']; ids = {v['name']: v['id'] for v in config['variants']}
    lookup = {c['case_id']: c for c in s.read(ROOT / 'data/cases/cases.json')}
    accepted = shorts = 0
    try:
        with (out / 'samples.jsonl').open('x', buffering=1) as raw, \
             (out / 'calibration.jsonl').open('x', buffering=1) as calibration, \
             (out / 'output_checks.jsonl').open('x', buffering=1) as checks, \
             (out / 'allocations.jsonl').open('x', buffering=1) as allocations, \
             (out / 'quiet_windows.jsonl').open('x', buffering=1) as quiet:
            for ci, case in enumerate(config['cases']):
                s.quiet(config['siblings'], config, quiet)
                x, w, bias, reference = load_case(lookup[case['case_id']])
                buffers = None; h = None; h2 = None; h3 = None; h4 = None; h5 = None; h6 = None; ctx = None; net = None; f = xx = yy = None
                try:
                    buffers = Buffers(np, x, reference)
                    ctx = original.context(x, w, bias, direct_only=True)
                    h2 = frozen_orientation.context(x,w,bias)
                    h3 = frozen_layout.context(x,w,bias)
                    h4 = frozen_tile.context(x,w,bias)
                    h5 = frozen_compact.context(x,w,bias)
                    h6 = frozen_tail.context(x,w,bias)
                    setup_start=time.perf_counter_ns()
                    h = candidate.context(x, w, bias)
                    setup_ns=time.perf_counter_ns()-setup_start
                    packed_bytes=int(candidate.lib.p5_packed_weight_bytes(h))
                    s.require(packed_bytes == (((case['O']//5)*5+(case['O']//6)*6)*case['C']*4+((case['O']//6)*case['C']*48 if (case['C'],case['S'],case['O']) in {(256,400,256),(384,100,256)} else 0)+(case['O']*case['C']*4 if (case['C'],case['S'],case['O'])==(384,100,256) else 0)), 'Packed5 extent mismatch.')
                    net = make_net(x, w, bias)
                    yy = buffers.output
                    allocation = {'case_id': case['case_id'], 'original_context': hex(ctx.h),
                        'candidate_context': hex(h), 'frozen_orientation_context': hex(h2), 'frozen_layout_context':hex(h3), 'frozen_tile_context':hex(h4), 'frozen_compact_context':hex(h5), 'frozen_tail_context':hex(h6), 'opencv_context': hex(id(net)),
                        'input_states': [{'slot': slot, 'offset': offset, **s.address(array)}
                                         for (slot, offset), array in buffers.inputs.items()],
                        'output': s.address(yy), 'candidate_variants_share_context': True,
                        'candidate_setup_ns': setup_ns, 'prepared_weight_bytes': packed_bytes,
                        'workspace_bytes':int(candidate.lib.p5_workspace_bytes(h)),
                        'owned_context_buffers': 'unobserved; same candidate context for all candidate variants'}
                    s.emit(allocations, allocation)

                    def operation(item):
                        xx = buffers.inputs[item['input_slot'], item['input_offset']]
                        xp, yp, name = ptr(xx), ptr(yy), item['variant']
                        if name == 'opencv_4.12':
                            def call():
                                net.setInput(xx); return net.forward()
                        elif name == 'original_panel64':
                            def call(): return lib.p2_run(ctx.h, xp, yp, 8)
                        elif name == 'frozen_orientation_best':
                            def call(): return frozen_orientation.lib.p5_run(h2,xp,yp,case['orientation_variant_id'])
                        elif name == 'frozen_layout_best':
                            def call(): return frozen_layout.lib.p5_run(h3,xp,yp,case['layout_variant_id'])
                        elif name == 'frozen_tile_best':
                            def call(): return frozen_tile.lib.p5_run(h4,xp,yp,case['tile_variant_id'])
                        elif name=='frozen_compact_best':
                            def call():return frozen_compact.lib.p5_run(h5,xp,yp,case['compact_variant_id'])
                        elif name=='frozen_tail_best':
                            def call():return frozen_tail.lib.p5_run(h6,xp,yp,case['tail_variant_id'])
                        else:
                            def call(): return candidate.lib.p5_run(h, xp, yp, ids[name])
                        return call, xx

                    def check(item, stage):
                        call, array = operation(item); np.copyto(array, x)
                        value = call()
                        if item['variant'] == 'opencv_4.12': actual = value
                        else:
                            s.require(value == 0, 'Native check call failed.'); actual = yy
                        result = errors(actual, reference)
                        s.emit(checks, dict(case_id=case['case_id'], **item, stage=stage,
                            observed_output=s.address(actual), **result))
                        s.require(result['passed'], 'Timed-condition output mismatch.')

                    for item in grid(config, case): check(item, 'prefault')
                    s.save(out / (case['case_id'] + '-maps.json'), {
                        'maps': Path('/proc/self/maps').read_text(), 'numa_maps': Path('/proc/self/numa_maps').read_text()})
                    sequence = list(schedule(config, case, repeat, ci))
                    remaining = collections.Counter(condition(r) for r in sequence); counts = {}
                    for sequence_index, item in enumerate(sequence):
                        key = condition(item); f, xx = operation(item)
                        np.copyto(xx, x)  # shared overlapping0/16 views restored OUTSIDE timing
                        if key not in counts:
                            check(item, 'before')
                            for _ in range(p['warmup_calls']): f()
                            begin = s.stamp(); counts[key] = calibrate(f, p['calibration_target_seconds'])
                            s.emit(calibration, dict(case_id=case['case_id'], **item, start=begin,
                                end=s.stamp(), iterations=counts[key]))
                        for attempt in range(p['duration_retries_max']):
                            for _ in range(p['warmup_calls']): f()
                            n = counts[key]; row = s.measured(f, n, lib, fd, sample, config['siblings'])
                            duration_ok = row['elapsed_ns'] >= p['minimum_measured_batch_seconds'] * 1e9
                            name = item['variant']; opencv = name == 'opencv_4.12'
                            handle = hex(id(net)) if opencv else hex(ctx.h) if name == 'original_panel64' else hex(h2) if name == 'frozen_orientation_best' else hex(h3) if name == 'frozen_layout_best' else hex(h4) if name=='frozen_tile_best' else hex(h5) if name=='frozen_compact_best' else hex(h6) if name=='frozen_tail_best' else hex(h)
                            row.update(case_id=case['case_id'], C=case['C'], S=case['S'], O=case['O'],
                                repeat=repeat, pid=os.getpid(), sequence_index=sequence_index, **item,
                                duration_attempt=attempt, accepted_duration=duration_ok,
                                input_buffer=s.address(xx), output_buffer=None if opencv else s.address(yy),
                                context_handle=handle, boundary='public', recurring_alignment_copy=False,
                                useful_flops=2 * case['C'] * case['S'] * case['O'])
                            row['possible_descheduling'] = row['thread_cpu_ns'] < .98 * row['elapsed_ns']
                            s.emit(raw, row)
                            s.require(row['core_cycles_user'] is not None and row['counter_running_ratio'] >= .99,
                                      'Invalid cycles; record kept, attempt stopped.')
                            if duration_ok: accepted += 1; break
                            shorts += 1
                            counts[key] = max(n + 1, math.ceil(n * p['minimum_measured_batch_seconds'] *
                                1e9 / max(1, row['elapsed_ns']) * 1.25))
                        else: raise RuntimeError('Duration retries exhausted; keep attempt.')
                        remaining[key] -= 1
                        if remaining[key] == 0: check(item, 'after')
                    s.require(lib.p2_packed_bytes(ctx.h) == 0 and
                              all(lib.p2_layout_calls(ctx.h, n) == 0 for n in range(3)), 'Original unexpectedly packed.')
                finally:
                    f = xx = yy = None; net = None
                    if h is not None: candidate.lib.p5_destroy(h)
                    if h2 is not None: frozen_orientation.lib.p5_destroy(h2)
                    if h3 is not None: frozen_layout.lib.p5_destroy(h3)
                    if h4 is not None: frozen_tile.lib.p5_destroy(h4)
                    if h5 is not None: frozen_compact.lib.p5_destroy(h5)
                    if h6 is not None: frozen_tail.lib.p5_destroy(h6)
                    if ctx is not None: ctx.close()
                    if buffers is not None: buffers.close()
                print(case['case_id'], 'complete', flush=True)
        s.require(accepted == count_rows(config), 'Incomplete timing grid.')
        s.save(out / 'complete.json', {'passed': True, 'accepted_rows': accepted, 'short_attempts_retained': shorts})
    finally: lib.p2_cycles_close(fd)
