#!/usr/bin/env python3
import os,sys,json,hashlib,subprocess,platform,datetime,uuid,ctypes as ct,time,mmap,math,resource,re,traceback,statistics,csv,shutil
from pathlib import Path
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1]
def save(p,x):
 with Path(p).open('x') as f:json.dump(x,f,indent=2);f.write('\n')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def target():
 assert platform.system()=='Linux' and platform.machine()=='x86_64' and platform.node().split('.')[0]=='ece006','ECE006 only'
def check_protected():
 for p,h in json.loads((HERE/'protected_before.json').read_text()).items():assert sha(ROOT/p)==h,p
 for p,h in json.loads((HERE/'source_manifest.json').read_text()).items():assert sha(HERE/p)==h,p
 return True
def run(cmd,out):
 print('START',out.name,flush=True)
 with out.open('x') as f:rc=subprocess.call(cmd,stdout=f,stderr=subprocess.STDOUT,cwd=ROOT)
 print('END',out.name,rc,flush=True);assert rc==0,str(out)
def imports():
 sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'diagnostics/block_major_input_v1')]
 import numpy as np
 from common import load_case,ptr,oracle,errors,Lib
 from candidate import Candidate
 from benchmark import sample,calibrate
 import support as support
 return np,load_case,ptr,oracle,errors,Lib,Candidate,sample,calibrate,support
P=ct.POINTER(ct.c_float)
def setup(out):
 np,load_case,ptr,oracle,errors,Lib,Candidate,sample,calibrate,support=imports()
 plan=json.loads((HERE/'plan.json').read_text());ident=json.loads((out/'build/identity.json').read_text())
 new=Candidate(out/'build/libpanel5_candidate.so',ident['library']);new.lib.p6_run.argtypes=[ct.c_void_p,P,P,ct.c_int];new.lib.p6_run.restype=ct.c_int
 new.lib.p6_silu.argtypes=[P,P,ct.c_size_t];new.lib.p6_silu.restype=None
 new.lib.p6_frozen.argtypes=[ct.c_void_p,ct.c_void_p,P,P,ct.c_int,ct.c_size_t];new.lib.p6_frozen.restype=ct.c_int
 frozen=Candidate(ROOT/plan['baseline']['library'],plan['baseline']['sha256']);old=Candidate(ROOT/plan['historical90']['library'],plan['historical90']['sha256'])
 return plan,new,frozen,old,(np,load_case,ptr,oracle,errors,Lib,Candidate,sample,calibrate,support)
def stable(np,z):
 z=np.asarray(z,dtype=np.float64);t=np.exp(-np.abs(z));return np.where(z>=0,z/(1+t),(z*t)/(1+t))
