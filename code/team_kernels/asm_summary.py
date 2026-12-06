#!/usr/bin/env python3
"""Instruction inventory per function and per loop from an objdump listing.

Run on ece006 only (AGENTS.md rule 10), on the output of
    objdump -d -C -M intel --no-show-raw-insn <object>
Usage:
    python3 asm_summary.py [--json out.json] listing.dis [function-substring ...]

The output holds counts only, no instruction text, so it can be copied off
ECE as an "ECE-produced inspection summary". Counts are an inventory for
review, not a performance measurement; nested loops overlap.
"""
import json
import re
import sys
from collections import Counter

LABEL = re.compile(r'^([0-9a-f]+) <(.+)>:\s*$')
INSN = re.compile(r'^\s*([0-9a-f]+):\s+([a-z][a-z0-9.]*)\s*(.*)$')
FMA = ('vfmadd', 'vfmsub', 'vfnmadd', 'vfnmsub')


def parse(text):
    funcs, cur = {}, None
    for line in text.splitlines():
        m = LABEL.match(line)
        if m:
            cur = m[2]
            funcs[cur] = []
            continue
        m = INSN.match(line)
        if m and cur is not None:
            args = m[3].split('#')[0].split('<')[0].strip()
            funcs[cur].append((int(m[1], 16), m[2], args, m[3]))
    return funcs


def operands(args):
    out, depth, cur = [], 0, ''
    for ch in args:
        if ch == '[':
            depth += 1
        elif ch == ']':
            depth -= 1
        if ch == ',' and depth == 0:
            out.append(cur.strip())
            cur = ''
        else:
            cur += ch
    if cur.strip():
        out.append(cur.strip())
    return out


def classify(op, args):
    """Return the counters one instruction contributes to."""
    c = Counter()
    ops = operands(args)
    mem = [o for o in ops if '[' in o]
    stack = any(re.search(r'\[(rsp|rbp)', o) for o in mem)
    vec = 'ymm' in args or 'xmm' in args
    if op.startswith(FMA):
        c['fma'] += 1
        if mem:
            c['fma_mem_operand'] += 1
    elif op.startswith('vbroadcastss'):
        c['broadcast'] += 1
        if not mem:
            c['broadcast_from_reg'] += 1
    elif op in ('vmaxps', 'vminps'):
        c['vmaxps'] += 1
        if mem:
            c['vmaxps_mem_operand'] += 1
    elif op in ('vrcpps', 'vmulps', 'vaddps', 'vsubps', 'vpmaxsd', 'vpminsd', 'vpslld', 'vdivps'):
        c[op] += 1
        if mem:
            c['arith_mem_operand'] += 1
    elif op.startswith('prefetch'):
        c[op] += 1
    elif op.startswith('call'):
        c['call'] += 1
    elif op.startswith('j'):
        c['branch'] += 1
    if vec and op.startswith(('vmov', 'vbroadcast')) and mem:
        if ops and '[' in ops[0]:
            c['vec_store'] += 1
            if stack:
                c['ymm_spill_store'] += 1
        else:
            c['vec_load'] += 1
            if stack:
                c['ymm_reload'] += 1
    elif vec and stack:
        c['ymm_stack_operand'] += 1
    if vec and op.startswith(('vmovaps', 'vmovups')) and len(ops) == 2 and not mem:
        c['vec_reg_move'] += 1
    return c


def summarize(body):
    c = Counter()
    regs = set()
    for _, op, args, _ in body:
        c.update(classify(op, args))
        regs.update(int(r) for r in re.findall(r'ymm(\d+)', args))
    c['instructions'] = len(body)
    c['ymm_registers_used'] = len(regs)
    return dict(sorted(c.items()))


def loops(body):
    """Backward branches whose body has FMA / vmaxps / vrcpps work; innermost first."""
    out = []
    for addr, op, args, _ in body:
        t = re.match(r'([0-9a-f]+)\b', args)
        if not op.startswith('j') or not t or int(t[1], 16) >= addr:
            continue
        lo = int(t[1], 16)
        part = [r for r in body if lo <= r[0] <= addr]
        s = summarize(part)
        if s.get('fma', 0) + s.get('vmaxps', 0) + s.get('vrcpps', 0):
            s['start'], s['end'] = hex(lo), hex(addr)
            out.append(s)
    out.sort(key=lambda s: s['instructions'])
    return out


KEY_ORDER = ['instructions', 'fma', 'fma_mem_operand', 'broadcast', 'broadcast_from_reg', 'vec_load',
             'vec_store', 'vec_reg_move', 'vmaxps', 'vmaxps_mem_operand', 'vrcpps', 'vmulps', 'vsubps',
             'vpmaxsd', 'vpminsd', 'vpslld', 'arith_mem_operand', 'prefetchw', 'prefetcht0', 'ymm_spill_store',
             'ymm_reload', 'ymm_stack_operand', 'call', 'branch', 'ymm_registers_used']


def fmt(s):
    return ', '.join(f'{k} {s[k]}' for k in KEY_ORDER if s.get(k))


def main():
    args = sys.argv[1:]
    jpath = None
    if args[:1] == ['--json']:
        jpath, args = args[1], args[2:]
    if not args:
        sys.exit(__doc__)
    funcs = parse(open(args[0]).read())
    pats = args[1:]
    report = {}
    for name, body in funcs.items():
        if pats and not any(p in name for p in pats):
            continue
        tot = summarize(body)
        if not (tot.get('fma') or tot.get('vmaxps') or tot.get('vrcpps')):
            continue
        lp = loops(body)
        omp = '_omp_fn' in name   # body of an OpenMP parallel region (GCC outlines it)
        report[name] = {'openmp_region_body': omp, 'total': tot, 'loops': lp}
        print(f'== {name}' + ('   [OpenMP region body]' if omp else ''))
        print(f'   total: {fmt(tot)}')
        for s in lp[:8]:
            print(f'   loop {s["start"]}-{s["end"]}: {fmt(s)}')
    print('\nCounts only; manual review required (nested loops overlap; counts are not cycles).')
    if jpath:
        with open(jpath, 'w') as f:
            json.dump({'scope': 'ECE-produced instruction counts; no instruction text', 'functions': report}, f, indent=1)


if __name__ == '__main__':
    main()
