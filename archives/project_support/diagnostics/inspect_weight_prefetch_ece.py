"""ECE-only vector-move classification; export counts, never raw instructions."""
from pathlib import Path
import hashlib,json,os,re,sys
assert os.uname().nodename.split('.')[0]=='ece006';R=Path('/scratch/nmsharma/project2_1x1');records=[]
for run in sys.argv[2:]:
 folder=R/'results/raw'/run/'build';source=folder/'candidate.disassembly.txt';loops=json.loads((folder/'native_loop_summary.json').read_text());assert hashlib.sha256(source.read_bytes()).hexdigest()==loops['source_sha256'];functions={};name=None
 for line in source.read_text().splitlines():
  m=re.match(r'^([0-9a-f]+) <([^>]+)>:',line)
  if m:name=m[2];functions[name]=[]
  m=re.match(r'^\s*([0-9a-f]+):\s+([a-z][a-z0-9]*)\s*(.*)',line)
  if m and name:functions[name].append((int(m[1],16),m[2],m[3]))
 for loop in loops['loops']:
  if loop['vector_FMA']!=48:continue
  rows=[(op,args) for pc,op,args in functions[loop['function']] if int(loop['start'],16)<=pc<=int(loop['end'],16)];moves=[(op,args) for op,args in rows if op.startswith('vmov') and 'ymm' in args]
  counts={'explicit_vector_loads':sum('[' in args.split(',',1)[-1] for op,args in moves),'explicit_vector_stores':sum('[' in args.split(',',1)[0] for op,args in moves),'register_to_register_vector_moves':sum('[' not in args for op,args in moves)}
  records.append({'run':run,'function':loop['function'],'start':loop['start'],'end':loop['end'],'instructions':loop['instructions'],'vector_FMA':48,'YMM_registers':loop['YMM_registers'],'vector_stack_references':loop['vector_stack_references'],'memory_operand_FMAs':loop['memory_operand_FMAs'],'move_counts':counts,'prefetch_instructions':sum(op.startswith('prefetch') for op,args in rows),'source_disassembly_sha256':loops['source_sha256']})
out={'ECE_only':True,'records':records,'raw_instructions_exported':False,'limits':'Static main-loop classification, not causal cycle cost, execution frequency or speedup.'};Path(sys.argv[1]).write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
