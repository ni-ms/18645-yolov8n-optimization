"""ECE-only matched native counter passes using benchmark buffers and one context."""
import ctypes as ct,json,os,sys,time
from pathlib import Path
H=Path(__file__).resolve().parent;R=H.parents[1]
def work(out,c,source):
 assert os.uname().nodename.split('.')[0]=='ece006';os.sched_setaffinity(0,{c['cpu']});sys.path.insert(0,str(R/'diagnostics'/c['source_diagnostic']));import support as s
 from candidate import Candidate
 from worker import Buffers
 sys.path.insert(0,str(R/'tools'));import numpy as np
 from common import load_case,ptr,errors
 cfg=s.read(source/'run_config.json');s.verify(cfg)
 api=ct.CDLL(str(source/'build/counters.so'));api.group_open.argtypes=[ct.c_ulonglong];api.group_open.restype=ct.c_void_p;api.group_begin.argtypes=[ct.c_void_p];api.group_end.argtypes=[ct.c_void_p,ct.POINTER(ct.c_ulonglong)];api.group_close.argtypes=[ct.c_void_p]
 api.group_info.argtypes=[ct.c_void_p,ct.POINTER(ct.c_ulonglong)];api.group_info.restype=ct.c_int
 library=source/'build/libpanel5_candidate.so';cand=Candidate(library,c['candidate_sha256']);spec=next(x for x in s.read(R/'data/cases/cases.json') if x['case_id']==c['case_id']);x,w,b,ref=load_case(spec)
 out.mkdir();buffers=Buffers(np,x,ref);h=cand.context(x,w,b);reference=Candidate(source/'build/libreference.so',c['reference']['sha256']);hr=reference.context(x,w,b);yy=buffers.output;yp=ptr(yy)
 s.save(out/'allocations.json',{'pid':os.getpid(),'reference_context':hex(hr),'reference_sha256':c['reference']['sha256'],'context':hex(h),'inputs':[s.address(buffers.inputs[i,0]) for i in range(2)],'output':s.address(yy),'candidate_sha256':c['candidate_sha256'],'variants_share_context':True})
 for slot in range(2):np.copyto(buffers.inputs[slot,0],x)
 iterations={};records=0
 try:
  with (out/'samples.jsonl').open('x',buffering=1) as log,(out/'quiet_windows.jsonl').open('x',buffering=1) as quiet,(out/'calibration.jsonl').open('x',buffering=1) as calibration:
   s.quiet([c['cpu'],c['sibling']],cfg,quiet)
   for slot in range(2):
    for v in c['variants']:
     xp=ptr(buffers.inputs[slot,0]);call=lambda:(reference.lib.p5_run(hr,xp,yp,1) if v['id']==2 else cand.lib.p5_run(h,xp,yp,v['id']));assert call()==0 and errors(yy,ref)['passed']
     for _ in range(5):call()
     n=1
     while True:
      start=time.perf_counter_ns()
      for _ in range(n):call()
      elapsed=time.perf_counter_ns()-start;s.emit(calibration,{'variant':v['id'],'slot':slot,'calls':n,'elapsed_ns':elapsed})
      if elapsed>=c['calibration_ns']:break
      n*=2
     iterations[v['id'],slot]=n
   for rnd in range(c['rounds']):
    s.quiet([c['cpu'],c['sibling']],cfg,quiet);seq=[(e,v,slot) for e in c['events'] for v in c['variants'] for slot in range(2)];shift=(rnd+int(out.name.split('-')[-1]))%len(seq);seq=seq[shift:]+seq[:shift]
    if rnd%2:seq.reverse()
    for event,v,slot in seq:
     fd=api.group_open(int(event['raw'],16));assert fd,'Counter unavailable: '+event['name'];xp=ptr(buffers.inputs[slot,0]);call=lambda:(reference.lib.p5_run(hr,xp,yp,1) if v['id']==2 else cand.lib.p5_run(h,xp,yp,v['id']));assert call()==0 and errors(yy,ref)['passed'];n=iterations[v['id'],slot]
     meta=(ct.c_ulonglong*13)();assert api.group_info(fd,meta)==0
     effective=list(meta);assert effective[:10]==[0,0,0,1,4,int(event['raw'],16),1,1,15,3] and len(set(effective[10:]))==3
     for attempt in range(4):
      counts=(ct.c_ulonglong*5)();cpu=time.thread_time_ns();begin=time.perf_counter_ns();assert api.group_begin(fd)==0
      for _ in range(n):call()
      assert api.group_end(fd,counts)==0;elapsed=time.perf_counter_ns()-begin;cpu=time.thread_time_ns()-cpu;enabled,running,cycles,instructions,value=list(counts);passed=errors(yy,ref)['passed'];accepted=elapsed>=c['minimum_batch_ns']
      row={'event':event['name'],'raw':event['raw'],'effective_group_configuration':effective,'variant':v['id'],'variant_name':v['name'],'slot':slot,'round':rnd,'duration_attempt':attempt,'calls':n,'elapsed_ns':elapsed,'thread_cpu_ns':cpu,'time_enabled':enabled,'time_running':running,'cycles':cycles,'instructions':instructions,'event_count':value,'accepted_duration':accepted,'passed':bool(passed),'possible_descheduling':cpu/elapsed<.98}
      s.emit(log,row);assert passed and enabled>0 and running/enabled>=.99 and cycles>0
      if accepted:break
      n*=2
     else:raise RuntimeError('Minimum duration not reached; retain all records')
     api.group_close(fd);records+=1
  assert records==len(c['events'])*len(c['variants'])*2*c['rounds'];s.save(out/'complete.json',{'passed':True,'records':records})
 finally:
  reference.lib.p5_destroy(hr);cand.lib.p5_destroy(h);yy=yp=xp=call=None;buffers.close()
 s.verify(cfg)
if __name__=='__main__':
 c=json.loads((H/'config.json').read_text());work(Path(sys.argv[1]),c,Path(sys.argv[2]))
