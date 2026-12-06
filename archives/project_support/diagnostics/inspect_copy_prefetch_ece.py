"""ECE-only derived copy-helper allocation/grouping summary, no instructions exported."""
from pathlib import Path
import collections,datetime,hashlib,json,os,re,sys
assert os.uname().nodename.split('.')[0]=='ece006','ECE-only inspection'
os.sched_setaffinity(0,{0});p=Path(sys.argv[1]);out=Path(sys.argv[2])
funcs={};cur=None
for line in p.read_text().splitlines():
 m=re.match(r'^([0-9a-f]+) <([^>]+)>:',line)
 if m:cur=m[2];funcs[cur]=[]
 m=re.match(r'^\s*([0-9a-f]+):\s+([a-z][a-z0-9]*)\s*(.*)',line)
 if m and cur:funcs[cur].append((m[2],m[3]))
records=[]
for n,rows in funcs.items():
 if 'pack_four_rows' not in n:continue
 kinds=[];frame=any(op=='mov' and args.replace(' ','')=='rbp,rsp' for op,args in rows)
 for op,args in rows:
  if not op.startswith('vmov') or 'ymm' not in args:continue
  dest,_,src=args.partition(',')
  if '[' in src:kinds.append('load')
  elif '[' in dest:kinds.append('store')
 runs=[]
 for kind in kinds:
  if runs and runs[-1]['kind']==kind:runs[-1]['count']+=1
  else:runs.append({'kind':kind,'count':1})
 stack=[(op,args) for op,args in rows if '[rsp' in args or frame and '[rbp' in args]
 records.append({'function':n,'instructions':len(rows),'YMM_registers':len(set(re.findall(r'\bymm\d+\b',' '.join(a for _,a in rows)))),'vector_stack_references':sum('ymm' in a or 'xmm' in a for _,a in stack),'scalar_stack_references':sum('ymm' not in a and 'xmm' not in a for _,a in stack),'prefetch_opcodes':dict(collections.Counter(op for op,_ in rows if op.startswith('prefetch'))),'vector_loads':kinds.count('load'),'vector_stores':kinds.count('store'),'load_store_run_counts':runs})
assert records
d={'passed':True,'inspection_location':os.uname().nodename,'source_disassembly_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'source_frozen_run':p.parents[1].name,'copy_helpers':records,'raw_instructions_or_operands_exported':False,'limits':'Static copy-helper summary only; not unique causal attribution or a human full hot-loop review. Whole-call timing remains authoritative.'}
with out.open('x') as f:json.dump(d,f,indent=2);f.write('\n')
print(json.dumps({'file':str(out),'source_sha256':d['source_disassembly_sha256'],'helpers':[{k:r[k] for k in ['function','instructions','YMM_registers','vector_stack_references','scalar_stack_references','prefetch_opcodes']} for r in records]},indent=2))
