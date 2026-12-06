#!/usr/bin/env python3
"""CPU busy fractions from /proc/stat, for choosing and checking a benchmark core (Linux, ece006).

  cpu_busy.py pick [seconds]          -> prints "<cpu> <sibling list>" for the physical core
                                         (CPU 1..19, not 0) whose busiest hyper-thread was least busy
  cpu_busy.py snap <file>             -> saves counters
  cpu_busy.py since <file> <cpu,...>  -> busy % of those CPUs since the snapshot
"""
import json
import sys
import time


def snap():
    d = {}
    for line in open('/proc/stat'):
        f = line.split()
        if f[0].startswith('cpu') and f[0][3:].isdigit():
            v = list(map(int, f[1:]))
            d[int(f[0][3:])] = (sum(v), v[3] + v[4])  # total, idle + iowait
    return d


def busy(a, b, c):
    dt = b[c][0] - a[c][0]
    return 100.0 * (1 - (b[c][1] - a[c][1]) / dt) if dt > 0 else 0.0


def siblings(c):
    s = open(f'/sys/devices/system/cpu/cpu{c}/topology/thread_siblings_list').read().strip()
    out = []
    for part in s.split(','):
        lo, _, hi = part.partition('-')
        out += list(range(int(lo), int(hi or lo) + 1))
    return out


def main():
    mode = sys.argv[1]
    if mode == 'pick':
        a = snap(); time.sleep(float(sys.argv[2]) if len(sys.argv) > 2 else 2.0); b = snap()
        best = None
        for c in sorted(a):
            sib = siblings(c)
            if c == 0 or c > 19 or min(sib) != c:
                continue
            score = max(busy(a, b, x) for x in sib)
            if best is None or score < best[0]:
                best = (score, c, sib)
        _, c, sib = best
        print(c, ','.join(map(str, sib)), ' '.join(f'cpu{x}={busy(a, b, x):.1f}%' for x in sib))
    elif mode == 'snap':
        json.dump(snap(), open(sys.argv[2], 'w'))
    elif mode == 'since':
        a = {int(k): v for k, v in json.load(open(sys.argv[2])).items()}
        b = snap()
        print(' '.join(f'cpu{c}={busy(a, b, c):.1f}%' for c in map(int, sys.argv[3].split(','))))


if __name__ == '__main__':
    main()
