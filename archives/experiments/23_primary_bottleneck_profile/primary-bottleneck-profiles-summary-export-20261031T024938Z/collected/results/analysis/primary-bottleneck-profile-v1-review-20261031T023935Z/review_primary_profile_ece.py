"""ECE-only recovery/inspection of existing samples; never mutates frozen raw runs."""
import collections,datetime,hashlib,json,os,re,subprocess
from pathlib import Path
assert os.uname().nodename.split('.')[0]=='ece006','ECE only'
os.sched_setaffinity(0,{0});R=Path('/scratch/nmsharma/project2_1x1');raw=R/'results/raw/primary-bottleneck-profile-v1-run-20261031T023516Z-3693687';best=R/'results/raw/unroll-layout-v1-run-20261031T015039Z-3662931-69436dba'
assert (raw/'complete.json').is_file();assert not (R/'build/suite.lock').exists()
out=R/'results/analysis'/('primary-bottleneck-profile-v1-review-'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ'));out.mkdir(parents=True)
funcs={};name=None
for line in (best/'build/candidate.disassembly.txt').read_text().splitlines():
 m=re.match(r'^([0-9a-f]+) <([^>]+)>:',line)
 if m:name=m[2];funcs[name]={'start':int(m[1],16),'ins':[]}
 m=re.match(r'^\s*([0-9a-f]+):\s+([a-z][a-z0-9]*)\s*(.*)',line)
 if m and name:funcs[name]['ins'].append((int(m[1],16),m[2],m[3]))
f=funcs['p5_unroll_0'];loops=[]
for end,op,args in f['ins']:
 m=re.match(r'^([0-9a-f]+)\b',args)
 if op.startswith('j') and m and int(m[1],16)<end:
  begin=int(m[1],16);body=[x for x in f['ins'] if begin<=x[0]<=end];n=sum(x[1].startswith('vfmadd') for x in body)
  phase='main_reduction_body' if n>=24 else 'cleanup_reduction_body' if n else 'copy_loop_body' if any(x[1].startswith('vmov') and '[' in x[2] for x in body) else 'other_loop'
  loops.append({'begin':begin,'end':end,'instructions':len(body),'fmas':n,'phase':phase})
inner=[l for l in loops if not any(l['begin']<=x['begin'] and x['end']<l['end'] for x in loops)]
lookup={}
for name,f in funcs.items():
 if not name.startswith('p5_'):continue
 for pc,op,args in f['ins']:
  phase='other_kernel_code' if name!='p5_run' else 'public_dispatch_checks'
  if name=='p5_unroll_0':
   found=[l for l in inner if l['begin']<=pc<=l['end']]
   if found:phase=min(found,key=lambda x:x['end']-x['begin'])['phase']
  kind='FMA' if op.startswith('vfmadd') else 'coefficient_broadcast' if op.startswith('vbroadcast') else 'vector_load' if op.startswith('vmov') and ',' in args and '[' in args.split(',',1)[1] else 'vector_store' if op.startswith('vmov') and '[' in args.split(',',1)[0] else 'branch' if op.startswith('j') else 'other'
  lookup[name,pc-f['start']]=(phase,op,kind)
rx=re.compile(r'\b(p5_[A-Za-z0-9_]+)\+0x([0-9a-f]+)');results=[]
for p in sorted((raw/'sampling').glob('*.perf.data')):
 stem=p.name.removesuffix('.perf.data');script=out/(stem+'.perf.script.txt')
 with script.open('x') as f:subprocess.run(['perf','script','-i',str(p),'-F','ip,sym,symoff,dso'],check=True,stdout=f)
 counts=collections.Counter();ops=collections.Counter();joint=collections.Counter();total=0
 with script.open() as f:
  for line in f:
   if not line.strip() or line.lstrip().startswith('#'):continue
   total+=1;m=rx.search(line)
   item=lookup.get((m[1],int(m[2],16))) if m else None
   if item:
    phase,op,kind=item;counts[phase]+=1;ops[op]+=1;joint[phase+' / '+kind]+=1
   else:counts['outside_resolved_candidate']+=1
 assert total>1000 and sum(counts.values())==total
 d={'passed':True,'source_raw_run':raw.name,'source_perf_data_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'source_perf_data_stays_on_ECE':True,'samples':total,'phase_sample_counts':dict(counts),'opcode_sample_counts':dict(ops),'phase_instruction_class_sample_counts':dict(joint),'derived_innermost_loops':inner,'ECE_inspection_only':True,'raw_assembly_exported':False,'recovery':'Old perf script omitted ip field and rendered blank lines; existing native samples recovered with ip,sym,symoff,dso. Original raw files unchanged.','limits':'Cycle samples can skid; necessary FMA samples do not establish wasted cycles. Overlapping counters and loop-body samples are not additive phase execution times.'}
 (out/(stem+'.derived.json')).write_text(json.dumps(d,indent=2)+'\n');results.append({'name':stem,'samples':total,'phase_sample_counts':dict(counts),'joint':dict(joint)})
(out/'recovery_receipt.json').write_text(json.dumps({'passed':True,'raw_originals_unchanged':True,'profile_source':'primary_bottleneck_profile_v1','results':results},indent=2)+'\n')
print(json.dumps({'analysis':str(out),'results':results},indent=2))
