"""ECE-only supplementary copy/store inventory; export derived counts only."""
from pathlib import Path
import collections
import hashlib
import json
import os
import re
import sys

assert os.uname().nodename.split('.')[0]=='ece006', 'ECE-only assembly inspection'
source=Path(sys.argv[1]);out=Path(sys.argv[2]);funcs={};current=None
for line in source.read_text().splitlines():
    m=re.match(r'^([0-9a-f]+) <([^>]+)>:',line)
    if m:current=m[2];funcs[current]=[]
    m=re.match(r'^\s*([0-9a-f]+):\s+([a-z][a-z0-9]*)\s*(.*)',line)
    if m and current:funcs[current].append((m[2],m[3]))
records=[]
for name,ins in funcs.items():
    if not any(x in name for x in ['overlap_primary','copy_four_rows_piece','pack_four_rows','pack_block_major','p5_unroll_']):continue
    frame=any(op=='mov' and args.replace(' ','')=='rbp,rsp' for op,args in ins)
    stacks=[(op,args) for op,args in ins if '[rsp' in args or frame and '[rbp' in args]
    records.append(dict(function=name,static_instructions=len(ins),
        opcode_counts=dict(collections.Counter(op for op,_ in ins)),
        YMM_registers=len(set(re.findall(r'\bymm\d+\b',' '.join(args for _,args in ins)))),
        vector_stack_references=sum('ymm' in x or 'xmm' in x for _,x in stacks),
        scalar_stack_references=sum('ymm' not in x and 'xmm' not in x for _,x in stacks),
        non_temporal_vector_stores=sum(op=='vmovntps' for op,_ in ins),
        store_fences=sum(op=='sfence' for op,_ in ins),
        calls=sum(op.startswith('call') for op,_ in ins)))
d=dict(inspection_location=os.uname().nodename,source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
       records=records,raw_assembly_exported=False,
       limits='Static counts include setup/cleanup/outer control. No dynamic instruction or stall attribution.')
with out.open('x') as f:json.dump(d,f,indent=2);f.write('\n')
print(json.dumps({'output':str(out),'functions':len(records)}))
