#!/usr/bin/env python3
"""Call the exact exported tile functions audited in assembly, bypassing the driver."""
import argparse,ctypes as ct,platform,time
from common import *
from benchmark import calibrate,sample
p=argparse.ArgumentParser();p.add_argument('--lib',default='build/libp2.so');p.add_argument('--out',required=True);p.add_argument('--check-only',action='store_true');a=p.parse_args()
lib=Lib(ROOT/a.lib);l=lib.lib
l.p2_cycles_open.restype=ct.c_int;l.p2_cycles_begin.argtypes=[ct.c_int];l.p2_cycles_end.argtypes=[ct.c_int,ct.POINTER(ct.c_ulonglong)];l.p2_cycles_close.argtypes=[ct.c_int]
fd=l.p2_cycles_open() if not a.check_only else -1
rng=np.random.default_rng(31415);seen=set();records=[]
for d in VARIANTS:
 if d['kind'] not in ('direct','packed'):continue
 packed=d['kind']=='packed';function='packed_'+str(d['P']) if packed else d['function']
 if function in seen:continue
 seen.add(function);M,N=(8,d['P']) if packed else (d['M'],d['N']);fn=getattr(l,function);fn.argtypes=[F32P,F32P,F32P,F32P,ct.c_int,ct.c_int];fn.restype=None
 for C in [1,2,3,16,64,256]:
  x=rng.uniform(-1,1,(1,C,1,N)).astype('float32');w=rng.uniform(-1,1,(M,C,1,1)).astype('float32');b=rng.uniform(-1,1,M).astype('float32');y=np.empty((M,N),np.float32);xx,ww,bb,yy=ptr(x),ptr(w),ptr(b),ptr(y)
  if packed:
   xp=np.ascontiguousarray(x.reshape(C,N).T);wp=np.ascontiguousarray(w.reshape(M,C).T);yp=np.empty((N,M),np.float32)
   xx,ww,yy=ptr(xp),ptr(wp),ptr(yp)
  stride=M if packed else N
  f=lambda:fn(xx,ww,bb,yy,C,stride)
  f();actual=yp.T if packed else y;error=errors(actual,oracle(x,w,b));assert error['passed'],(d,error)
  if a.check_only:records.append({'function':function,'C':C,'M':M,'N':N,**error});continue
  iterations=calibrate(f,.01)
  for batch in range(7):
   ns,cycles,ratio=sample(f,iterations,l,fd);records.append({'function':function,'C':C,'M':M,'N':N,'batch':batch,'iterations':iterations,'elapsed_ns':ns,'user_core_cycles':cycles,'counter_running_ratio':ratio,'useful_flops_per_call':2*M*N*C,'data_bytes':4*(C*N+M*C+M*N+M),'fits_32KiB_capacity':4*(C*N+M*C+M*N+M)<=32768,'boundary':'one exported tile call; bias init/reduction/store and ctypes overhead included','source_function':function})
if fd>=0:l.p2_cycles_close(fd)
save(ROOT/a.out,{'check_only':a.check_only,'passed':True,'lib_sha256':sha(lib.path),'function_count':len(seen),'records':records,'memory_safety_proven':False,'scope':'full tile arithmetic/indexing checks or target-only instruction-model timings'})
print('Tile diagnostics passed:',len(seen),'functions',len(records),'records')
