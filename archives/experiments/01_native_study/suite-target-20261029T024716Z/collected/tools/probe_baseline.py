#!/usr/bin/env python3
"""Dedicated unmodified OpenCV workload for a target perf execution-path trace."""
import argparse,json,sys,time
import cv2
from common import *
p=argparse.ArgumentParser();p.add_argument('--seconds',type=float,default=2);p.add_argument('--out',required=True);a=p.parse_args()
cv2.setNumThreads(1);cv2.ocl.setUseOpenCL(False);c=representatives()[0];x,w,b,_=load_case(c);n=make_net(x,w,b)
for _ in range(5):n.setInput(x);n.forward()
start=time.perf_counter();count=0
while time.perf_counter()-start<a.seconds:n.setInput(x);n.forward();count+=1
binary=list(Path(cv2.__path__[0]).rglob('cv2*.so'));save(a.out,{'case':c['case_id'],'graph':n.dump(),'cv2_version':cv2.__version__,'build':cv2.getBuildInformation(),'binary_files':[{'path':str(f),'sha256':sha(f)} for f in binary],'calls':count,'elapsed_s':time.perf_counter()-start,'mapped_libraries':Path('/proc/self/maps').read_text() if Path('/proc/self/maps').exists() else None,'inner_function_identity':'requires perf trace interpretation, not established by this JSON'})
