"""ECE-only sampled-IP classification; exports derived counts, never instructions."""
import collections,json,os,re
from pathlib import Path

def classify(disassembly,script,output):
 assert os.uname().nodename.split('.')[0]=='ece006','ECE-only inspection'
 funcs={};name=None
 for line in disassembly.read_text().splitlines():
  m=re.match(r'^([0-9a-f]+) <([^>]+)>:',line)
  if m:name=m[2];funcs[name]={'start':int(m[1],16),'instructions':[]}
  m=re.match(r'^\s*([0-9a-f]+):\s+([a-z][a-z0-9]*)\s*(.*)',line)
  if m and name:funcs[name]['instructions'].append((int(m[1],16),m[2],m[3]))
 f=funcs['p5_unroll_0'];ins=f['instructions'];loops=[]
 for end,op,args in ins:
  m=re.match(r'^([0-9a-f]+)\b',args)
  if op.startswith('j') and m and int(m[1],16)<end:
   begin=int(m[1],16);body=[x for x in ins if begin<=x[0]<=end];n=sum(x[1].startswith('vfmadd') for x in body)
   phase='main_reduction_body' if n>=24 else 'cleanup_reduction_body' if n else 'copy_loop_body' if any(x[1].startswith('vmov') and '[' in x[2] for x in body) else 'other_loop'
   loops.append({'begin':begin,'end':end,'instructions':len(body),'fmas':n,'phase':phase})
 inner=[l for l in loops if not any(l['begin']<=x['begin'] and x['end']<l['end'] for x in loops)]
 phase_counts=collections.Counter();opcode_counts=collections.Counter();joint=collections.Counter();symbols=collections.Counter();total=0
 for line in script.read_text().splitlines():
  if not line.strip() or line.lstrip().startswith('#'):continue
  total+=1;m=re.search(r'\b(p5_[A-Za-z0-9_]+)\+0x([0-9a-f]+)',line)
  if not m:
   phase_counts['outside_resolved_candidate']+=1;continue
  symbol,off=m[1],int(m[2],16);symbols[symbol]+=1
  if symbol not in funcs:phase_counts['candidate_unresolved']+=1;continue
  ff=funcs[symbol];pc=ff['start']+off;match=next((x for x in ff['instructions'] if x[0]==pc),None)
  phase='other_kernel_code'
  if symbol=='p5_unroll_0':
   found=[l for l in inner if l['begin']<=pc<=l['end']]
   if found:phase=min(found,key=lambda x:x['end']-x['begin'])['phase']
  elif symbol=='p5_run':phase='public_dispatch_checks'
  op,args=(match[1],match[2]) if match else ('unresolved','')
  kind='FMA' if op.startswith('vfmadd') else 'coefficient_broadcast' if op.startswith('vbroadcast') else 'vector_load' if op.startswith('vmov') and ',' in args and '[' in args.split(',',1)[1] else 'vector_store' if op.startswith('vmov') and '[' in args.split(',',1)[0] else 'branch' if op.startswith('j') else 'other'
  phase_counts[phase]+=1;opcode_counts[op]+=1;joint[phase+' / '+kind]+=1
 result={'passed':True,'samples':total,'phase_sample_counts':dict(phase_counts),'opcode_sample_counts':dict(opcode_counts),'phase_instruction_class_sample_counts':dict(joint),'candidate_symbol_counts':dict(symbols),'derived_innermost_loops':inner,'ECE_inspection_only':True,'raw_assembly_exported':False,'limits':'Cycle samples have skid and do not charge stall latency causally to the sampled instruction. Loop bodies omit surrounding initialization/stores. PEBS sampling has event-specific semantics. Stall counters overlap; no additive time decomposition.'}
 with output.open('x') as f:json.dump(result,f,indent=2);f.write('\n')
 return result