def validate(out):
 plan,new,frozen,old,imp=setup(out);np,load_case,ptr,oracle,errors,Lib,Candidate,sample,calibrate,support=imp
 rng=np.random.default_rng(618)
 bits=rng.integers(0,2**32,size=1000003,dtype=np.uint32).view(np.float32);bits=bits[np.isfinite(bits)]
 x=np.concatenate([bits,np.linspace(-100,100,200003,dtype=np.float32),np.linspace(-1,1,200003,dtype=np.float32),np.array([0.,-0.,-87.33654,87.33654,np.finfo(np.float32).tiny,-np.finfo(np.float32).tiny],dtype=np.float32)])
 y=np.empty_like(x);new.lib.p6_silu(ptr(x),ptr(y),x.size);ref=stable(np,x);delta=np.abs(y.astype(np.float64)-ref);scaled=delta/(1e-6+1e-6*np.abs(ref));assert np.isfinite(y).all() and scaled.max()<=1.,float(scaled.max())
 y2=x.copy();new.lib.p6_silu(ptr(y2),ptr(y2),x.size);assert np.array_equal(y.view(np.uint32),y2.view(np.uint32))
 save(out/'activation_accuracy.json',dict(passed=True,finite_values=int(x.size),max_abs=float(delta.max()),max_scaled=float(scaled.max()),atol=1e-6,rtol=1e-6,inplace_outofplace_bitwise=True,scope='finite FP32; dense near zero/range boundaries and random finite bit patterns'))
 lookup={x['case_id']:x for x in json.loads((ROOT/'data/cases/cases.json').read_text())};count=0
 with (out/'numerics.jsonl').open('x',buffering=1) as log:
  for case_id in plan['cases_for_numeric_validation']:
   source,w,b,captured=load_case(lookup[case_id])
   for bias in [True,False]:
    bb=b if bias else None;h=new.context(source,w,bb);hf=frozen.context(source,w,bb)
    try:
     for changed in [False,True]:
      xx=np.ascontiguousarray(source if not changed else np.float32(-.5)*source);raw=np.empty_like(captured);conv=np.empty_like(captured)
      assert frozen.lib.p5_run(hf,ptr(xx),ptr(raw),1)==0
      assert new.lib.p5_run(h,ptr(xx),ptr(conv),1)==0
      assert np.array_equal(raw.view(np.uint32),conv.view(np.uint32)),'Convolution changed'
      conv_error=errors(conv,oracle(xx,w,bb).reshape(captured.shape));assert conv_error['passed']
      if bias and not changed:assert errors(conv,captured)['passed']
      ref=stable(np,oracle(xx,w,bb).reshape(captured.shape));sep=np.empty_like(raw);new.lib.p6_silu(ptr(raw),ptr(sep),raw.size)
      for v in range(4):
       actual=np.empty_like(captured);assert new.lib.p6_run(h,ptr(xx),ptr(actual),v)==0
       err=errors(actual,ref);bitwise=bool(np.array_equal(actual.view(np.uint32),sep.view(np.uint32)))
       row=dict(case_id=case_id,mode=v,bias=bias,changed_input=changed,FP64=err,bitwise_separate=bitwise,conv_bitwise_frozen=True)
       log.write(json.dumps(row)+'\n');assert err['passed'] and bitwise,row;count+=1
    finally:new.lib.p5_destroy(h);frozen.lib.p5_destroy(hf)
 save(out/'numerical_validation.json',dict(passed=True,checks=count,captures=len(plan['cases_for_numeric_validation']),all_conv_bitwise_frozen=True,all_composed_bitwise_separate=True,scope='Primary is truly fused; nonprimary fallback composes convolution and activation for regression only'))
 print('PASS numerical checks',count,flush=True)
def inspect(out):
 text=(out/'build/candidate.disassembly.txt').read_text();summary={}
 for name in ['p6_primary_m6','p6_primary_m5']:
  match=re.search(r'^([0-9a-f]+) <'+name+r'>:\n(.*?)(?=\n[0-9a-f]+ <|\Z)',text,re.M|re.S);assert match,name
  body=match.group(2);lines=body.splitlines();registers=sorted(set(int(x) for x in re.findall(r'ymm(\d+)',body)))
  stack=[l for l in lines if re.search(r'\b[xy]mm\d+',l) and re.search(r'\[(?:rsp|rbp)(?:\+|\-|\])',l)]
  inst=[]
  for l in lines:
   m=re.match(r'\s*([0-9a-f]+):\s*(\S+)\s*(.*)',l)
   if m:inst.append((int(m[1],16),m[2],m[3]))
  loops=[]
  for addr,mn,ops in inst:
   if mn.startswith('j'):
    q=re.match(r'([0-9a-f]+)\b',ops)
    if q and int(q[1],16)<addr:
     chunk=[(a,b,c) for a,b,c in inst if int(q[1],16)<=a<=addr];fm=sum('fmadd' in b for a,b,c in chunk)
     if fm>=8:loops.append(dict(instructions=len(chunk),fmas=fm,vector_stack_accesses=sum(bool(re.search(r'\b[xy]mm\d+',c) and re.search(r'\[(?:rsp|rbp)(?:\+|\-|\])',c)) for a,b,c in chunk)))
  summary[name]=dict(ymm_registers=len(registers),vector_stack_accesses_whole_function=len(stack),reduction_loop_candidates=loops,raw_instructions_retained_on_ECE=True)
 save(out/'build/inspection_summary.json',summary)
 print('ECE inspection summary',json.dumps(summary),flush=True)
