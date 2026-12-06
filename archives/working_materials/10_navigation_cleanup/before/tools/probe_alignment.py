#!/usr/bin/env python3
"""ECE-only one-shape placement sensitivity probe; not a public speedup study."""
import argparse
import collections
import csv
import datetime
import json
import os
import statistics
import subprocess
import sys
import tarfile
import time
from pathlib import Path
from rerun_unstable import target_check, verify, sha, save, read, parse_cpus, quiet_window, usage_snapshot

ROOT=Path(__file__).resolve().parents[1]
CASE='s320-i001-n121'
NAMES=['direct_5x16','direct_6x16','direct_5x16_panel64']

def worker(out,repeat,config):
    os.sched_setaffinity(0,parse_cpus(os.environ['P2_WORKER_ALLOWED_CPUS']))
    cpu=int(os.environ['P2_CPU']);assert cpu in os.sched_getaffinity(0);os.sched_setaffinity(0,{cpu})
    import ctypes as ct
    import numpy as np
    from common import Lib,VARIANTS,load_case,ptr,errors
    from benchmark import calibrate,sample
    verify(config)
    out.mkdir(exist_ok=False)
    siblings=parse_cpus(Path(f'/sys/devices/system/cpu/cpu{cpu}/topology/thread_siblings_list').read_text())
    with (out/'quiet_windows.jsonl').open('x') as log:quiet_window(siblings,config,log)
    case=next(c for c in read(ROOT/'data/cases/cases.json') if c['case_id']==CASE)
    for name in ['input','weights','bias','conv_ref']:
        path=f'data/cases/{CASE}/{name}.npy';assert sha(ROOT/path)==config['input_hashes'][path]
    x,w,b,reference=load_case(case)
    # Each pair of views shares one backing allocation. Only one view's contents
    # are valid at a time; restore frozen values outside each timed batch.
    xb=np.empty(x.size+32,np.float32);yb=np.empty(reference.size+32,np.float32)
    xbase=((-int(xb.ctypes.data))%64)//4;ybase=((-int(yb.ctypes.data))%64)//4
    xv={off:xb[xbase+off//4:xbase+off//4+x.size].reshape(x.shape) for off in [0,16]}
    yv={off:yb[ybase+off//4:ybase+off//4+reference.size].reshape(reference.shape) for off in [0,16]}
    for off in [0,16]:assert int(xv[off].ctypes.data)%64==off and int(yv[off].ctypes.data)%64==off
    lib=Lib(ROOT/'build/libp2.so');l=lib.lib;ids={d['name']:d['id'] for d in VARIANTS}
    l.p2_cycles_open.restype=ct.c_int;l.p2_cycles_begin.argtypes=[ct.c_int];l.p2_cycles_end.argtypes=[ct.c_int,ct.POINTER(ct.c_ulonglong)];l.p2_cycles_close.argtypes=[ct.c_int]
    fd=l.p2_cycles_open();rows=[]
    try:
        with lib.context(x,w,b,direct_only=True) as ctx,(out/'samples.jsonl').open('x',buffering=1) as raw:
            meta={'case_id':CASE,'C':x.shape[1],'S':int(np.prod(x.shape[2:])),'O':w.shape[0],'repeat':repeat,'affinity':sorted(os.sched_getaffinity(0)),
                  'binary_sha256':sha(ROOT/'build/libp2.so'),'context_handle':hex(ctx.h),'same_context_for_all_conditions':True,
                  'input_backing_address':hex(int(xb.ctypes.data)),'output_backing_address':hex(int(yb.ctypes.data)),
                  'input_addresses':{off:hex(int(a.ctypes.data)) for off,a in xv.items()},'output_addresses':{off:hex(int(a.ctypes.data)) for off,a in yv.items()},
                  'scope':'Same input/output backing allocations and owned weight context; input/output shifted independently by 0/16 bytes. Frozen-value copy and warmups outside timing. Not a free alignment conversion at an unchanged public boundary.'}
            save(out/'environment.json',meta)
            funcs={};counts={};conditions=[(name,xi,yi) for name in NAMES for xi in [0,16] for yi in [0,16]]
            for name,xi,yi in conditions:
                np.copyto(xv[xi],x);xp,yp=ptr(xv[xi]),ptr(yv[yi]);v=ids[name]
                f=lambda xp=xp,yp=yp,v=v:l.p2_run(ctx.h,xp,yp,v)
                assert f()==0 and errors(yv[yi],reference)['passed']
                funcs[name,xi,yi]=f
                for _ in range(5):f()
                counts[name,xi,yi]=calibrate(f,.075)
            for batch in range(7):
                start=(batch+5*(repeat-1))%len(conditions)
                for key in conditions[start:]+conditions[:start]:
                    name,xi,yi=key;f=funcs[key]
                    np.copyto(xv[xi],x)
                    for _ in range(5):f()
                    for attempt in range(4):
                        before=usage_snapshot();n=counts[key];dt,cycles,ratio=sample(f,n,l,fd);after=usage_snapshot()
                        good=dt>=50e6
                        row={'variant':name,'input_offset':xi,'output_offset':yi,'repeat':repeat,'batch':batch,'attempt':attempt,'iterations':n,'elapsed_ns':dt,'ns_per_call':dt/n,
                             'user_core_cycles':cycles,'counter_running_ratio':ratio,'accepted_duration':good,**{k:after[k]-before[k] for k in before}}
                        raw.write(json.dumps(row)+'\n');rows.append(row)
                        if good:break
                        counts[key]=max(n+1,int(n*50e6/dt*1.25)+1)
                    else:raise RuntimeError('Minimum-duration failure; attempts retained.')
                    assert errors(yv[yi],reference)['passed'],key
            assert sum(r['accepted_duration'] for r in rows)==84
            save(out/'complete.json',{'passed':True,'accepted_rows':84,'all_condition_outputs_checked':True,'same_context_handle':hex(ctx.h),'packed_bytes':l.p2_packed_bytes(ctx.h)})
    finally:
        if fd>=0:l.p2_cycles_close(fd)

def parent(config):
    cpu=int(os.environ['P2_CPU']);allowed=set(os.sched_getaffinity(0));assert cpu in allowed
    siblings=parse_cpus(Path(f'/sys/devices/system/cpu/cpu{cpu}/topology/thread_siblings_list').read_text())
    observer=allowed-siblings;assert observer;os.sched_setaffinity(0,observer)
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ');out=ROOT/'results/raw'/f'alignment-probe-{stamp}-{os.getpid()}';out.mkdir(parents=True)
    lock=ROOT/'build/suite.lock';lock.mkdir()
    try:
        verify(config)
        assert config['binary_sha256']==sha(ROOT/'build/libp2.so')
        import shutil
        for name in ['tools/probe_alignment.py','tools/rerun_unstable.py','tools/common.py','tools/benchmark.py','configs/unstable_rerun.json']:
            target=out/'driver_sources'/name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/name,target)
        save(out/'protocol.json',{'parent_followup':'unstable-followup-20261029T073245Z-1651678','case_id':CASE,'processes':3,'batches':7,'minimum_batch_ms':50,'calibration_target_ms':75,'warmup_calls':5,'conditions':'input offset 0/16 x output offset 0/16','operations':NAMES,'original_results_replaced':False,'public_conversion_cost_claimed':False})
        for repeat in range(1,4):
            env=os.environ.copy();env['P2_WORKER_ALLOWED_CPUS']=','.join(map(str,sorted(allowed)))
            print('START alignment probe process',repeat,flush=True)
            with (out/f'repeat-{repeat}.log').open('x') as log:
                p=subprocess.Popen([sys.executable,'-u',__file__,'--worker','--out',str(out/f'repeat-{repeat}'),'--repeat',str(repeat)],env=env,stdout=log,stderr=subprocess.STDOUT,cwd=ROOT)
                try:rc=p.wait()
                except BaseException:
                    p.terminate()
                    try:p.wait(timeout=10)
                    except subprocess.TimeoutExpired:p.kill();p.wait()
                    raise
                if rc:raise RuntimeError(f'Worker failed; inspect {out}/repeat-{repeat}.log')
            verify(config)
        groups=collections.defaultdict(list)
        for repeat in range(1,4):
            assert read(out/f'repeat-{repeat}/complete.json')['passed']
            for text in (out/f'repeat-{repeat}/samples.jsonl').read_text().splitlines():
                r=json.loads(text)
                if r['accepted_duration']:groups[r['variant'],r['input_offset'],r['output_offset'],repeat].append(r['ns_per_call'])
        assert len(groups)==36 and all(len(xs)==7 for xs in groups.values())
        table=[]
        for name in NAMES:
            for xi in [0,16]:
                for yi in [0,16]:
                    med=[statistics.median(groups[name,xi,yi,i]) for i in range(1,4)]
                    table.append({'variant':name,'input_offset':xi,'output_offset':yi,'median_ns':statistics.median(med),'relative_process_range':(max(med)-min(med))/statistics.median(med),
                                  **{f'process_{i}_median_ns':v for i,v in enumerate(med,1)}})
        with (out/'performance.csv').open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(table[0]));w.writeheader();w.writerows(table)
        save(out/'complete.json',{'passed':True,'accepted_rows':252,'case_id':CASE,'binary_sha256':config['binary_sha256'],'scope':'Controlled placement sensitivity on one shape, not a global tile ranking or recurring-copy-free public speedup.'})
        package=ROOT/'results'/(out.name+'.tar.gz')
        with tarfile.open(package,'w:gz') as t:t.add(out,arcname=str(out.relative_to(ROOT)))
        digest=sha(package);package.with_suffix('.gz.sha256').write_text(digest+'  '+package.name+'\n')
        print('DONE:',package,'\nSHA256:',digest,flush=True)
    except BaseException as exc:
        save(out/'failure.json',{'passed':False,'error':str(exc)})
        print('FAILED. Keep:',out,file=sys.stderr,flush=True);raise
    finally:lock.rmdir()

def main():
    target_check()
    for n in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS']:os.environ[n]='1'
    os.environ.setdefault('P2_CPU','4');os.environ['PYTHONDONTWRITEBYTECODE']='1'
    parser=argparse.ArgumentParser();parser.add_argument('--worker',action='store_true');parser.add_argument('--out',type=Path);parser.add_argument('--repeat',type=int);a=parser.parse_args()
    config=read(ROOT/'configs/unstable_rerun.json')
    if a.worker:worker(a.out,a.repeat,config)
    else:parent(config)

if __name__=='__main__':main()
