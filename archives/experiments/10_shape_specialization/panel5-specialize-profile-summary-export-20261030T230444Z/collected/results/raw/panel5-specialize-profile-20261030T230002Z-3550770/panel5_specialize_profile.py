"""ECE-only post-study fixed-shape diagnostic, separate from replicated timing."""
from pathlib import Path
import ctypes as ct
import datetime
import hashlib
import json
import os
import subprocess
import sys
import time

ROOT=Path('/scratch/nmsharma/project2_1x1')
V2RUN='panel5-specialize-v1-run-20261030T223941Z-3534495-aab5c176'


def main():
    assert (ROOT/'results/raw'/V2RUN/'complete.json').exists(),'Complete the order timing study first'
    assert (ROOT/'results/panel5-specialize-v1-launch-log.zfi5qdsT.exit').read_text().strip()=='0','Wait for the controller and archive to finish'
    assert os.uname().sysname=='Linux' and os.uname().nodename.split('.')[0]=='ece006'
    sys.path.insert(0,str(ROOT/'diagnostics/panel5_specialize_v1'))
    import support as s
    s.target_check()
    config=s.read(ROOT/'diagnostics/panel5_specialize_v1/config.json')
    config['config_sha256']=s.sha(ROOT/'diagnostics/panel5_specialize_v1/config.json');s.verify(config)
    out=ROOT/'results/raw'/('panel5-specialize-profile-'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+str(os.getpid()))
    out.mkdir();print('PROFILE_ATTEMPT',out,flush=True)
    lock=ROOT/'build/suite.lock';lock.mkdir()
    owner=lock/'profile_owner.json';owner.write_text(json.dumps({'pid':os.getpid(),'attempt':str(out)}))
    try:
        os.sched_setaffinity(0,{18})
        counter_source=Path(__file__).parent/'panel5_specialize_profile_counters.cpp'
        (out/'profile_counters.cpp').write_bytes(counter_source.read_bytes())
        (out/Path(__file__).name).write_bytes(Path(__file__).read_bytes())
        command=['/usr/bin/g++','-std=c++17','-O2','-shared','-fPIC',str(counter_source),'-o',str(out/'counters.so')]
        with (out/'build.log').open('x') as log:subprocess.run(command,check=True,stdout=log,stderr=subprocess.STDOUT)
        (out/'command.json').write_text(json.dumps(command)+'\n')
        counter=ct.CDLL(str(out/'counters.so'));counter.profile_open.restype=ct.c_void_p
        counter.profile_begin.argtypes=[ct.c_void_p];counter.profile_end.argtypes=[ct.c_void_p,ct.POINTER(ct.c_ulonglong)];counter.profile_close.argtypes=[ct.c_void_p]
        fd=counter.profile_open();assert fd,'Profiling event group unavailable'
        sys.path.insert(0,str(ROOT/'tools'))
        import numpy as np
        from common import load_case,ptr,errors
        from candidate import Candidate
        from worker import Buffers
        library=ROOT/'results/raw'/V2RUN/'build/libpanel5_candidate.so'
        digest=s.read(ROOT/'results/raw'/V2RUN/'build/identity.json')['libpanel5_candidate.so']
        candidate=Candidate(library,digest)
        s.save(out/'binary_identity.json',{'library':str(library),'sha256':digest,'prior_native_complete':str(ROOT/'results/raw'/V2RUN/'complete.json')})
        cases={x['case_id']:x for x in s.read(ROOT/'data/cases/cases.json')}
        records=[];names={v['id']:v['name'] for v in config['variants']}
        with (out/'samples.jsonl').open('x',buffering=1) as raw,(out/'quiet_windows.jsonl').open('x',buffering=1) as quiet:
            for spec in config['cases']:
                s.quiet([18,38],config,quiet)
                x,w,b,ref=load_case(cases[spec['case_id']]);buffers=Buffers(np,x,ref);h=candidate.context(x,w,b)
                try:
                    for slot in range(2):np.copyto(buffers.inputs[slot,0],x)
                    yy=buffers.output;yp=ptr(yy)
                    for round in range(3):
                        seq=[(v,slot) for v in range(8) for slot in range(2)]
                        seq=seq[round:]+seq[:round]
                        if round%2:seq.reverse()
                        for v,slot in seq:
                            xx=buffers.inputs[slot,0];xp=ptr(xx)
                            def call():return candidate.lib.p5_run(h,xp,yp,v)
                            assert call()==0 and errors(yy,ref)['passed']
                            for _ in range(8):call()
                            start=time.perf_counter_ns();n=8
                            for _ in range(n):call()
                            ns=time.perf_counter_ns()-start;n=max(8,int(n*160_000_000/max(1,ns)))
                            values=(ct.c_ulonglong*7)();assert counter.profile_begin(fd)==0
                            start=time.perf_counter_ns()
                            for _ in range(n):call()
                            elapsed=time.perf_counter_ns()-start;assert counter.profile_end(fd,values)==0
                            enabled,running,*counts=list(values);assert running>0 and running/enabled>=.99,(enabled,running)
                            rec={'case_id':spec['case_id'],'C':spec['C'],'S':spec['S'],'O':spec['O'],'variant':names[v],'slot':slot,'round':round,'calls':n,'elapsed_ns':elapsed,'time_enabled':enabled,'time_running':running,'cycles':counts[0],'instructions':counts[1],'L1D_read_misses':counts[2],'LL_read_misses':counts[3],'LL_read_accesses':counts[4],'input':s.address(xx),'output':s.address(yy),'context':hex(h),'passed':bool(errors(yy,ref)['passed'])}
                            assert rec['passed'];raw.write(json.dumps(rec)+'\n');records.append(rec)
                finally:
                    xx=yy=xp=yp=None
                    candidate.lib.p5_destroy(h);buffers.close()
                print('PROFILE_CASE_DONE',spec['case_id'],flush=True)
        counter.profile_close(fd);s.verify(config)
        assert s.sha(library)==digest,'Validated candidate changed during profiling'
        s.save(out/'complete.json',{'passed':True,'rows':len(records),'validated_specialization_candidate_only':True,'scope':'One process; three rotating rounds, two aligned backings. Diagnostic counters, not replacement timings or a policy.'})
        print('PROFILE_DONE',out,flush=True)
    except BaseException as error:
        import traceback
        s.save(out/'failure.json',{'passed':False,'error':str(error),'traceback':traceback.format_exc()})
        raise
    finally:
        owner.unlink();lock.rmdir()
        s.archive_attempt(out)


if __name__=='__main__':main()