def aligned(np,shape,offset=0):
 size=math.prod(shape)*4;mem=mmap.mmap(-1,math.ceil((size+4096)/4096)*4096,flags=mmap.MAP_PRIVATE|mmap.MAP_ANONYMOUS,prot=mmap.PROT_READ|mmap.PROT_WRITE)
 view=np.ndarray(shape,dtype=np.float32,buffer=mem,offset=offset);view.fill(0);assert view.ctypes.data%4096==offset
 return mem,view
def worker(out,rep):
 target();check_protected();assert json.loads((out/'numerical_validation.json').read_text())['passed']
 os.sched_setaffinity(0,{18});plan,new,frozen,old,imp=setup(out);np,load_case,ptr,oracle,errors,Lib,Candidate,sample,calibrate,support=imp
 dest=out/f'repeat-{rep}';dest.mkdir();lookup={x['case_id']:x for x in json.loads((ROOT/'data/cases/cases.json').read_text())};x,w,b,captured=load_case(lookup[plan['primary']['case_id']]);ref=stable(np,captured)
 maps=[];inputs={}
 for slot in [0,1]:
  mem,xx=aligned(np,x.shape);maps.append(mem);inputs[slot,0]=xx
  if slot==0:inputs[0,16]=np.ndarray(x.shape,dtype=np.float32,buffer=mem,offset=16)
 mem,y=aligned(np,captured.shape);maps.append(mem)
 h=new.context(x,w,b);hf=frozen.context(x,w,b);ho=old.context(x,w,b);original=Lib(ROOT/'build/libp2.so');lib=original.lib
 lib.p2_cycles_open.restype=ct.c_int;lib.p2_cycles_begin.argtypes=[ct.c_int];lib.p2_cycles_end.argtypes=[ct.c_int,ct.POINTER(ct.c_ulonglong)];lib.p2_cycles_close.argtypes=[ct.c_int];fd=lib.p2_cycles_open();assert fd>=0
 fp=ct.cast(frozen.lib.p5_run,ct.c_void_p);fo=ct.cast(old.lib.p5_run,ct.c_void_p);nvals=y.size
 save(dest/'environment.json',dict(pid=os.getpid(),affinity=sorted(os.sched_getaffinity(0)),candidate_sha256=sha(out/'build/libpanel5_candidate.so'),exact91_sha256=sha(ROOT/plan['baseline']['library']),historical90_sha256=sha(ROOT/plan['historical90']['library']),counter_fd=fd,input_addresses={str(k):int(v.ctypes.data) for k,v in inputs.items()},output_address=int(y.ctypes.data),maps=Path('/proc/self/maps').read_text(),numa_maps=Path('/proc/self/numa_maps').read_text()))
 states=[(0,0),(1,0),(0,16)];names=plan['operations'];grid=[(name,slot,offset) for name in names for slot,offset in states]
 def call_for(name,slot,offset):
  xx=inputs[slot,offset];xp,yp=ptr(xx),ptr(y)
  if name in ['exact91_separate','exact91_AA']:return lambda:new.lib.p6_frozen(fp,hf,xp,yp,1,nvals)
  if name=='historical90_separate':return lambda:new.lib.p6_frozen(fo,ho,xp,yp,1,nvals)
  v={'cached_separate':1,'fused_m6':2,'fused_m5':3}[name];return lambda:new.lib.p6_run(h,xp,yp,v)
 def test(item,stage,log):
  name,slot,offset=item;np.copyto(inputs[slot,offset],x);fn=call_for(*item);assert fn()==0;err=errors(y,ref);log.write(json.dumps(dict(name=name,slot=slot,offset=offset,stage=stage,**err))+'\n');assert err['passed'];return fn
 with (dest/'checks.jsonl').open('x',buffering=1) as checks,(dest/'samples.jsonl').open('x',buffering=1) as raw,(dest/'calibration.jsonl').open('x',buffering=1) as cal,(dest/'quiet.jsonl').open('x',buffering=1) as quiet:
  support.quiet([18,38],{'protocol':plan['protocol']},quiet);iterations={}
  for item in grid:
   fn=test(item,'prefault',checks)
   for _ in range(5):fn()
   iterations[item]=calibrate(fn,.075);cal.write(json.dumps(dict(name=item[0],slot=item[1],offset=item[2],iterations=iterations[item]))+'\n')
  for round in range(7):
   for role in ['anchor_before','grid','anchor_after']:
    items=grid if role=='grid' else [('exact91_separate',slot,offset) for slot,offset in states]
    seed=round+31*(rep-1)+(role=='anchor_after');k=seed%len(items);items=items[k:]+items[:k]
    if seed%2:items=list(reversed(items))
    for item in items:
     fn=test(item,'before_batch',checks);n=iterations[item]
     for retry in range(5):
      before=support.snapshot([18,38]);usage=resource.getrusage(resource.RUSAGE_SELF);cpu=time.thread_time_ns();dt,cycles,ratio=sample(fn,n,lib,fd);cpu=time.thread_time_ns()-cpu;after=support.snapshot([18,38]);usage2=resource.getrusage(resource.RUSAGE_SELF)
      row=dict(repeat=rep,round=round,role=role,name=item[0],slot=item[1],offset=item[2],retry=retry,iterations=n,elapsed_ns=dt,user_cycles=cycles,counter_running_ratio=ratio,thread_cpu_ns=cpu,cpu_elapsed_ratio=cpu/dt,voluntary_switches=usage2.ru_nvcsw-usage.ru_nvcsw,involuntary_switches=usage2.ru_nivcsw-usage.ru_nivcsw,activity=support.activity(before,after),accepted=dt>=50000000)
      raw.write(json.dumps(row)+'\n');assert cycles is not None and ratio>=.99,row
      if row['accepted']:break
      n=max(n+1,math.ceil(n*55000000/dt))
     else:raise RuntimeError('duration qualification exhausted')
     test(item,'after_batch',checks)
   print('TIMING repeat',rep,'round',round+1,flush=True)
 lib.p2_cycles_close(fd);new.lib.p5_destroy(h);frozen.lib.p5_destroy(hf);old.lib.p5_destroy(ho);check_protected()
 save(dest/'complete.json',dict(passed=True))
