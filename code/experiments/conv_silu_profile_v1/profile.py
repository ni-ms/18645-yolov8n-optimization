import sys,os,json,ctypes as ct,time,subprocess,datetime,hashlib,shutil,platform,traceback,importlib.util,math
from pathlib import Path
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1]
assert platform.node().split('.')[0]=='ece006'
spec=importlib.util.spec_from_file_location('fusion_study',ROOT/'diagnostics/conv_silu_v1/study.py');fusion=importlib.util.module_from_spec(spec);spec.loader.exec_module(fusion)
def save(p,v):
 with p.open('x') as f:json.dump(v,f,indent=2);f.write('\n')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def worker(out,rep):
 os.sched_setaffinity(0,{18});fusion.check_protected();plan=json.loads((HERE/'plan.json').read_text());old=ROOT/'results/raw'/plan['parent_run'];p,new,baseline,historical,imp=fusion.setup(out)
 np,load_case,ptr,oracle,errors,Lib,Candidate,sample,calibrate,support=imp
 api=ct.CDLL(str(ROOT/plan['counter_helper']));api.group_open.argtypes=[ct.c_ulonglong];api.group_open.restype=ct.c_void_p;api.group_info.argtypes=[ct.c_void_p,ct.POINTER(ct.c_ulonglong)];api.group_begin.argtypes=[ct.c_void_p];api.group_end.argtypes=[ct.c_void_p,ct.POINTER(ct.c_ulonglong)];api.group_close.argtypes=[ct.c_void_p]
 dest=out/f'repeat-{rep}';dest.mkdir();spec=next(c for c in json.loads((ROOT/'data/cases/cases.json').read_text()) if c['case_id']=='s640-i001-n074');x,w,b,cap=load_case(spec);ref=fusion.stable(np,cap);maps=[];inputs=[]
 for slot in range(2):m,a=fusion.aligned(np,x.shape);maps.append(m);np.copyto(a,x);inputs.append(a)
 m,y=fusion.aligned(np,cap.shape);maps.append(m);h=new.context(x,w,b);hb=baseline.context(x,w,b);fp=ct.cast(baseline.lib.p5_run,ct.c_void_p);yp=ptr(y)
 save(dest/'environment.json',{'pid':os.getpid(),'affinity':sorted(os.sched_getaffinity(0)),'kernel_sha256':sha(old/'build/libpanel5_candidate.so'),'counter_helper_sha256':sha(ROOT/plan['counter_helper']),'input_addresses':[int(a.ctypes.data) for a in inputs],'output_address':int(y.ctypes.data)})
 def callable(name,slot):
  xp=ptr(inputs[slot])
  if name=='exact91_separate':return lambda:new.lib.p6_frozen(fp,hb,xp,yp,1,y.size)
  mode={'cached_separate':1,'fused_m6':2,'fused_m5':3}[name];return lambda:new.lib.p6_run(h,xp,yp,mode)
 with (dest/'samples.jsonl').open('x',buffering=1) as log,(dest/'quiet.jsonl').open('x',buffering=1) as quiet:
  support.quiet([18,38],{'protocol':p['protocol']},quiet);iterations={}
  for name in plan['operations']:
   for slot in range(2):
    f=callable(name,slot);assert f()==0 and errors(y,ref)['passed'];iterations[name,slot]=calibrate(f,.075)
  for rnd in range(3):
   support.quiet([18,38],{'protocol':p['protocol']},quiet);seq=[(e,name,slot) for e in plan['events'] for name in plan['operations'] for slot in range(2)];k=(rnd+rep)%len(seq);seq=seq[k:]+seq[:k]
   if rnd%2:seq.reverse()
   for event,name,slot in seq:
    f=callable(name,slot);assert f()==0 and errors(y,ref)['passed'];fd=api.group_open(event['raw']);assert fd;meta=(ct.c_ulonglong*13)();assert api.group_info(fd,meta)==0;effective=list(meta);assert effective[:10]==[0,0,0,1,4,event['raw'],1,1,15,3] and len(set(effective[10:]))==3
    n=iterations[name,slot]
    for attempt in range(5):
     vals=(ct.c_ulonglong*5)();assert api.group_begin(fd)==0;t=time.perf_counter_ns();cpu=time.thread_time_ns()
     for _ in range(n):f()
     cpu=time.thread_time_ns()-cpu;elapsed=time.perf_counter_ns()-t;assert api.group_end(fd,vals)==0
     enabled,running,cycles,instructions,value=list(vals);err=errors(y,ref);accepted=elapsed>=50000000
     row={'repeat':rep,'round':rnd,'event':event['name'],'raw':event['raw'],'name':name,'slot':slot,'calls':n,'attempt':attempt,'elapsed_ns':elapsed,'thread_cpu_ns':cpu,'time_enabled':enabled,'time_running':running,'cycles':cycles,'instructions':instructions,'event_count':value,'effective':effective,'accepted':accepted,'output_passed':err['passed'],'descheduling':cpu/elapsed<.98};log.write(json.dumps(row)+'\n');assert err['passed'] and enabled>0 and running/enabled>=.99 and cycles>0 and instructions>0
     if accepted:break
     n=max(n+1,math.ceil(n*55000000/elapsed))
    else:raise RuntimeError('Short duration retries exhausted')
    api.group_close(fd)
   print('PROFILE',rep,'round',rnd+1,flush=True)
 baseline.lib.p5_destroy(hb);new.lib.p5_destroy(h);fusion.check_protected();save(dest/'complete.json',{'passed':True})
