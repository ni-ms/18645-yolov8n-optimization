#!/usr/bin/env python3
"""Executable witnesses for the direct-layout proof, not a speed comparison."""
import argparse,time
from common import *
def main():
 p=argparse.ArgumentParser();p.add_argument('--lib',default='build/libp2.so');p.add_argument('--out',default='results/raw/layout_proof_native.json');p.add_argument('--limit',type=int,default=0);a=p.parse_args()
 lib=Lib(ROOT/a.lib);start=time.perf_counter();rs=[];direct=[d['id'] for d in VARIANTS if d['kind']=='direct' and not d.get('pressure_control')]
 cs=cases();cs=cs[:a.limit] if a.limit else cs
 for c in cs:
  x,w,b,reference=load_case(c);y=np.empty_like(reference)
  with lib.context(x,w,b,direct_only=True) as ctx:
   assert lib.lib.p2_packed_bytes(ctx.h)==0
   for v in direct:
    ctx.run(x,y,v);e=errors(y,reference);assert e['passed'],(c['case_id'],NAMES[v],e)
    rs.append({'case':c['case_id'],'variant':NAMES[v],**e})
   assert all(lib.lib.p2_layout_calls(ctx.h,i)==0 for i in range(3))
   assert lib.lib.p2_run(ctx.h,ptr(x),ptr(y),6)==-1
  # Independently verify the flat address equivalence and inverse packing.
  C=x.shape[1];H,W=x.shape[2:];S=H*W
  for k,h,j in [(0,0,0),(C-1,H-1,W-1),(C//2,H//2,W//2)]:assert ((k*H+h)*W+j)==k*S+(h*W+j)
  packed=x.reshape(C,S).T.copy();assert np.array_equal(packed.T.reshape(x.shape),x)
 save(ROOT/a.out,{'summary':{'passed':True,'cases':len(cs),'checks':len(rs),'packed_tensor_bytes_per_direct_context':0,'direct_conversion_invocations':0,'lib_sha256':sha(lib.path),'elapsed_s':time.perf_counter()-start,'conclusion':'Direct computation is feasible and correct with zero packed tensor storage; no speed ranking follows.'},'records':rs})
 print('Layout proof witnesses passed:',len(cs),'captured cases',len(rs),'comparisons',flush=True)
if __name__=='__main__':main()