def analyze(out):
 groups={};rows=[]
 for rep in range(1,4):
  assert json.loads((out/f'repeat-{rep}/complete.json').read_text())['passed']
  for line in (out/f'repeat-{rep}/samples.jsonl').read_text().splitlines():
   row=json.loads(line);rows.append(row)
   if row['accepted'] and row['role']=='grid':groups.setdefault((rep,row['name'],row['slot'],row['offset']),[]).append(row)
 med=[]
 for (rep,name,slot,offset),values in sorted(groups.items()):
  assert len(values)==7
  med.append(dict(repeat=rep,name=name,slot=slot,offset=offset,cycles=statistics.median(x['user_cycles']/x['iterations'] for x in values),ns=statistics.median(x['elapsed_ns']/x['iterations'] for x in values)))
 with (out/'condition_medians.csv').open('x',newline='') as f:w=csv.DictWriter(f,fieldnames=list(med[0]));w.writeheader();w.writerows(med)
 pairs=[]
 for rep in range(1,4):
  for slot in [0,1]:
   look={x['name']:x for x in med if x['repeat']==rep and x['slot']==slot and x['offset']==0}
   for name in ['cached_separate','fused_m6','fused_m5','exact91_AA','historical90_separate']:
    x=look[name];a=look['exact91_separate'];c=look['cached_separate'];pairs.append(dict(repeat=rep,slot=slot,name=name,cycles=x['cycles'],ns=x['ns'],cycle_change_vs_exact91=x['cycles']/a['cycles']-1,cycle_change_vs_cached=x['cycles']/c['cycles']-1,time_speedup_vs_exact91=a['ns']/x['ns']))
 save(out/'paired_comparison.json',pairs)
 summary={name:dict(cycles_range=[min(x['cycles'] for x in med if x['name']==name and x['offset']==0),max(x['cycles'] for x in med if x['name']==name and x['offset']==0)],ns_range=[min(x['ns'] for x in med if x['name']==name and x['offset']==0),max(x['ns'] for x in med if x['name']==name and x['offset']==0)]) for name in json.loads((HERE/'plan.json').read_text())['operations']}
 save(out/'outcome.json',dict(scope='Complete primary Conv+bias+SiLU, same activation in both paths; no detector integration or Conv-only95% claim',accepted_batches=sum(x['accepted'] for x in rows),short_batches=sum(not x['accepted'] for x in rows),descheduling_flagged=sum(x['cpu_elapsed_ratio']<.98 for x in rows),minimum_cpu_elapsed_ratio=min(x['cpu_elapsed_ratio'] for x in rows),summaries=summary,all_records_retained=True))
 print('RESULT',json.dumps(summary),flush=True)
