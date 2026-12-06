#!/usr/bin/env python3
"""Inventory backward-branch FMA loops; observations require human review."""
import re


def inspect(text):
    functions, current = {}, None
    for line in text.splitlines():
        label = re.match(r'^([0-9a-f]+) <([^>]+)>:', line)
        if label:
            current = label[2]; functions[current] = []
        instruction = re.match(r'^\s*([0-9a-f]+):\s+([a-z][a-z0-9]*)\s*(.*)', line)
        if instruction and current:
            functions[current].append((int(instruction[1], 16), instruction[2], instruction[3]))
    loops = []
    for name, instructions in functions.items():
        for address, opcode, operands in instructions:
            target = re.match(r'([0-9a-f]+)\b', operands)
            if not opcode.startswith('j') or not target or int(target[1], 16) >= address:
                continue
            body = [r for r in instructions if int(target[1], 16) <= r[0] <= address]
            fma = sum('vfmadd' in op and op.endswith('ps') for _, op, _ in body)
            if not fma:
                continue
            loops.append({'function': name, 'start': hex(int(target[1], 16)), 'end': hex(address),
                'instructions': len(body), 'vector_fma': fma,
                'ymm_stack_references': sum('ymm' in args and ('[rsp' in args or '[rbp' in args)
                                            for _, _, args in body),
                'calls': sum(op.startswith('call') for _, op, _ in body),
                'broadcasts': sum(op.startswith('vbroadcast') for _, op, _ in body)})
    return {'loops': loops, 'manual_review_required': True,
        'scope': 'Backward branches can enclose nested loops; stack/address forms and hot-loop identity require review. No measured cache or stall attribution.'}
