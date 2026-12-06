#!/usr/bin/env python3
"""Extract primary loop-control facts and inspect ELF bytes; never load a kernel."""
import hashlib
import json
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
XML = ROOT / 'evidence/uops-instructions.xml'
BINARY = ROOT / 'results/collected/suite-target-20261029T024716Z/build/libp2.so'
EXPECTED = 'c580207a3ca581b5cf202fa23e94864662aeb9f28dece14fd04d008ee1b68662'


def main():
    binary = BINARY.read_bytes()
    assert hashlib.sha256(binary).hexdigest() == EXPECTED
    assert binary[:6] == b'\x7fELF\x02\x01', 'Expected little-endian ELF64'
    phoff = struct.unpack_from('<Q', binary, 32)[0]
    size, count = struct.unpack_from('<HH', binary, 54)

    def at(address, length):
        for index in range(count):
            kind, _, offset, base, _, filesz, _, _ = struct.unpack_from(
                '<IIQQQQQQ', binary, phoff + index * size)
            if kind == 1 and base <= address and address + length <= base + filesz:
                start = offset + address - base
                return binary[start:start + length]
        raise ValueError(f'No file-backed segment for {address:x}')

    loops = []
    for name, cmp_address, branch_address, branch_bytes in [
        ('direct_5_16', 0x2147, 0x214a, b'\x75\x9c'),
        ('direct_6_16', 0x39b7, 0x39ba, b'\x75\x8c'),
    ]:
        assert at(cmp_address, 3) == b'\x49\x39\xf0'
        assert at(branch_address, 2) == branch_bytes
        loops.append(dict(function=name, cmp_address=hex(cmp_address),
                          cmp='cmp r8,rsi', cmp_bytes=at(cmp_address, 3).hex(' '),
                          branch_address=hex(branch_address), branch='jne rel8 (JNZ)',
                          branch_bytes=branch_bytes.hex(' ')))
    wanted = {'CMP_39 (R64, R64)', 'JNZ (Rel8)'}
    records = []
    for _, element in ET.iterparse(XML, events=['end']):
        if element.tag != 'instruction':
            continue
        if element.get('string') in wanted:
            measurement = element.find("architecture[@name='BDW']/measurement")
            assert measurement is not None
            records.append(dict(instruction=element.attrib,
                                operands=[x.attrib for x in element.findall('operand')],
                                measurement=measurement.attrib,
                                latencies=[x.attrib for x in measurement.findall('latency')]))
        element.clear()
    assert {x['instruction']['string'] for x in records} == wanted
    result = dict(source='https://uops.info/instructions.xml',
                  source_sha256=hashlib.sha256(XML.read_bytes()).hexdigest(),
                  microarchitecture='BDW', binary=str(BINARY.relative_to(ROOT)),
                  binary_sha256=EXPECTED, loops=loops, records=records,
                  scope='Offline primary-record extraction and ELF byte inspection only; no native execution.',
                  interpretation={
                      'cmp': 'Either register input -> flags: 1 cycle; loop/port reciprocal throughput 0.25 cycles; unrolled harness 0.33; one uop on p0156.',
                      'branch': 'Reads ZF and RIP; one uop on p06; port-computed 0.50 cycles, measured generic harness loop 2.12/unrolled 1.48; no latency entry supplied.',
                      'fusion': 'CMP_39 record lists JNZ Rel8 as macro-fusible. Eligibility supports a conditional fused front-end model, not a measured fused-pair latency.',
                      'remaining': 'Individual JNZ flag-to-control latency and exact fused-pair timing are not measured by this project or supplied in this record.'})
    path = ROOT / 'evidence/loop_control_characterization.json'
    path.write_text(json.dumps(result, indent=2) + '\n')
    print(path)


if __name__ == '__main__':
    main()
