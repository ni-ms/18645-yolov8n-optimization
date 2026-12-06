"""ECE only: identical-call A/A timing followed by unmodified-binary cycle sampling."""
from pathlib import Path
import ctypes as ct
import json
import math
import os
import re
import select
import signal
import subprocess
import struct
import sys
import time

H = Path(__file__).resolve().parent
R = H.parents[1]


def work(out, source, c):
    assert os.uname().nodename.split('.')[0] == 'ece006'
    os.sched_setaffinity(0, {c['cpu']})
    sys.path.insert(0, str(R / 'diagnostics' / c['source_diagnostic']))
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
    cand = Candidate(source / 'build/libpanel5_candidate.so', c['candidate_sha256'])
    spec = next(x for x in s.read(R / 'data/cases/cases.json') if x['case_id'] == c['case_id'])
    x, w, bias, ref = load_case(spec)
    buffers = Buffers(np, x, ref)
    h = cand.context(x, w, bias)
    original = Lib(R / 'build/libp2.so')
    ctx = original.context(x, w, bias, direct_only=True)
    lib = original.lib
    lib.p2_cycles_open.restype = ct.c_int
    lib.p2_cycles_begin.argtypes = [ct.c_int]
    lib.p2_cycles_end.argtypes = [ct.c_int, ct.POINTER(ct.c_ulonglong)]
    lib.p2_cycles_close.argtypes = [ct.c_int]
    fd = lib.p2_cycles_open()
    assert fd >= 0
    yy = buffers.output
    yp = ptr(yy)
    states = [(0, 0), (1, 0), (0, 16)]
    p = cfg['protocol']
    perf = None
    calls = {}
    arrays = {}
    try:
        for slot, offset in states:
            xx = buffers.inputs[slot, offset]
            xp = ptr(xx)
            # Both labels reference the SAME Python callable, binary, variant and context.
            f = lambda xp=xp: cand.lib.p5_run(h, xp, yp, c['variant'])
            anchor = lambda xp=xp: lib.p2_run(ctx.h, xp, yp, 8)
            for label, call in [('A', f), ('B', f), ('original_anchor', anchor)]:
                calls[label, slot, offset] = call
                arrays[label, slot, offset] = xx
        (out / 'process_maps.txt').write_text(Path('/proc/self/maps').read_text())
        s.save(out / 'allocations.json', {
            'pid': os.getpid(), 'repeat': repeat, 'affinity': sorted(os.sched_getaffinity(0)),
            'candidate_sha256': c['candidate_sha256'], 'context': hex(h),
            'original_context': hex(ctx.h), 'output': s.address(yy),
            'inputs': [{'slot': slot, 'offset': off, **s.address(buffers.inputs[slot, off])}
                       for slot, off in states],
            'p5_run_address': int(ct.cast(cand.lib.p5_run, ct.c_void_p).value),
            'same_context_output_and_callable_both_labels': all(
                calls['A', *state] is calls['B', *state] for state in states)})
        accepted = shorts = 0
        with (out / 'quiet_windows.jsonl').open('x', buffering=1) as quiet, \
             (out / 'aa_samples.jsonl').open('x', buffering=1) as raw, \
             (out / 'aa_calibration.jsonl').open('x', buffering=1) as cal, \
             (out / 'output_checks.jsonl').open('x', buffering=1) as checks:
            s.quiet([c['cpu'], c['sibling']], cfg, quiet)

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
                for _ in range(p['warmup_calls']):
                    assert calls[key]() == 0
                counts[key] = calibrate(calls[key], p['calibration_target_seconds'])
                s.emit(cal, dict(label=key[0], slot=key[1], offset=key[2], iterations=counts[key]))
            sequence = 0
            for rnd in range(c['aa_rounds']):
                order = states[(rnd + repeat) % 3:] + states[:(rnd + repeat) % 3]
                if (rnd + repeat) % 2:
                    order = order[::-1]
                for slot, offset in order:
                    labels = ['A', 'B'] if (rnd + repeat) % 2 == 0 else ['B', 'A']
                    for position, label in enumerate(['original_anchor', *labels, 'original_anchor']):
                        key = label, slot, offset
                        np.copyto(arrays[key], x)  # overlapping +16 view restored outside timing
                        for attempt in range(p['duration_retries_max']):
                            for _ in range(p['warmup_calls']):
                                assert calls[key]() == 0
                            n = counts[key]
                            row = s.measured(calls[key], n, lib, fd, sample, [c['cpu'], c['sibling']])
                            ok = row['elapsed_ns'] >= p['minimum_measured_batch_seconds'] * 1e9
                            row.update(repeat=repeat, round=rnd, sequence=sequence, position=position,
                                       label=label, slot=slot, offset=offset, iterations=n,
                                       accepted_duration=ok, duration_attempt=attempt,
                                       cycles_per_call=None if row['core_cycles_user'] is None else row['core_cycles_user'] / n,
                                       possible_descheduling=row['thread_cpu_ns'] < .98 * row['elapsed_ns'])
                            s.emit(raw, row)
                            assert row['core_cycles_user'] is not None and row['counter_running_ratio'] >= .99
                            if ok:
                                accepted += 1
                                break
                            shorts += 1
                            counts[key] = max(n + 1, math.ceil(n * .05e9 / max(1, row['elapsed_ns']) * 1.25))
                        else:
                            raise RuntimeError('A/A duration retries exhausted; all attempts retained')
                        sequence += 1
            for key in calls:
                check(key, 'after')
            assert accepted == 84
            print('AA_PASS', repeat, accepted, flush=True)

            # The cycle counter used above is disabled; only the following sampling event runs.
            iterations = {}
            for slot in range(2):
                key = 'A', slot, 0
                np.copyto(arrays[key], x)
                n = calibrate(calls[key], .3)
                begin = time.perf_counter_ns()
                for _ in range(n):
                    assert calls[key]() == 0
                elapsed = time.perf_counter_ns() - begin
                iterations[slot] = max(n, math.ceil(n * c['target_record_ns'] / elapsed))
            order = [(period, slot) for period in c['periods'] for slot in range(2)]
            order = order[repeat % len(order):] + order[:repeat % len(order)]
            if repeat % 2:
                order.reverse()
            for period, slot in order:
                s.quiet([c['cpu'], c['sibling']], cfg, quiet)
                key = 'A', slot, 0
                call = calls[key]
                np.copyto(arrays[key], x)
                for _ in range(20):
                    assert call() == 0
                assert errors(yy, ref)['passed']
                stem = f'cycles-p{period}-slot{slot}'
                native = out / (stem + '.perf.data')
                ctlr, ctlw = os.pipe()
                ackr, ackw = os.pipe()
                args = ['taskset', '-c', '0', 'perf', 'record', '--no-inherit', '-t', str(os.getpid()),
                        '-D', '-1', '--control', f'fd:{ctlr},{ackw}', '-e', 'cycles:uD', '-c', str(period),
                        '--sample-cpu', '-m', '64', '-o', str(native)]
                s.save(out / (stem + '.command.json'), args)
                with (out / (stem + '.record.log')).open('x') as log:
                    perf = subprocess.Popen(args, stdout=log, stderr=subprocess.STDOUT, pass_fds=(ctlr, ackw))
                    os.close(ctlr)
                    os.close(ackw)
                    acks = []

                    def control(command):
                        os.write(ctlw, (command + '\n').encode())
                        assert select.select([ackr], [], [], 20)[0], ('Missing perf ack', command, perf.poll())
                        answer = os.read(ackr, 4096).decode()
                        assert 'ack' in answer, (command, answer, perf.poll())
                        acks.append(dict(command=command, reply=answer))

                    try:
                        control('enable')
                        cpu = time.thread_time_ns()
                        begin = time.perf_counter_ns()
                        n = iterations[slot]
                        for _ in range(n):
                            assert call() == 0
                        elapsed = time.perf_counter_ns() - begin
                        cpu = time.thread_time_ns() - cpu
                        control('disable')
                    finally:
                        stop_sent = perf.poll() is None
                        if stop_sent:
                            perf.send_signal(signal.SIGINT)
                        rc = perf.wait(timeout=30)
                        os.close(ctlw)
                        os.close(ackr)
                passed = errors(yy, ref)['passed']
                row = dict(period=period, slot=slot, calls=n, elapsed_ns=elapsed, thread_cpu_ns=cpu,
                           possible_descheduling=cpu / elapsed < .98, passed=bool(passed),
                           perf_returncode=rc, intentional_sigint_sent=stop_sent, control_acks=acks)
                s.save(out / (stem + '.json'), row)
                assert (rc == 0 or rc == -signal.SIGINT and stop_sent) and passed and elapsed >= c['minimum_record_ns']
                for suffix, command in [('.events.txt', ['perf', 'evlist', '-v', '-i', str(native)]),
                                        ('.perf.script.ip.txt', ['perf', 'script', '-i', str(native), '-F', 'ip']),
                                        ('.perf.script.raw.txt', ['perf', 'script', '-D', '-i', str(native)])]:
                    with (out / (stem + suffix)).open('x') as f, (out / (stem + suffix + '.log')).open('x') as err:
                        subprocess.run(command, stdout=f, stderr=err, check=True)
                attrs = (out / (stem + '.events.txt')).read_text()
                # perf's human-readable evlist suppresses zero fields. Decode the
                # actual file attributes, retaining evidence of type/config/mode.
                data = native.read_bytes()
                assert data[:8] == b'PERFILE2'
                header_size, attr_size, attr_offset, attr_bytes = struct.unpack_from('<QQQQ', data, 8)
                assert header_size >= 72 and attr_size >= 64 and attr_bytes % attr_size == 0
                attributes = []
                for pos in range(attr_offset, attr_offset + attr_bytes, attr_size):
                    typ, size, config, actual_period, sample_type, read_format, flags = struct.unpack_from('<IIQQQQQ', data, pos)
                    attributes.append(dict(type=typ, size=size, config=config, sample_period=actual_period,
                                           sample_type=sample_type, read_format=read_format, flags=flags,
                                           disabled=bool(flags & 1), pinned=bool(flags & 4),
                                           exclude_user=bool(flags & 16), exclude_kernel=bool(flags & 32),
                                           freq=bool(flags & 1024), precise_ip=(flags >> 15) & 3))
                selected = [a for a in attributes if a['type'] == 0 and a['config'] == 0]
                assert len(selected) == 1
                actual = selected[0]
                assert actual['sample_period'] == period and actual['disabled'] and actual['pinned']
                assert actual['exclude_kernel'] and not actual['exclude_user'] and not actual['freq'] and actual['precise_ip'] == 0
                assert actual['sample_type'] & 1 and actual['sample_type'] & 128
                s.save(out / (stem + '.effective_attributes.json'), dict(attributes=attributes, selected=actual,
                    source='Actual little-endian perf.data header attributes decoded on ECE',
                    scheduling='Pinned thread cycle event: no multiplexing; successful nonzero samples required. A/A has separate enabled/running ratio.'))
                # Parse native record headers; perf's raw dump can include
                # non-UTF8 bytes and is not an authoritative text format.
                record_offset, record_bytes = struct.unpack_from('<QQ', data, 40)
                record_end = record_offset + record_bytes
                record_counts = {}
                while record_offset < record_end:
                    typ, misc, size = struct.unpack_from('<IHH', data, record_offset)
                    assert size >= 8 and record_offset + size <= record_end
                    record_counts[typ] = record_counts.get(typ, 0) + 1
                    record_offset += size
                assert record_offset == record_end
                ip_lines = [line for line in (out / (stem + '.perf.script.ip.txt')).read_text().splitlines() if line.strip() and not line.lstrip().startswith('#')]
                audit = {name: record_counts.get(typ, 0) for name, typ in
                         [('SAMPLE', 9), ('LOST', 2), ('LOST_SAMPLES', 13), ('THROTTLE', 5), ('UNTHROTTLE', 6)]}
                audit['native_record_counts'] = record_counts
                audit['audit_source'] = 'Binary perf.data record headers on ECE, not lossy text decoding'
                audit.update(decoded_ip_samples=len(ip_lines), effective_event_verified=True,
                             loss_free=not any(audit[k] for k in ['LOST', 'LOST_SAMPLES', 'THROTTLE', 'UNTHROTTLE']))
                s.save(out / (stem + '.audit.json'), audit)
                assert audit['SAMPLE'] == len(ip_lines) > 0
                print('CYCLE_PASS', repeat, stem, len(ip_lines), flush=True)
        s.verify(cfg)
        s.save(out / 'complete.json', dict(passed=True, aa_batches=accepted, aa_short_attempts=shorts,
                                         profile_passes=4, candidate_unchanged=True))
    finally:
        if perf is not None and perf.poll() is None:
            perf.send_signal(signal.SIGINT)
            perf.wait(timeout=30)
        lib.p2_cycles_close(fd)
        calls.clear()
        arrays.clear()
        call = f = anchor = xx = xp = yy = yp = None
        cand.lib.p5_destroy(h)
        ctx.close()
        buffers.close()


if __name__ == '__main__':
    work(Path(sys.argv[1]), Path(sys.argv[2]), json.loads((H / 'config.json').read_text()))
