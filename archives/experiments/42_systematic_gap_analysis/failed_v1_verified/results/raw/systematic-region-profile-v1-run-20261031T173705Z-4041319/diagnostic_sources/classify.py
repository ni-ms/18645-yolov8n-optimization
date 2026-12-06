"""ECE-only cycle-IP classification. Export derived categories, never raw assembly."""
from pathlib import Path
import bisect
import collections
import csv
import hashlib
import json
import os
import re


def classify(source, repeat, c):
    assert os.uname().nodename.split('.')[0] == 'ece006'
    dis = source / 'build/candidate.disassembly.txt'
    loops = json.loads((source / 'build/native_loop_summary.json').read_text())
    assert hashlib.sha256(dis.read_bytes()).hexdigest() == loops['source_sha256']
    functions = {}
    name = None
    for line in dis.read_text().splitlines():
        match = re.match(r'^([0-9a-f]+) <([^>]+)>:', line)
        if match:
            name = match[2]
            functions[name] = {'start': int(match[1], 16), 'ins': {}}
        match = re.match(r'^\s*([0-9a-f]+):\s+([a-z][a-z0-9]*)\s*(.*)', line)
        if match and name:
            functions[name]['ins'][int(match[1], 16)] = match[2], match[3]
    starts = sorted((f['start'], name) for name, f in functions.items())
    pcs = [x[0] for x in starts]
    maps = []
    for line in (repeat / 'process_maps.txt').read_text().splitlines():
        cols = line.split(None, 5)
        if len(cols) == 6 and cols[5] == str(source / 'build/libpanel5_candidate.so'):
            begin, end = (int(x, 16) for x in cols[0].split('-'))
            maps.append((begin, end, int(cols[2], 16)))

    def elf_pc(ip):
        return next((ip - a + off for a, b, off in maps if a <= ip < b), None)

    meta = json.loads((repeat / 'allocations.json').read_text())
    assert elf_pc(meta['p5_run_address']) == functions['p5_run']['start']
    results = []
    for period in c['periods']:
        for slot in range(2):
            stem = f'cycles-p{period}-slot{slot}'
            counts = collections.Counter()
            kinds = collections.Counter()
            joints = collections.Counter()
            dst = repeat / (stem + '.derived_samples.csv')
            ips = [line.strip() for line in (repeat / (stem + '.perf.script.ip.txt')).read_text().splitlines()
                   if line.strip() and not line.lstrip().startswith('#')]
            with dst.open('x', newline='') as stream:
                writer = csv.DictWriter(stream, fieldnames=['index', 'phase', 'instruction_class', 'function', 'function_offset'])
                writer.writeheader()
                for i, ip in enumerate(ips):
                    assert re.fullmatch(r'(0x)?[0-9a-fA-F]+', ip)
                    pc = elf_pc(int(ip, 16))
                    phase, kind, symbol, offset = 'outside_baseline_library', 'outside', '', -1
                    if pc is not None:
                        j = bisect.bisect_right(pcs, pc) - 1
                        assert j >= 0
                        symbol = starts[j][1]
                        ff = functions[symbol]
                        offset = pc - ff['start']
                        phase = 'other_library_code'
                        if 'pack_block_major' in symbol or 'pack_four_rows' in symbol:
                            phase = 'input_copy'
                        elif symbol == 'p5_run':
                            phase = 'public_dispatch'
                        elif symbol == 'p5_unroll_1':
                            inner = [loop for loop in loops['loops'] if loop['function'] == symbol
                                     and int(loop['start'], 16) <= pc <= int(loop['end'], 16)]
                            if inner:
                                fma = min(inner, key=lambda loop: int(loop['end'], 16) - int(loop['start'], 16))['vector_FMA']
                                phase = ('main_reduction_body' if fma == 48 else
                                         'four_channel_cleanup_body' if fma == 8 else 'other_reduction_body')
                            else:
                                phase = 'tile_setup_output_or_control'
                        ins = ff['ins'].get(pc)
                        kind = 'unresolved_instruction_boundary'
                        if ins:
                            op, args = ins
                            kind = ('coefficient_broadcast' if op.startswith('vbroadcast') else
                                    'memory_FMA' if op.startswith('vfmadd') and '[' in args else
                                    'register_FMA' if op.startswith('vfmadd') else
                                    'vector_load' if op.startswith('vmov') and ',' in args and '[' in args.split(',', 1)[1] else
                                    'vector_store' if op.startswith('vmov') and '[' in args.split(',', 1)[0] else
                                    'fence' if op == 'sfence' else 'other')
                        if kind == 'fence':
                            phase = 'fence_ip'
                    writer.writerow(dict(index=i, phase=phase, instruction_class=kind, function=symbol, function_offset=offset))
                    counts[phase] += 1
                    kinds[kind] += 1
                    joints[phase + ' / ' + kind] += 1
            summary = dict(period=period, slot=slot, samples=len(ips), phase_sample_counts=dict(counts),
                           instruction_class_sample_counts=dict(kinds), phase_instruction_counts=dict(joints),
                           mapped_runtime_symbol_verified=True, ECE_only_inspection=True, raw_instructions_exported=False,
                           source_disassembly_sha256=hashlib.sha256(dis.read_bytes()).hexdigest(),
                           derived_samples_sha256=hashlib.sha256(dst.read_bytes()).hexdigest(),
                           limits='Non-precise cycle IP samples have skid and period sensitivity. Regions include useful work and stalls; these are not exclusive instruction times, stall causes, or predicted speedups.')
            with (repeat / (stem + '.derived.json')).open('x') as f:
                json.dump(summary, f, indent=2)
                f.write('\n')
            results.append(summary)
    return results
