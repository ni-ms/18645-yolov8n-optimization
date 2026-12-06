#!/usr/bin/env python3
"""Resume the third smoke process after a pre-launch quiet-core timeout only."""
import argparse
import datetime
import json
import os
import shutil
import subprocess
import sys
import tarfile
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from rerun_unstable import (target_check, read, save, sha, verify, parse_cpus,
                            quiet_window, cpu_snapshot, fractions)
from rerun_alignment import summarize, Tee


def check_source(source, cpu):
    cfg = read(source / 'run_config.json')
    assert cfg['scope'] == 'smoke' and len(cfg['cases']) == 1
    assert cfg['cases'][0]['case_id'] == 's320-i001-n121'
    assert read(source / 'host.json')['cpu'] == cpu, 'Keep the original CPU; do not pool different cores.'
    fail = read(source / 'failure.json')
    assert 'Selected CPU/SMT sibling stayed busy' in fail['error'], 'Only quiet-core timeout recovery is supported.'
    assert not (source / 'repeat-3').exists(), 'Repeat 3 already has a folder; retain it and review before recovery.'
    assert not (source / 'complete.json').exists()
    stages = read(source / 'stages.json')
    assert [x['name'] for x in stages] == ['guard_pages', 'sanitizers', 'numerical', 'zero_packing']
    assert all(x['exit_code'] == 0 for x in stages)
    validation = read(source / 'validation.json')['summary']
    assert validation['passed'] and validation['real_cases'] == 500 and validation['checks'] == 90544
    assert validation['lib_sha256'] == cfg['binary_sha256']
    proof = read(source / 'layout_proof.json')['summary']
    assert proof['passed'] and proof['cases'] == 500 and proof['checks'] == 17000
    assert proof['lib_sha256'] == cfg['binary_sha256']
    assert proof['packed_tensor_bytes_per_direct_context'] == proof['direct_conversion_invocations'] == 0
    verify(cfg, inputs=True)
    expected = {(c['case_id'], off, name, batch) for c in cfg['cases'] for off in [0, 16]
                for name in cfg['operation_names'] for batch in range(7)}
    current_sources = {str(p.relative_to(ROOT)): sha(p)
                       for pattern in ['src/*', 'include/*', 'tools/*.py', 'tools/*.sh', 'configs/*.json', 'data/cases/cases.json']
                       for p in ROOT.glob(pattern) if p.is_file()}
    fingerprints = []
    for repeat in [1, 2]:
        folder = source / f'repeat-{repeat}'
        done = read(folder / 'complete.json')
        checks = read(folder / 'output_checks.json')
        assert done['passed'] and checks['passed'] and all(x['passed'] for x in checks['records'])
        assert len(checks['records']) == done['output_checks_passed'] == 184
        env = read(folder / 'environment.json')
        assert env['affinity'] == [cpu] and env['lib_sha256'] == cfg['binary_sha256']
        assert env['protocol'] == cfg['protocol']
        assert env['source_hashes'] == current_sources, 'Original timing source inventory or file bytes changed.'
        fingerprints.append(json.dumps({k: env[k] for k in ['lib_sha256', 'source_hashes', 'baseline_loaded_libraries', 'affinity', 'protocol']}, sort_keys=True))
        rows = [json.loads(s) for s in (folder / 'samples.jsonl').read_text().splitlines()]
        accepted = [x for x in rows if x['accepted_duration']]
        assert len(accepted) == len(expected) == done['accepted_rows']
        assert {(x['case_id'], x['input_offset'], x['variant'], x['batch']) for x in accepted} == expected
        assert all(x['repeat'] == repeat and x['output_offset'] == 0 and x['elapsed_ns'] >= 50e6 for x in accepted)
    assert len(set(fingerprints)) == 1
    return cfg


