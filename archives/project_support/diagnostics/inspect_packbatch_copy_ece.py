"""ECE-only derived copy-helper allocation/grouping summary, no instructions exported."""
from pathlib import Path
import collections,datetime,hashlib,json,os,re
assert os.uname().nodename.split('.')[0]=='ece006','ECE-only inspection'
R=Path('/scratch/nmsharma/project2_1x1');p=R/'results/raw/primary-packbatch-v1-run-20261031T025410Z-3706603-fb948571/build/candidate.disassembly.txt';assert not (R/'build/suite.lock').exists()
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
 records.append({'function':n,'instructions':len(rows),'YMM_registers':len(set(re.findall(r'\bymm\d+\b',' '.join(a for _,a in rows)))),'vector_stack_references':sum('ymm' in a or 'xmm' in a for _,a in stack),'scalar_stack_references':sum('ymm' not in a and 'xmm' not in a for _,a in stack),'vector_loads':kinds.count('load'),'vector_stores':kinds.count('store'),'load_store_run_counts':runs})
assert len(records)==2 and all(r['YMM_registers']==8 and r['vector_stack_references']==0 for r in records)
d={'passed':True,'inspection_location':os.uname().nodename,'source_disassembly_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'source_frozen_run':p.parents[1].name,'copy_helpers':records,'raw_instructions_or_operands_exported':False,'limits':'Static copy-helper summary only; not unique causal attribution or a human full hot-loop review. Whole-call timing remains authoritative.'}
out=R/'results'/('primary-packbatch-copy-inspection-'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'.json');out.write_text(json.dumps(d,indent=2)+'\n');print(json.dumps({'file':str(out),'summary':d},indent=2))
