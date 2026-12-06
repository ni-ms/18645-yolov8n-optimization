"""ECE-only coarse phase diagnostic; uses the unchanged public-call timer."""
from pathlib import Path
import ctypes as ct
import json
import math
import os
import sys

R = Path('/scratch/nmsharma/project2_1x1')


def work(out, source):
    assert os.uname().nodename.split('.')[0] == 'ece006'
    sys.path.insert(0, str(R / 'diagnostics/phase_timing_v1'))
    import support as s
    from candidate import Candidate
    from worker import Buffers
    sys.path.insert(0, str(R / 'tools'))
    import numpy as np
    from common import Lib, load_case, ptr, errors
    from benchmark import calibrate, sample
    cfg = s.read(source / 'run_config.json')
    s.verify(cfg)
    os.sched_setaffinity(0, {18})
    out.mkdir()
    repeat = int(out.name.split('-')[-1])
    identities = s.read(source / 'build/identity.json')
    cand = Candidate(source / 'build/libpanel5_candidate.so', identities['libpanel5_candidate.so'])
    frozen = Candidate(R / cfg['frozen_tile']['library'], cfg['frozen_tile']['sha256'])
    old = Candidate(R / cfg['frozen_tail']['library'], cfg['frozen_tail']['sha256'])
    spec = next(row for row in s.read(R / 'data/cases/cases.json') if row['case_id'] == 's640-i001-n074')
    x, w, bias, ref = load_case(spec)
    original = Lib(R / 'build/libp2.so')
    ctx = original.context(x, w, bias, direct_only=True)
    lib = original.lib
    lib.p2_cycles_open.restype = ct.c_int
    lib.p2_cycles_begin.argtypes = [ct.c_int]
    lib.p2_cycles_end.argtypes = [ct.c_int, ct.POINTER(ct.c_ulonglong)]
    lib.p2_cycles_close.argtypes = [ct.c_int]
    fd = lib.p2_cycles_open()
    assert fd >= 0
    h, hf, ho = (c.context(x, w, bias) for c in [cand, frozen, old])
    buffers = Buffers(np, x, ref)
    yy = buffers.output
    yp = ptr(yy)
    cl = cand.lib
    cl.p5_phase_attach.argtypes = [ct.c_int]
    cl.p5_phase_read.argtypes = [ct.POINTER(ct.c_uint64), ct.c_size_t]
    cl.p5_phase_empty.argtypes = cl.p5_phase_read.argtypes
    assert cl.p5_phase_attach(fd) == 0, 'User RDPMC unavailable; keep failed attempt'
    state_list = [(0, 0), (1, 0), (0, 16)]
    labels = ['compact_uninstrumented', 'compact_phase_timed', 'frozen_working_baseline', 'frozen_90_reference']
    calls = {}
    arrays = {}
    p = cfg['protocol']
    try:
        for slot, off in state_list:
            xx = buffers.inputs[slot, off]
            xp = ptr(xx)
            for label in labels + ['original_anchor']:
                if label == 'compact_uninstrumented':
                    f = lambda xp=xp: cl.p5_run(h, xp, yp, 0)
                elif label == 'compact_phase_timed':
                    f = lambda xp=xp: cl.p5_run(h, xp, yp, 1)
                elif label == 'frozen_working_baseline':
                    f = lambda xp=xp: frozen.lib.p5_run(hf, xp, yp, 1)
                elif label == 'frozen_90_reference':
                    f = lambda xp=xp: old.lib.p5_run(ho, xp, yp, 1)
                else:
                    f = lambda xp=xp: lib.p2_run(ctx.h, xp, yp, 8)
                calls[label, slot, off] = f
                arrays[label, slot, off] = xx
        s.save(out / 'allocations.json', dict(pid=os.getpid(), repeat=repeat, affinity=sorted(os.sched_getaffinity(0)),
            candidate_sha256=identities['libpanel5_candidate.so'], exact_baseline_sha256=cfg['frozen_tile']['sha256'],
            historical90_sha256=cfg['frozen_tail']['sha256'], context=hex(h), baseline_context=hex(hf), historical90_context=hex(ho),
            inputs=[dict(slot=slot, offset=off, **s.address(buffers.inputs[slot, off])) for slot, off in state_list], output=s.address(yy),
            same_context_two_new_variants=True, separate_reference_contexts=True))
        with (out / 'quiet_windows.jsonl').open('x', buffering=1) as quiet, \
             (out / 'samples.jsonl').open('x', buffering=1) as raw, \
             (out / 'output_checks.jsonl').open('x', buffering=1) as checks, \
             (out / 'calibration.jsonl').open('x', buffering=1) as cal:
            s.quiet([18, 38], cfg, quiet)
            empty = (ct.c_uint64 * 3)()
            assert lib.p2_cycles_begin(fd) == 0
            assert cl.p5_phase_empty(empty, 3) == 0
            counters = (ct.c_ulonglong * 3)()
            assert lib.p2_cycles_end(fd, counters) == 0
            s.save(out / 'empty_probe.json', dict(pairs=10000, minimum_cycles=int(empty[0]), maximum_cycles=int(empty[1]),
                sum_cycles=int(empty[2]), mean_cycles=empty[2] / 10000, hardware_counter_running=int(counters[2]),
                note='Back-to-back serialized counter-read cost; no subtraction from phase intervals or speed forecast'))

            def check(key, stage):
                np.copyto(arrays[key], x)
                assert calls[key]() == 0
                result = errors(yy, ref)
                s.emit(checks, dict(label=key[0], slot=key[1], offset=key[2], stage=stage, **result))
                assert result['passed']

            counts = {}
            for key in calls:
                check(key, 'prefault')
                check(key, 'before')
                for _ in range(5):
                    assert calls[key]() == 0
                counts[key] = calibrate(calls[key], .075)
                s.emit(cal, dict(label=key[0], slot=key[1], offset=key[2], iterations=counts[key]))
            accepted = shorts = sequence = 0
            for rnd in range(7):
                states = state_list[(repeat + rnd) % 3:] + state_list[:(repeat + rnd) % 3]
                if (repeat + rnd) % 2:
                    states.reverse()
                for slot, off in states:
                    k = (repeat + rnd) % 4
                    order = labels[k:] + labels[:k]
                    if (repeat + rnd) % 2:
                        order.reverse()
                    for position, label in enumerate(['original_anchor', *order, 'original_anchor']):
                        key = label, slot, off
                        np.copyto(arrays[key], x)
                        for attempt in range(p['duration_retries_max']):
                            for _ in range(5):
                                assert calls[key]() == 0
                            cl.p5_phase_reset()
                            n = counts[key]
                            row = s.measured(calls[key], n, lib, fd, sample, [18, 38])
                            phases = (ct.c_uint64 * 8)()
                            assert cl.p5_phase_read(phases, 8) == 0
                            ok = row['elapsed_ns'] >= 50_000_000
                            row.update(label=label, repeat=repeat, round=rnd, slot=slot, offset=off, position=position,
                                sequence=sequence, accepted_duration=ok, duration_attempt=attempt, iterations=n,
                                cycles_per_call=None if row['core_cycles_user'] is None else row['core_cycles_user'] / n,
                                possible_descheduling=row['thread_cpu_ns'] < .98 * row['elapsed_ns'],
                                phase_counts=dict(zip(['calls', 'copy_cycles', 'compute_cycles', 'fence_cycles', 'panels', 'invalid_reads', 'inner_cycles', 'reserved'], map(int, phases))))
                            s.emit(raw, row)
                            assert row['core_cycles_user'] is not None and row['counter_running_ratio'] >= .99
                            if label == 'compact_phase_timed':
                                assert phases[0] == n and phases[4] == 7 * n and phases[5] == 0, list(phases)
                                assert phases[6] >= phases[1] + phases[2] + phases[3] > 0
                            if ok:
                                accepted += 1
                                break
                            shorts += 1
                            counts[key] = max(n + 1, math.ceil(n * .05e9 / max(1, row['elapsed_ns']) * 1.25))
                        else:
                            raise RuntimeError('Duration retries exhausted; preserve all records')
                        sequence += 1
            for key in calls:
                check(key, 'after')
            assert accepted == 126
            s.save(out / 'complete.json', dict(passed=True, accepted_rows=accepted, short_attempts_retained=shorts))
            s.verify(cfg)
    finally:
        assert cl.p5_phase_attach(-1) == 0
        lib.p2_cycles_close(fd)
        calls.clear()
        arrays.clear()
        f = xx = xp = yy = yp = None
        cand.lib.p5_destroy(h)
        frozen.lib.p5_destroy(hf)
        old.lib.p5_destroy(ho)
        ctx.close()
        buffers.close()


if __name__ == '__main__':
    work(Path(sys.argv[1]), Path(sys.argv[2]))