def main():
    target_check()  # No NumPy, OpenCV or native library is imported here.
    parser = argparse.ArgumentParser()
    parser.add_argument('--from', dest='source', required=True, type=Path)
    parser.add_argument('--wait-minutes', type=int, default=30)
    args = parser.parse_args()
    assert 1 <= args.wait_minutes <= 120
    source = args.source.resolve()
    assert source.is_relative_to(ROOT / 'results/raw') and source.is_dir()
    cpu = int(os.environ.get('P2_CPU', str(read(source / 'host.json')['cpu'])))
    allowed = set(os.sched_getaffinity(0))
    assert cpu in allowed
    siblings = parse_cpus(Path(f'/sys/devices/system/cpu/cpu{cpu}/topology/thread_siblings_list').read_text())
    assert siblings == set(read(source / 'host.json')['siblings'])
    observers = allowed - siblings
    assert observers
    for name in ['OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS']:
        os.environ[name] = '1'
    os.environ.update(P2_CPU=str(cpu), P2_BASELINE_CONFIGURATION='verified-source-matched-compiler', PYTHONDONTWRITEBYTECODE='1')
    assert os.environ.get('P2_USE_WHEEL', '0') == '0'
    lock = ROOT / 'build/suite.lock'
    lock.mkdir()  # Never remove a lock belonging to another run.
    out = None
    terminal, error_terminal, console = sys.stdout, sys.stderr, None
    try:
        cfg = check_source(source, cpu)
        stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        out = ROOT / 'results/raw' / f'alignment-resume-smoke-{stamp}-{os.getpid()}'
        before = {str(p.relative_to(source)): sha(p) for p in source.rglob('*') if p.is_file()}
        shutil.copytree(source, out)
        for name in ['failure.json', 'console.log', 'quiet_windows.jsonl', 'core_activity.jsonl']:
            if (out / name).exists():
                (out / name).rename(out / ('prior-'+name))
        save(out / 'source_attempt_hashes.json', before)
        shutil.copy2(__file__, out / 'recovery_driver.py')
        save(out / 'recovery.json', {'source_attempt': str(source), 'completed_repeats_reused': [1, 2], 'new_repeat': 3,
                                    'cpu': cpu, 'siblings': sorted(siblings), 'maximum_controller_wait_minutes': args.wait_minutes,
                                    'change': 'Controller may retry the original quiet gate while waiting. Threshold, window, worker timeout, timings, baseline, native binary and worker source are unchanged.',
                                    'old_attempt_modified': False, 'old_regression_checks_reused': True})
        console = (out / 'console.log').open('x', buffering=1)
        sys.stdout, sys.stderr = Tee(terminal, console), Tee(error_terminal, console)
        print('Recovery folder:', out, flush=True)
        print('Verified regression checks and repeats 1/2. Only repeat 3 will run; CPU:', cpu, flush=True)
        os.sched_setaffinity(0, observers)
        deadline = time.monotonic() + args.wait_minutes*60
        with (out / 'quiet_windows.jsonl').open('x', buffering=1) as quiet:
            while True:
                try:
                    quiet_window(siblings, cfg, quiet)
                    break
                except RuntimeError as exc:
                    if 'Selected CPU/SMT sibling stayed busy' not in str(exc) or time.monotonic() >= deadline:
                        raise
                    print('Same core still busy; continuing to wait. Quiet threshold is unchanged.', flush=True)
        verify(cfg, inputs=True)
        env = os.environ.copy()
        env['P2_WORKER_ALLOWED_CPUS'] = ','.join(map(str, sorted(allowed)))
        argv = [sys.executable, '-u', str(ROOT / 'tools/rerun_alignment.py'), '--worker', '--out', str(out / 'repeat-3'), '--repeat', '3']
        print('START repeat 3', flush=True)
        with (out / 'repeat-3.log').open('x', buffering=1) as log, (out / 'core_activity.jsonl').open('x', buffering=1) as activity:
            p = subprocess.Popen(argv, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
            try:
                before_cpu = cpu_snapshot(siblings)
                while p.poll() is None:
                    time.sleep(1)
                    after_cpu = cpu_snapshot(siblings)
                    activity.write(json.dumps({'utc': datetime.datetime.now(datetime.timezone.utc).isoformat(), 'repeat': 3,
                                               'worker_pid': p.pid, 'cpu_busy_fraction': fractions(before_cpu, after_cpu), 'loadavg': os.getloadavg()})+'\n')
                    before_cpu = after_cpu
                assert p.returncode == 0, 'Repeat 3 failed; keep the recovery folder and inspect repeat-3.log.'
            except BaseException:
                if p.poll() is None:
                    p.terminate()
                    try:
                        p.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        p.kill(); p.wait()
                raise
        print('PASS repeat 3', flush=True)
        verify(cfg, inputs=True)
        summarize(out, cfg)  # Existing strict build/source/baseline/affinity/protocol equality check.
        for path, digest in before.items():
            assert sha(source / path) == digest, 'Source attempt changed during recovery.'
        save(out / 'complete.json', {'passed': True, 'scope': 'smoke', 'stages': read(out / 'stages.json'),
                                    'recovery': True, 'source_attempt': str(source), 'original_results_replaced': False})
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
        if out is not None and out.is_dir():
            save(out / 'failure.json', {'passed': False, 'error': str(exc), 'traceback': traceback.format_exc()})
            if (out / 'complete.json').exists():
                state = read(out / 'complete.json'); state.update(passed=False, error=str(exc)); save(out / 'complete.json', state)
            print('FAILED. Keep:', out, file=sys.stderr, flush=True)
        raise
    finally:
        sys.stdout, sys.stderr = terminal, error_terminal
        if console is not None:
            console.close()
        lock.rmdir()


if __name__ == '__main__':
    main()
