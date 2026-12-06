#!/usr/bin/env python3
"""Diagnostic utilities copied into this separate bundle; never imports native code."""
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
    require(all(sha(ROOT / n) == h for n,h in config.get('external_dependencies', {}).items()), 'External dependency changed.')
    for field in ['build_identities', 'compiled_source_hashes', 'baseline_library_hashes', 'timing_helper_hashes', 'input_hashes']:
        for name, digest in config[field].items():
            require(sha(ROOT / name) == digest, field + ' mismatch: ' + name)
    if 'frozen_unroll' in config:
        require(sha(ROOT / config['frozen_unroll']['library']) == config['frozen_unroll']['sha256'],'Frozen specialization library mismatch.')
    if 'frozen_layout' in config:
        require(sha(ROOT/config['frozen_layout']['library'])==config['frozen_layout']['sha256'],'Frozen order library mismatch.')
    if 'frozen_tile' in config:
        require(sha(ROOT/config['frozen_tile']['library'])==config['frozen_tile']['sha256'],'Frozen order library mismatch.')
    if 'frozen_legacy_order' in config:
        require(sha(ROOT/config['frozen_legacy_order']['library'])==config['frozen_legacy_order']['sha256'],'Legacy order library mismatch.')
    if 'frozen_compact' in config:
        require(sha(ROOT/config['frozen_compact']['library'])==config['frozen_compact']['sha256'],'Frozen chunk library mismatch.')
    if 'frozen_tail' in config:
        require(sha(ROOT/config['frozen_tail']['library'])==config['frozen_tail']['sha256'],'Frozen weight-held library mismatch.')
    manifest = read(HERE / 'manifest.json')
    for name, digest in manifest['files'].items():
        require(sha(HERE / name) == digest, 'Diagnostic bundle mismatch: ' + name)
    require(sha(HERE / 'config.json') == config['config_sha256'], 'Attempt config does not match installed protocol.')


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


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
