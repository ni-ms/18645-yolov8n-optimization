"""ECE-only hot coefficient working-set diagnostic with public-call references."""
from pathlib import Path
import ctypes as ct
import json
import math
import os
import sys

R = Path('/scratch/nmsharma/project2_1x1')


def work(out, source):
    assert os.uname().nodename.split('.')[0] == 'ece006'
    os.sched_setaffinity(0, {18})
    sys.path.insert(0, str(R / 'diagnostics/hot_cache_ceiling_v1'))
    import support as s
    from candidate import Candidate
    from worker import Buffers
    sys.path.insert(0, str(R / 'tools'))
    import numpy as np
    from common import Lib, load_case, ptr, errors
    from benchmark import calibrate, sample
    cfg = s.read(source / 'run_config.json')
    s.verify(cfg)
    out.mkdir()
    repeat = int(out.name.split('-')[-1])
    identity = s.read(source / 'build/identity.json')
    cand = Candidate(source / 'build/libpanel5_candidate.so', identity['libpanel5_candidate.so'])
    frozen = Candidate(R / cfg['frozen_tile']['library'], cfg['frozen_tile']['sha256'])
    old = Candidate(R / cfg['frozen_tail']['library'], cfg['frozen_tail']['sha256'])
    spec = next(row for row in s.read(R / 'data/cases/cases.json') if row['case_id'] == 's640-i001-n074')
    x, w, bias, ref = load_case(spec)
    buffers = Buffers(np, x, ref)
    original = Lib(R / 'build/libp2.so')
    ctx = original.context(x, w, bias, direct_only=True)
    h, hf, ho = (c.context(x, w, bias) for c in [cand, frozen, old])
    yy = buffers.output
    yp = ptr(yy)
    lib = original.lib
    lib.p2_cycles_open.restype = ct.c_int
    lib.p2_cycles_begin.argtypes = [ct.c_int]
    lib.p2_cycles_end.argtypes = [ct.c_int, ct.POINTER(ct.c_ulonglong)]
    lib.p2_cycles_close.argtypes = [ct.c_int]
    fd = lib.p2_cycles_open()
    assert fd >= 0
    cl = cand.lib
    cl.p5_hot_prepare.argtypes = [ct.c_void_p, ct.POINTER(ct.c_float)]
    cl.p5_hot_run.argtypes = [ct.c_void_p, ct.POINTER(ct.c_float), ct.c_int]
    cl.p5_hot_one.argtypes = cl.p5_hot_run.argtypes
    api = ct.CDLL(str(source / 'build/counters.so'))
    api.group_open.argtypes = [ct.c_ulonglong]
    api.group_open.restype = ct.c_void_p
    api.group_begin.argtypes = [ct.c_void_p]
    api.group_end.argtypes = [ct.c_void_p, ct.POINTER(ct.c_ulonglong)]
    api.group_close.argtypes = [ct.c_void_p]
    states = [(0, 0), (1, 0), (0, 16)]
    labels = ['hot_one_group', 'hot_42_groups', 'empty_wrapper', 'compact_diagnostic_a',
              'compact_diagnostic_b', 'frozen_working_baseline', 'frozen_90_reference']
    calls, arrays = {}, {}
    try:
        np.copyto(buffers.inputs[0, 0], x)
        assert frozen.lib.p5_run(hf, ptr(buffers.inputs[0, 0]), yp, 1) == 0 and errors(yy, ref)['passed']
        golden = yy.copy()
        for slot, offset in states:
            xx = buffers.inputs[slot, offset]
            xp = ptr(xx)
            for label in labels + ['original_anchor']:
                if label in labels[:3]:
                    mode = labels.index(label)
                    f = lambda mode=mode: cl.p5_hot_run(h, yp, mode)
                elif label in labels[3:5]:
                    variant = labels.index(label) - 3
                    f = lambda xp=xp, variant=variant: cl.p5_run(h, xp, yp, variant)
                elif label == 'frozen_working_baseline':
                    f = lambda xp=xp: frozen.lib.p5_run(hf, xp, yp, 1)
                elif label == 'frozen_90_reference':
                    f = lambda xp=xp: old.lib.p5_run(ho, xp, yp, 1)
                else:
                    f = lambda xp=xp: lib.p2_run(ctx.h, xp, yp, 8)
                calls[label, slot, offset] = f
                arrays[label, slot, offset] = xx
        s.save(out / 'allocations.json', dict(pid=os.getpid(), repeat=repeat, affinity=[18], context=hex(h),
            frozen_context=hex(hf), historical90_context=hex(ho), candidate_sha256=identity['libpanel5_candidate.so'],
            exact_baseline_sha256=cfg['frozen_tile']['sha256'], inputs=[dict(slot=slot, offset=offset,
            **s.address(buffers.inputs[slot, offset])) for slot, offset in states], output=s.address(yy),
            hot_tile_calls_per_entry=1050, hot_input_bytes=16384, one_group_weight_bytes=6144,
            all_group_weight_bytes=258048, one_shared_output_address_pattern=True,
            micro_preparation_outside_timing=True, public_copies_cleanup_and_fence_charged=True))
        with (out / 'samples.jsonl').open('x', buffering=1) as raw, \
             (out / 'output_checks.jsonl').open('x', buffering=1) as checks, \
             (out / 'micro_group_checks.jsonl').open('x', buffering=1) as groupchecks, \
             (out / 'calibration.jsonl').open('x', buffering=1) as cal, \
             (out / 'quiet_windows.jsonl').open('x', buffering=1) as quiet:
            s.quiet([18, 38], cfg, quiet)

            def prepare(key):
                np.copyto(arrays[key], x)
                if key[0] in labels[:3]:
                    assert cl.p5_hot_prepare(h, ptr(arrays[key])) == 0

            def check(key, stage):
                prepare(key)
                yy.fill(-1234.)
                assert calls[key]() == 0
                if key[0] in labels[:3]:
                    expected = np.full_like(golden, -1234.)
                    if key[0] != 'empty_wrapper':
                        group = 0 if key[0] == 'hot_one_group' else 41
                        expected.reshape(256, 400)[:6, :16] = golden.reshape(256, 400)[group * 6:group * 6 + 6, :16]
                    passed = bool(np.array_equal(yy.view(np.uint32), expected.view(np.uint32)))
                else:
                    passed = bool(errors(yy, ref)['passed'])
                s.emit(checks, dict(label=key[0], slot=key[1], offset=key[2], stage=stage, passed=passed))
                assert passed, (key, stage)

            np.copyto(buffers.inputs[0, 0], x)
            assert cl.p5_hot_prepare(h, ptr(buffers.inputs[0, 0])) == 0
            for group in range(42):
                yy.fill(-1234.)
                assert cl.p5_hot_one(h, yp, group) == 0
                expected = np.full_like(golden, -1234.)
                expected.reshape(256, 400)[:6, :16] = golden.reshape(256, 400)[group * 6:group * 6 + 6, :16]
                passed = bool(np.array_equal(yy.view(np.uint32), expected.view(np.uint32)))
                s.emit(groupchecks, dict(group=group, passed=passed))
                assert passed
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
                ss = states[(repeat + rnd) % 3:] + states[:(repeat + rnd) % 3]
                if (repeat + rnd) % 2:
                    ss.reverse()
                for slot, offset in ss:
                    k = (repeat + rnd) % len(labels)
                    order = labels[k:] + labels[:k]
                    if (repeat + rnd) % 2:
                        order.reverse()
                    for position, label in enumerate(['original_anchor', *order, 'original_anchor']):
                        key = label, slot, offset
                        prepare(key)
                        for attempt in range(cfg['protocol']['duration_retries_max']):
                            for _ in range(5):
                                assert calls[key]() == 0
                            group = api.group_open(0x08d1)
                            assert group
                            counter = (ct.c_ulonglong * 5)()
                            try:
                                assert api.group_begin(group) == 0
                                n = counts[key]
                                row = s.measured(calls[key], n, lib, fd, sample, [18, 38])
                                assert api.group_end(group, counter) == 0
                            finally:
                                api.group_close(group)
                            enabled, running, cycles, instructions, misses = map(int, counter)
                            ok = row['elapsed_ns'] >= 50_000_000
                            row.update(label=label, repeat=repeat, round=rnd, slot=slot, offset=offset,
                                position=position, sequence=sequence, duration_attempt=attempt, accepted_duration=ok,
                                iterations=n, cycles_per_call=None if row['core_cycles_user'] is None else row['core_cycles_user'] / n,
                                possible_descheduling=row['thread_cpu_ns'] < .98 * row['elapsed_ns'],
                                group_time_enabled=enabled, group_time_running=running, group_cycles=cycles,
                                group_instructions=instructions, raw_event='0x08d1', group_l1_load_misses=misses,
                                counter_envelope_includes_measurement_bookkeeping=True,
                                diagnostic_tile_calls_per_entry=1050 if label in labels[:3] else None)
                            s.emit(raw, row)
                            assert row['core_cycles_user'] is not None and row['counter_running_ratio'] >= .99
                            assert enabled > 0 and running / enabled >= .99 and cycles > 0 and instructions > 0
                            if ok:
                                accepted += 1
                                break
                            shorts += 1
                            counts[key] = max(n + 1, math.ceil(n * .05e9 / max(1, row['elapsed_ns']) * 1.25))
                        else:
                            raise RuntimeError('Duration retries exhausted; preserve every record')
                        sequence += 1
            for key in calls:
                check(key, 'after')
            assert accepted == 189
            s.save(out / 'complete.json', dict(passed=True, accepted_rows=accepted,
                output_checks=72, captured_micro_group_checks=42, short_attempts_retained=shorts))
            s.verify(cfg)
    finally:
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
