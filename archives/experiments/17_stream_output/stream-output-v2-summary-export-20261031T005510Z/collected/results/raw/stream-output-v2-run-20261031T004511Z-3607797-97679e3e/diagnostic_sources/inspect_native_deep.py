"""Inspect assembly on ECE only; emit derived counts, never raw instructions."""
from pathlib import Path
import argparse
import collections
import hashlib
import json
import os
import re


def review(path):
    assert os.uname().sysname=='Linux' and os.uname().nodename.split('.')[0]=='ece006','ECE-only assembly inspection'
    funcs={};current=None
    for line in path.read_text().splitlines():
        m=re.match(r'^([0-9a-f]+) <([^>]+)>:',line)
        if m:current=m[2];funcs[current]=[]
        m=re.match(r'^\s*([0-9a-f]+):\s+([a-z][a-z0-9]*)\s*(.*)',line)
        if m and current:funcs[current].append((int(m[1],16),m[2],m[3]))
    records=[]
    for name,instructions in funcs.items():
        loops=[];frame=any(op=='mov' and args.replace(' ','')=='rbp,rsp' for _,op,args in instructions)
        for end,op,args in instructions:
            m=re.match(r'^([0-9a-f]+)\b',args)
            if not op.startswith('j') or not m or int(m[1],16)>=end:continue
            start=int(m[1],16);body=[r for r in instructions if start<=r[0]<=end]
            fmas=[r for r in body if r[1].startswith('vfmadd') and r[1].endswith('ps')]
            if fmas:loops.append((start,end,body,fmas))
        for start,end,body,fmas in loops:
            if any(start<=a and b<end for a,b,_,_ in loops):continue
            regs=set(re.findall(r'\bymm\d+\b',' '.join(x[2] for x in body)))
            stacks=[x for x in body if '[rsp' in x[2] or frame and '[rbp' in x[2]]
            destinations=collections.Counter(x[2].split(',')[0].strip() for x in fmas)
            records.append({'function':name,'start':hex(start),'end':hex(end),'instructions':len(body),
                'opcode_counts':dict(collections.Counter(x[1] for x in body)),
                'vector_FMA':len(fmas),'distinct_accumulator_destinations':len(destinations),
                'updates_per_accumulator':dict(destinations),'YMM_registers':len(regs),
                'scalar_stack_references':sum('ymm' not in x[2] and 'xmm' not in x[2] for x in stacks),
                'vector_stack_references':sum('ymm' in x[2] or 'xmm' in x[2] for x in stacks),
                'memory_operand_FMAs':sum('[' in x[2] for x in fmas),
                'calls':sum(x[1].startswith('call') for x in body),
                'mask_instructions':sum('mask' in x[1] for x in body)})
    store_fences=[{'function':n,'non_temporal_vector_stores':sum(op=='vmovntps' for _,op,_ in rows),'store_fences':sum(op=='sfence' for _,op,_ in rows)} for n,rows in funcs.items() if n.startswith('p5_stream_')]
    return {'inspection_location':os.uname().nodename,'source_name':path.name,
        'source_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'loops':records,'stream_store_fence_summary':store_fences,
        'raw_assembly_exported':False,
        'limits':'Innermost vector-FMA backward branches, including non-hot/cleanup paths. Counts do not prove stall-free execution or a unique cache/TLB cause. rbp classified as stack only when frame setup is observed.'}


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('output',type=Path)
    a=p.parse_args();r=review(a.source)
    with a.output.open('x') as f:json.dump(r,f,indent=2);f.write('\n')
    print(json.dumps({'output':str(a.output),'loops':len(r['loops']),'inspection_location':r['inspection_location']}))