def parent():
 plan=json.loads((HERE/'plan.json').read_text());old=ROOT/'results/raw'/plan['parent_run'];assert sha(old/'build/libpanel5_candidate.so')==plan['kernel_sha256'] and sha(ROOT/plan['counter_helper'])==plan['counter_helper_sha256'];fusion.check_protected();assert json.loads((old/'complete.json').read_text())['passed']
 out=ROOT/'results/raw'/('conv-silu-profile-v1-run-'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+str(os.getpid()));out.mkdir();save(HERE/'latest_attempt.json',{'attempt':str(out)});print('ATTEMPT',out,flush=True);lock=ROOT/'build/suite.lock';lock.mkdir();save(lock/'fusion_profile_owner.json',{'pid':os.getpid(),'attempt':str(out)})
 try:
  shutil.copytree(HERE,out/'diagnostic_sources');(out/'build').mkdir();shutil.copy2(old/'build/identity.json',out/'build/identity.json');(out/'build/libpanel5_candidate.so').symlink_to(old/'build/libpanel5_candidate.so')
  for name in ['guard_base','guard_fusion','guard_base_san','guard_fusion_san']:
   with (out/(name+'.log')).open('x') as f:assert subprocess.call(['taskset','-c','18',str(old/'build'/name)],stdout=f,stderr=subprocess.STDOUT)==0
  os.sched_setaffinity(0,{0});fusion.validate(out);print('FRESH_GATES_PASS',flush=True)
  for rep in range(1,4):
   with (out/f'repeat-{rep}.log').open('x') as f:assert subprocess.call([sys.executable,'-u',str(HERE/'profile.py'),'worker',str(out),str(rep)],stdout=f,stderr=subprocess.STDOUT)==0
  fusion.check_protected();save(out/'preservation.json',{'passed':True,'kernel_sha256':sha(old/'build/libpanel5_candidate.so'),'counter_helper_sha256':sha(ROOT/plan['counter_helper'])});save(out/'complete.json',{'passed':True,'expected_records':432,'kernel_changed':False});print('COMPLETE',out,flush=True)
 except BaseException as e:save(out/'failure.json',{'error':repr(e),'traceback':traceback.format_exc()});raise
 finally:(lock/'fusion_profile_owner.json').unlink();lock.rmdir()
if len(sys.argv)>1:worker(Path(sys.argv[2]),int(sys.argv[3]))
else:parent()
