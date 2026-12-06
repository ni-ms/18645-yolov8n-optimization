#!/usr/bin/env python3
"""Target timings only. Requires native Broadwell. Never appends runs."""
import argparse,datetime,os,platform,subprocess,sys,time,ctypes as ct
from collections import OrderedDict
import numpy as np
from common import *

def environment(lib):
 import cv2
 mapped={line.split(maxsplit=5)[5] for line in Path('/proc/self/maps').read_text().splitlines() if len(line.split(maxsplit=5))==6}
 baseline={p:sha(p) for p in sorted(mapped) if Path(p).is_file() and (Path(p).name.startswith('libopencv_') or Path(p).name.startswith('cv2')) and '.so' in Path(p).name}
 if os.environ.get('P2_BASELINE_CONFIGURATION')=='verified-source-matched-compiler':
  dnn=[p for p in baseline if Path(p).name.startswith('libopencv_dnn.so')]
  assert dnn and all(str(ROOT/'build/opencv-reference/install')+'/' in p for p in dnn),'Wrong loaded source baseline'
 return {'baseline_configuration':os.environ.get('P2_BASELINE_CONFIGURATION','unspecified'),'baseline_loaded_libraries':baseline,'host':platform.node(),'platform':platform.platform(),'cpuinfo':Path('/proc/cpuinfo').read_text(),'lscpu':subprocess.getoutput('lscpu'),'affinity':sorted(os.sched_getaffinity(0)),'loadavg':os.getloadavg(),'python':sys.version,'numpy':np.__version__,'opencv':cv2.__version__,'opencv_build':cv2.getBuildInformation(),'lib_sha256':sha(lib.path),'compiler':(ROOT/'build/compiler.txt').read_text(),'build_command':(ROOT/'build/command.txt').read_text(),'source_hashes':{str(p.relative_to(ROOT)):sha(p) for g in ['src/*','include/*','tools/*.py','tools/*.sh','configs/*.json','data/cases/cases.json'] for p in ROOT.glob(g) if p.is_file()},'clock':'perf_counter_ns elapsed nanoseconds','core_cycle_counter':None,'frequency_measurement':None,'hardware_cycle_scope':'PERF_COUNT_HW_CPU_CYCLES for calling thread, user mode only; no TSC conversion','nominal_GHz':2.4,'max_turbo_GHz':3.4,'cache_policy':'warm repeated calls, no flush','threads':1,'timing_boundary':'Python call through return; preallocated candidate output and scratch; public packed includes input+output conversion; OpenCV setInput+forward'}
def calibrate(f,seconds):
 n=1
 while True:
  t=time.perf_counter_ns()
  for _ in range(n):f()
  dt=time.perf_counter_ns()-t
  if dt>=seconds*1e9:return n
  n=max(n+1,min(n*10,int(n*seconds*1e9/max(1,dt)*1.1)))
