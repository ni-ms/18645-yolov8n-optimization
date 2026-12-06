#!/usr/bin/env python3
"""Observe ECE core pairs; optionally start the unchanged full-study launcher."""
import argparse
import datetime
import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from rerun_unstable import target_check, parse_cpus, cpu_snapshot, fractions


def main():
    target_check()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', action='store_true', help='Automatically start the full study on a passing pair.')
    parser.add_argument('--wait-minutes', type=int, default=30, help='Maximum selection wait with --run (default: 30).')
    args = parser.parse_args()
    if not 1 <= args.wait_minutes <= 120:
        parser.error('--wait-minutes must be between 1 and 120.')
    if (ROOT / 'build/suite.lock').exists():
        raise RuntimeError('Existing build/suite.lock; inspect the owning study. No lock removed.')
    allowed = set(os.sched_getaffinity(0))
    topology = Path('/sys/devices/system/cpu')
    ref = 4
    package = (topology / f'cpu{ref}/topology/physical_package_id').read_text().strip()
    observer = ref if ref in allowed else min(allowed)
    observer_siblings = parse_cpus((topology / f'cpu{observer}/topology/thread_siblings_list').read_text())
    candidates = {}
    for cpu in sorted(allowed):
        folder = topology / f'cpu{cpu}/topology'
        siblings = frozenset(parse_cpus((folder / 'thread_siblings_list').read_text()))
        if (folder / 'physical_package_id').read_text().strip() == package and not (siblings & observer_siblings):
            candidates.setdefault(siblings, cpu)
    if not candidates:
        raise RuntimeError('No other permitted physical core on the original CPU socket.')
    os.sched_setaffinity(0, {observer})
    monitored = set().union(*candidates)
    deadline = time.monotonic() + args.wait_minutes*60
    while True:
        if (ROOT / 'build/suite.lock').exists():
            raise RuntimeError('Another study acquired build/suite.lock while waiting. No study started.')
        windows = []
        print(f'Checking permitted core pairs on socket {package} for 30 seconds; observer CPU {observer}.', flush=True)
        for _ in range(10):
            before = cpu_snapshot(monitored)
            time.sleep(3)
            windows.append(fractions(before, cpu_snapshot(monitored)))
        scores = []
        for siblings, cpu in candidates.items():
            worst = [max(w[str(n)] for n in siblings) for w in windows]
            scores.append({'cpu': cpu, 'siblings': sorted(siblings), 'socket': int(package),
                           'windows_over_10pct': sum(v > .10 for v in worst),
                           'maximum_busy_fraction': max(worst), 'mean_worst_sibling_busy_fraction': sum(worst)/10})
        scores.sort(key=lambda x: (x['windows_over_10pct'], x['maximum_busy_fraction'], x['mean_worst_sibling_busy_fraction'], x['cpu']))
        stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        record = ROOT / 'results/raw' / f'quiet-core-scan-{stamp}-{os.getpid()}.json'
        record.parent.mkdir(parents=True, exist_ok=True)
        record.write_text(json.dumps({'allowed_cpus': sorted(allowed), 'observer_cpu': observer, 'reference_cpu': ref,
                                      'windows_seconds': 3, 'window_count': 10, 'threshold': .10,
                                      'scores': scores, 'raw_windows': windows, 'automatic_full_start_requested': args.run,
                                      'scope': 'Preflight activity observation, not a reservation or kernel benchmark.'}, indent=2)+'\n')
        print('CPU  siblings       worst busy   windows >10%')
        for s in scores:
            print(f"{s['cpu']:3}  {str(s['siblings']):14} {100*s['maximum_busy_fraction']:8.1f}%   {s['windows_over_10pct']}/10")
        print('Saved:', record, flush=True)
        if not scores[0]['windows_over_10pct']:
            break
        if not args.run or time.monotonic() >= deadline:
            print('No pair passed all ten windows. No full study started.', flush=True)
            return 2
        print('No pair passed; continuing to wait with the same threshold.', flush=True)
    cpu = scores[0]['cpu']
    print('This does not reserve the core. The study retains its quiet gates and activity logs.')
    if args.run:
        if (ROOT / 'build/suite.lock').exists():
            raise RuntimeError('Another study acquired build/suite.lock. No study started.')
        print(f'START full study: fixed CPU {cpu}, siblings {scores[0]["siblings"]}.', flush=True)
        env = os.environ.copy()
        env['P2_CPU'] = str(cpu)
        env['TMPDIR'] = env.get('TMPDIR') or '/scratch/nmsharma/tmp'
        # The scanner was pinned to its observer. Restore the ORIGINAL permitted
        # set before exec so the study can pin its worker and off-core observer.
        os.sched_setaffinity(0, allowed)
        os.chdir(ROOT)
        os.execve('/bin/bash', ['bash', str(ROOT / 'tools/rerun_alignment.sh'), '--scope', 'full'], env)
    else:
        print('Run the full study with this fixed CPU:')
        print(f'TMPDIR=/scratch/nmsharma/tmp P2_CPU={cpu} bash tools/rerun_alignment.sh --scope full')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
