"""ECE-only derived load/register-move counts; never export instructions/operands."""
from pathlib import Path
import hashlib,json,os,re,sys
assert os.uname().nodename.split('.')[0]=='ece006';os.sched_setaffinity(0,{0})
source,out=map(Path,sys.argv[1:]);summary=json.loads((source/'native_loop_summary.json').read_text());p=source/'candidate.disassembly.txt';assert hashlib.sha256(p.read_bytes()).hexdigest()==summary['source_sha256'];funcs={};current=None
for line in p.read_text().splitlines():
 m=re.match(r'^([0-9a-f]+) <([^>]+)>:',line)
 if m:current=m[2];funcs[current]=[]
 m=re.match(r'^\s*([0-9a-f]+):\s+([a-z][a-z0-9]*)\s*(.*)',line)
 if m and current:funcs[current].append((int(m[1],16),m[2],m[3]))
rows=[]
for loop in summary['loops']:
 if loop['function'] not in ['p5_unroll_0','p5_unroll_1'] or loop['vector_FMA']!=48:continue
 body=[x for x in funcs[loop['function']] if int(loop['start'],16)<=x[0]<=int(loop['end'],16)];moves=[x for x in body if x[1] in ['vmovaps','vmovups']]
 rows.append({'function':loop['function'],'start':loop['start'],'instructions':loop['instructions'],'vector_FMAs':48,'explicit_vector_loads':sum('[' in args and '[' not in args.split(',')[0] for _,_,args in moves),'vector_register_moves':sum('[' not in args for _,_,args in moves),'memory_operand_FMAs':loop['memory_operand_FMAs'],'vector_stack_references':loop['vector_stack_references'],'physical_YMM_names':loop['YMM_registers']})
r={'inspection_location':os.uname().nodename,'source_disassembly_sha256':summary['source_sha256'],'rows':rows,'raw_instructions_or_operands_exported':False,'limits':'Static per-U4 loop counts, not measured dynamic cost or unique cause. Memory-FMA counts may include repeated input loads; all emitted work remains charged.'}
with out.open('x') as f:json.dump(r,f,indent=2);f.write('\n')
print(json.dumps(r,indent=2))
