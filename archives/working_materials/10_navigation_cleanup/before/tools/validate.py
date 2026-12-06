#!/usr/bin/env python3
import argparse,itertools,json,platform,time
import numpy as np
from common import *
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--lib',default='build/libp2.so');ap.add_argument('--out',default='results/raw/validation_native.json');ap.add_argument('--real-variants',default=','.join(str(i) for i in range(len(VARIANTS))));ap.add_argument('--limit-real',type=int,default=0);a=ap.parse_args()
 lib=Lib(ROOT/a.lib);rng=np.random.default_rng(1729);records=[];start=time.time()
 import cv2
 assert cv2.__version__=='4.12.0';cv2.setNumThreads(1);cv2.ocl.setUseOpenCL(False)
 def record(case,v,y,ref,kind):
  e=errors(y.reshape(ref.shape),ref);row={'case':case,'variant':NAMES[v] if v>=0 else 'opencv_4.12','reference':kind,**e};records.append(row)
  if not e['passed']:raise AssertionError(row)
 try:
  shapes=[(C,S,O) for C,S,O in itertools.product([1,3,16,17],[1,7,8,15,16,17,23,24,25],[1,3,4,5,6,7,8,9,13])]
  # 324 shape triples, both bias modes, every implementation, repeated calls.
  for idx,(C,S,O) in enumerate(shapes):
   for bias in [False,True]:
    xb=np.zeros(C*S+2,dtype='float32');x=xb[1:-1].reshape(1,C,1,S);x[:]=rng.uniform(-1,1,x.shape)
    w=rng.uniform(-1,1,(O,C,1,1)).astype('float32');b=rng.uniform(-1,1,O).astype('float32') if bias else None
    with lib.context(x,w,b) as ctx:
     # Context owns original weights and bias independently of these caller buffers.
     ww=w.copy();bb=b.copy() if b is not None else None;w.fill(999)
     if b is not None:b.fill(999)
     for rep in [0,1]:
      if rep:x[:]=rng.uniform(-1,1,x.shape)
      ref=oracle(x,ww,bb)
      for v in range(len(VARIANTS)):
       yb=np.full(O*S+2,123456,dtype='float32');y=yb[1:-1].reshape(O,S);ctx.run(x,y,v)
       assert yb[0]==123456 and yb[-1]==123456;record(f'synthetic-{C}-{S}-{O}-bias{bias}-rep{rep}',v,y,ref,'FP64')
     assert lib.lib.p2_run(ctx.h,ptr(x),ptr(x),3)==-1
     assert lib.lib.p2_run(ctx.h,ptr(x),ptr(y),len(VARIANTS))==-1
  assert not lib.lib.p2_create(0,1,1,ptr(np.zeros(1,np.float32)),None)
  assert not lib.lib.p2_create(1,-1,1,ptr(np.zeros(1,np.float32)),None)
  assert not lib.lib.p2_create(1,1,1,None,None)
  print('Synthetic checks passed:',len(records),flush=True)
  cs=cases();cs=cs[:a.limit_real] if a.limit_real else cs
  variants=list(map(int,a.real_variants.split(',')))
  for i,c in enumerate(cs):
   x,w,b,stored=load_case(c);ref=oracle(x,w,b);net=make_net(x,w,b);net.setInput(x);current=net.forward()
   record(c['case_id'],-1,current,ref,'FP64');record(c['case_id'],-1,current,stored,'captured OpenCV')
   with lib.context(x,w,b) as ctx:
    for v in variants:
     y=np.empty_like(stored);ctx.run(x,y,v);record(c['case_id'],v,y,ref,'FP64');record(c['case_id'],v,y,stored,'captured OpenCV')
   if (i+1)%25==0:print('Real cases',i+1,'/',len(cs),flush=True)
  summary={'passed':True,'platform':platform.platform(),'lib_sha256':sha(lib.path),'elapsed_s':time.time()-start,'synthetic_shapes':len(shapes),'synthetic_bias_modes':2,'repeated_calls':2,'real_cases':len(cs),'real_variants':variants,'checks':len(records),'worst_max_abs':max(r['max_abs'] for r in records),'worst_scaled_error':max(r['max_scaled_error'] for r in records),'native_target_validated':True,'atol':ATOL,'rtol':RTOL}
 except Exception as exc:
  summary={'passed':False,'error':str(exc),'elapsed_s':time.time()-start,'checks':len(records)}
  save(ROOT/a.out,{'summary':summary,'records':records});raise
 save(ROOT/a.out,{'summary':summary,'records':records});print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