def sample(f,n,lib,fd):
 counters=(ct.c_ulonglong*3)();before=(ct.c_ulonglong*3)()
 # RESET clears the event count but not cumulative enabled/running times.
 # Read the disabled event first, outside the timing interval, to form deltas.
 active=fd>=0 and lib.p2_cycles_end(fd,before)==0 and lib.p2_cycles_begin(fd)==0
 t=time.perf_counter_ns()
 for _ in range(n):f()
 dt=time.perf_counter_ns()-t
 valid=active and lib.p2_cycles_end(fd,counters)==0
 enabled=counters[1]-before[1] if valid else 0
 running=counters[2]-before[2] if valid else 0
 ratio=running/enabled if enabled>0 and running>=0 else 0
 return dt,int(counters[0]) if valid and ratio>=.99 else None,ratio

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--out',required=True);ap.add_argument('--seconds',type=float,default=.02);ap.add_argument('--batches',type=int,default=7);ap.add_argument('--diagnostic-only',action='store_true');a=ap.parse_args()
 out=ROOT/a.out;out.mkdir(parents=True,exist_ok=False)
 if platform.system()!='Linux' or platform.machine()!='x86_64':raise RuntimeError('Target Linux x86_64 required.')
 cpu=Path('/proc/cpuinfo').read_text()
 if 'E5-2640 v4' not in cpu or 'avx2' not in cpu or ' fma ' not in cpu:raise RuntimeError('Declared Broadwell target/ISA mismatch. Re-derive model for another CPU.')
 if len(os.sched_getaffinity(0))!=1:raise RuntimeError('Pin exactly one physical core using taskset.')
 import cv2
 assert cv2.__version__=='4.12.0';cv2.setNumThreads(1);cv2.ocl.setUseOpenCL(False)
 lib=Lib(ROOT/'build/libp2.so');assert lib.lib.p2_has_avx2_fma()
 validation=json.loads((ROOT/'results/raw/validation_native.json').read_text())['summary']
 assert validation['passed'] and validation['lib_sha256']==sha(lib.path) and validation['real_cases']==500
 meta=environment(lib);meta['protocol']={'batches':a.batches,'minimum_batch_seconds':a.seconds,'warmup_calls':5,'independent_processes_planned':3}
 l=lib.lib;l.p2_cycles_open.restype=ct.c_int;l.p2_cycles_begin.argtypes=[ct.c_int];l.p2_cycles_end.argtypes=[ct.c_int,ct.POINTER(ct.c_ulonglong)];l.p2_cycles_close.argtypes=[ct.c_int]
 fd=l.p2_cycles_open();meta['core_cycle_counter']='perf_event_open user-mode hardware cycles' if fd>=0 else None;meta['hardware_cycle_counter_status']='available' if fd>=0 else 'unavailable errno '+str(-fd)
 save(out/'environment.json',meta)
 raw=open(out/'samples.jsonl','x',buffering=1)
 cs=representatives()
 if a.diagnostic_only:cs=[{'case_id':'diagnostic-C64-S16-O16','shape_id':'1x64x1x16x16','input_shape':[1,64,1,16],'weight_shape':[16,64,1,1]}]
 for ci,c in enumerate(cs):
  if a.diagnostic_only:
   rng=np.random.default_rng(2718);x=rng.uniform(-1,1,(1,64,1,16)).astype('float32');w=rng.uniform(-1,1,(16,64,1,1)).astype('float32');b=rng.uniform(-1,1,16).astype('float32');stored=oracle(x,w,b).astype('float32').reshape(1,16,1,16)
  else:x,w,b,stored=load_case(c)
  C=x.shape[1];S=int(np.prod(x.shape[2:]));O=w.shape[0];Op=(O+7)//8*8;y=np.empty_like(stored);yp=ptr(y);xp=ptr(x)
  prep_start=time.perf_counter_ns()
  prepared=lib.context(x,w,b)
  prep_ns=time.perf_counter_ns()-prep_start
  save(out/(c['case_id']+'-weight-preparation.json'),{'context_constructor_ns_single_observation':prep_ns,'scope':'immutable weight copies/packing and scratch allocation together, not recurring latency'})
  with prepared as ctx, lib.context(x,w,b,direct_only=True) as direct_ctx:
   funcs=OrderedDict((NAMES[v],lambda v=v:lib.lib.p2_run(direct_ctx.h if VARIANTS[v]['kind']!='packed' else ctx.h,xp,yp,v)) for v in range(len(VARIANTS)))
   for name,f in funcs.items():assert f()==0;assert errors(y,stored)['passed'],(c,name)
   net=make_net(x,w,b)
   def opencv():net.setInput(x);return net.forward()
   assert errors(opencv(),stored)['passed'];funcs['opencv_4.12']=opencv
   save(out/(c['case_id']+'-opencv-graph.json'),{'dump':net.dump(),'backend':'DNN_BACKEND_OPENCV','target':'DNN_TARGET_CPU','fusion':False,'winograd':False})
   # Prepared packed diagnostics do not convert during timed calls.
   lib.lib.p2_prepare(ctx.h,xp)
   for v in [6,7]:funcs[NAMES[v]+'_prepared']=lambda v=v:lib.lib.p2_compute(ctx.h,v)
   funcs['input_pack_only']=lambda:lib.lib.p2_prepare(ctx.h,xp)
   funcs['output_unpack_only']=lambda:lib.lib.p2_finish(ctx.h,yp)
   for name,f in funcs.items():
    for _ in range(5):f()
   ns={name:calibrate(f,a.seconds) for name,f in funcs.items()}
   order=list(funcs)
   for batch in range(a.batches):
    offset=(batch+ci)%len(order)
    for name in order[offset:]+order[:offset]:
     dt,cycles,ratio=sample(funcs[name],ns[name],l,fd);padded=2*Op*C*S if name.startswith('packed') else 2*O*C*S
     raw.write(json.dumps({'case_id':c['case_id'],'shape_id':c['shape_id'],'C':C,'S':S,'O':O,'variant':name,'boundary':'conversion' if name.endswith('_only') else ('prepared' if name.endswith('_prepared') else 'public'),'batch':batch,'iterations':ns[name],'elapsed_ns':dt,'ns_per_call':dt/ns[name],'useful_flops':0 if name.endswith('_only') else 2*O*C*S,'arithmetic_flops_executed_model':0 if name.endswith('_only') else padded,'bias_and_activation_flops_counted':False,'core_cycles_user':cycles,'counter_running_ratio':ratio,'useful_flops_per_user_core_cycle':2*O*C*S*ns[name]/cycles if cycles and not name.endswith('_only') else None})+'\n')
  print(c['case_id'],len(funcs),'variants',flush=True)
 raw.close()
 if fd>=0:l.p2_cycles_close(fd)
 save(out/'complete.json',{'complete':True,'cases':len(cs),'variants':len(funcs),'batches':a.batches})
if __name__=='__main__':main()