def parent():
 target();check_protected();assert not (ROOT/'build/suite.lock').exists()
 out=ROOT/'results/raw'/('conv-silu-v1-run-'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+str(os.getpid())+'-'+uuid.uuid4().hex[:8]);out.mkdir();print('ATTEMPT',out,flush=True)
 save(HERE/'latest_attempt.json',dict(attempt=str(out)));lock=ROOT/'build/suite.lock';lock.mkdir();save(lock/'conv_silu_owner.json',dict(pid=os.getpid(),attempt=str(out)));shutil.copytree(HERE,out/'diagnostic_sources');b=out/'build';b.mkdir();plan=json.loads((HERE/'plan.json').read_text());flags=plan['flags']
 try:
  assert subprocess.check_output(['/usr/bin/g++','-dumpfullversion'],text=True).strip()=='8.5.0'
  run(['/usr/bin/g++',*flags,'-fPIC','-shared',str(HERE/'candidate.cpp'),'-o',str(b/'libpanel5_candidate.so')],b/'gcc-build.log')
  save(b/'identity.json',dict(library=sha(b/'libpanel5_candidate.so')))
  for name in ['base','fusion']:
   run(['/usr/bin/g++',*flags,str(HERE/f'guard_{name}.cpp'),'-L'+str(b),'-lpanel5_candidate','-Wl,-rpath,$ORIGIN','-o',str(b/f'guard_{name}')],b/f'guard_{name}_build.log')
   run(['taskset','-c','18',str(b/f'guard_{name}')],b/f'guard_{name}.log')
  run(['/usr/bin/clang++-20',*flags,'-g','-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-sanitize-recover=all','-fPIC','-shared',str(HERE/'candidate.cpp'),'-o',str(b/'libpanel5_candidate_san.so')],b/'clang-sanitizer-build.log')
  for name in ['base','fusion']:
   run(['/usr/bin/clang++-20',*flags,'-g','-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-sanitize-recover=all',str(HERE/f'guard_{name}.cpp'),'-L'+str(b),'-lpanel5_candidate_san','-Wl,-rpath,$ORIGIN','-o',str(b/f'guard_{name}_san')],b/f'guard_{name}_san_build.log')
   run(['taskset','-c','18',str(b/f'guard_{name}_san')],b/f'guard_{name}_san.log')
  run(['objdump','-d','-M','intel','--no-show-raw-insn',str(b/'libpanel5_candidate.so')],b/'candidate.disassembly.txt');inspect(out)
  os.sched_setaffinity(0,{min(set(os.sched_getaffinity(0))-{18,38})});validate(out)
  for rep in range(1,4):run([sys.executable,str(HERE/'study.py'),'worker',str(out),str(rep)],out/f'repeat-{rep}.log')
  analyze(out);check_protected();save(out/'preservation.json',dict(passed=True,hashes=json.loads((HERE/'protected_before.json').read_text())))
  save(out/'complete.json',dict(passed=True,completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),new_operator='Conv+bias+SiLU',production_adoption=False))
 except BaseException as e:
  save(out/'failure.json',dict(error=repr(e),traceback=traceback.format_exc()));print(traceback.format_exc(),flush=True);raise
 finally:
  if (lock/'conv_silu_owner.json').exists():
   owner=json.loads((lock/'conv_silu_owner.json').read_text())
   if owner['pid']==os.getpid():(lock/'conv_silu_owner.json').unlink();lock.rmdir()
if __name__=='__main__':
 target()
 if len(sys.argv)>1 and sys.argv[1]=='worker':worker(Path(sys.argv[2]),int(sys.argv[3]))
 else:parent()
