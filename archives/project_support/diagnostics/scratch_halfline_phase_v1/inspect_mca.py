"""ECE-only instruction-loop extraction and MCA; return aggregate metadata only."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import subprocess


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def loops(path, function_filter):
    functions = {}
    name = None
    for line in path.read_text().splitlines():
        m = re.match(r'^([0-9a-f]+) <(.*)>:$', line)
        if m:
            name = m[2]
            functions[name] = []
        m = re.match(r'^\s*([0-9a-f]+):\s+([a-z][a-z0-9]*)\s*(.*)', line)
        if m and name:
            functions[name].append((int(m[1], 16), m[2], m[3]))
    result = []
    for name, instructions in functions.items():
        if not function_filter(name):
            continue
        pcs = {p for p, op, args in instructions}
        for pc, op, args in instructions:
            target = re.match(r'^([0-9a-f]+)\s+<', args)
            if not op.startswith('j') or not target:
                continue
            start = int(target[1], 16)
            if start >= pc or start not in pcs:
                continue
            body = [row for row in instructions if start <= row[0] <= pc]
            if sum(row[1].startswith('vfmadd') for row in body) == 48:
                result.append((name, body))
    assert result, ('No48FMA loop', str(path))
    return min(result, key=lambda row: len(row[1]))


def analyze_loop(path, function_filter, destination, label):
    name, body = loops(path, function_filter)
    text = ['.intel_syntax noprefix', '.Lbegin:']
    for pc, op, args in body:
        if op.startswith('j'):
            assert pc == body[-1][0] and op in ['jne', 'jnz']
            args = '.Lbegin'
        text.append(op + (' ' + args if args else ''))
    assembly = destination / (label + '.s')
    assembly.write_text('\n'.join(text) + '\n')
    command = ['/usr/bin/llvm-mca-20', '-mcpu=broadwell', '-iterations=10000', '-bottleneck-analysis', str(assembly)]
    result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    (destination / (label + '.mca.raw.txt')).write_text(result.stdout)
    (destination / (label + '.mca.raw.err')).write_text(result.stderr)
    assert result.returncode == 0, ('MCAfailed', result.returncode, str(destination))
    fields = {}
    for key in ['Iterations', 'Instructions', 'Total Cycles', 'Total uOps', 'Dispatch Width', 'uOps Per Cycle', 'IPC', 'Block RThroughput']:
        m = re.search(r'^' + re.escape(key) + r':\s*([0-9.]+)', result.stdout, re.M)
        if m:
            fields[key] = float(m[1])
    assert fields['Iterations'] == 10000 and fields['Instructions'] == len(body) * 10000
    regs = {r for pc, op, args in body for r in re.findall(r'\bymm\d+\b', args)}
    return dict(function=name, source_disassembly_sha256=sha(path), extracted_loop_sha256=sha(assembly),
                loop_instructions=len(body), vector_FMAs=48, YMM_registers=len(regs),
                vector_stack_references=sum('ymm' in args and bool(re.search(r'\[(rsp|rbp)', args)) for pc, op, args in body),
                memory_operand_FMAs=sum(op.startswith('vfmadd') and '[' in args for pc, op, args in body),
                vector_loads=sum(op.startswith('vmov') and ',' in args and '[' in args.split(',', 1)[1] for pc, op, args in body),
                coefficient_broadcasts=sum(op.startswith('vbroadcast') for pc, op, args in body),
                model=fields, model_cycles_per_U4_iteration=fields['Total Cycles'] / fields['Iterations'],
                arithmetic_floor_cycles_per_U4=24, command=command, raw_report_sha256=sha(destination / (label + '.mca.raw.txt')))


def main(out, preflight=False):
    assert os.uname().nodename.split('.')[0] == 'ece006'
    os.sched_setaffinity(0, {0})
    root = Path('/scratch/nmsharma/project2_1x1')
    destination = out / 'native_mca'
    destination.mkdir()
    frozen = root / 'results/raw/block-major-input-v1-run-20261031T071830Z-3842696-c58af10f/build/candidate.disassembly.txt'
    records = {'exact_frozen_baseline': analyze_loop(frozen, lambda name: name == 'p5_unroll_1', destination, 'frozen')}
    if not preflight:
        records['diagnostic_microkernel'] = analyze_loop(out / 'build/candidate.disassembly.txt', lambda name: 'ceiling_tile' in name, destination, 'microkernel')
    data = dict(passed=True, ECE_only_inspection=True, raw_assembly_or_instruction_reports_exported=False,
                llvm_version=subprocess.check_output(['/usr/bin/llvm-mca-20', '--version'], text=True).splitlines()[0],
                records=records, limits='MCA is a scheduling model, not measured CPU time; optimistic load latency, no cache-hit prediction. Microkernel compiled from same C++template but body/context may differ from exact frozen public loop; each is modeled separately. No operator95%claim.')
    with (out / 'hot_ceiling_inspection.json').open('x') as f:
        json.dump(data, f, indent=2)
        f.write('\n')
    print('MCA_INSPECTION_PASS', {k: (v['loop_instructions'], v['model_cycles_per_U4_iteration']) for k, v in records.items()}, flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('out', type=Path)
    p.add_argument('--preflight', action='store_true')
    args = p.parse_args()
    main(args.out, args.preflight)
