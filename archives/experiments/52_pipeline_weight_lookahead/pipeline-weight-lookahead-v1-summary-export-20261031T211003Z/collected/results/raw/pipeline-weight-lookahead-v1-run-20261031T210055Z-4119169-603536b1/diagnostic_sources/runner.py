#!/usr/bin/env python3
"""Isolated panel5 candidate study; native execution/builds are ECE006-only."""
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
from plan import count_rows
from worker import worker

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]

def protected_files():
    paths = list((ROOT / 'results/processed').rglob('*'))
    paths += [ROOT / name for name in [
        'completion.json', 'results/latest_target.txt', 'results/raw/validation_native.json',
        'configs/alignment_rerun.json', 'configs/unstable_rerun.json']]
    return {str(p.relative_to(ROOT)): s.sha(p) for p in sorted(paths) if p.is_file()}


def parent(config):
    timestamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    out = ROOT / 'results/raw' / f'pipeline-weight-lookahead-v1-run-{timestamp}-{os.getpid()}-{uuid.uuid4().hex[:8]}'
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
        s.save(lock / 'panel5_opt_owner.json', {'pid': os.getpid(), 'attempt': str(out), 'start': s.stamp()})
        before = protected_files()
        s.save(out / 'protected_files_before.json', before)
        s.verify(config)
        s.save(out / 'host.json', {'cpu': config['cpu'], 'siblings': config['siblings'],
            'observer_affinity': sorted(os.sched_getaffinity(0)), 'cpuinfo': Path('/proc/cpuinfo').read_text(),
            'clock_ticks_per_second': os.sysconf('SC_CLK_TCK'), 'page_size': os.sysconf('SC_PAGE_SIZE'),
            'transparent_hugepage': Path('/sys/kernel/mm/transparent_hugepage/enabled').read_text(),
            'physical_page_addresses': 'unobserved and uncontrolled'})
        from build import build_and_validate
        build_and_validate(out, config)
        s.verify(config)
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
                (lock / 'panel5_opt_owner.json').unlink()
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
                  'Use bash diagnostics/pipeline_weight_lookahead_v1/run.sh.')
        parent(s.read(HERE / 'config.json'))


if __name__=='__main__':
    main()
