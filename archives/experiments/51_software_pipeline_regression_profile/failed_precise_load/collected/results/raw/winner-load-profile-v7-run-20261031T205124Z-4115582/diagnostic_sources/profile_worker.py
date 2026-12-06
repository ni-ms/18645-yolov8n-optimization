"""ECE-only benchmark-buffer PEBS sampling of unchanged winning native binary."""
from pathlib import Path
import ctypes as ct,hashlib,json,math,os,select,signal,subprocess,sys,time
H=Path(__file__).resolve().parent;R=H.parents[1]
def work(out,source,c):
 assert os.uname().nodename.split('.')[0]=='ece006';os.sched_setaffinity(0,{c['cpu']});sys.path.insert(0,str(R/'diagnostics'/c['source_diagnostic']));import support as s
 from candidate import Candidate
 from worker import Buffers
 sys.path.insert(0,str(R/'tools'));import numpy as np
 from common import load_case,ptr,errors
 cfg=s.read(source/'run_config.json');s.verify(cfg);out.mkdir()
 cand=Candidate(source/'build/libpanel5_candidate.so',c['candidate_sha256']);spec=next(x for x in s.read(R/'data/cases/cases.json') if x['case_id']==c['case_id']);x,w,b,ref=load_case(spec);buffers=Buffers(np,x,ref);h=cand.context(x,w,b);reference=Candidate(source/'build/libreference.so',c['reference']['sha256']);hr=reference.context(x,w,b);yy=buffers.output;yp=ptr(yy)
 # Observer loads only after the benchmark context/buffers are allocated.
 helper=ct.CDLL(str(source/'build/bounds.so'));helper.p5_profile_ranges.argtypes=[ct.c_void_p,ct.POINTER(ct.c_uint64),ct.c_size_t];helper.p5_profile_ranges.restype=ct.c_int;values=(ct.c_uint64*20)();assert helper.p5_profile_ranges(h,values,20)==20;assert list(values[:3])==[256,400,256]
 ranges=[{'name':'context_header','begin':int(h),'bytes':int(values[3])}]+[{'name':name,'begin':int(values[4+2*i]),'bytes':int(values[5+2*i])} for i,name in enumerate(c['range_names'])]
 def digest(addr,n):return hashlib.sha256(ct.string_at(addr,n)).hexdigest()
 expected={'owned_weights':w.tobytes(),'bias':b.tobytes(),'packed5_weights':w[:255].reshape(51,5,256).transpose(0,2,1).copy().tobytes(),'packed6_weights':w[:252].reshape(42,6,256).transpose(0,2,1).copy().tobytes()}
 proofs=[]
 for name,data in expected.items():
  rr=next(x for x in ranges if x['name']==name);assert rr['bytes']==len(data) and digest(rr['begin'],rr['bytes'])==hashlib.sha256(data).hexdigest();proofs.append({'name':name,'bytes':len(data),'sha256':digest(rr['begin'],rr['bytes'])})
 panel=next(x for x in ranges if x['name']=='scratch_slot0');scratch=next(x for x in ranges if x['name']=='scratch_allocation');assert panel['begin']%64==0 and scratch['begin']<=panel['begin'] and panel['begin']+panel['bytes']<=scratch['begin']+scratch['bytes'];assert sum(rr['bytes'] for rr in ranges if rr['name'] in ['packed5_weights','packed6_weights','packed8_weights'])==cand.lib.p5_packed_weight_bytes(h)
 for slot in range(2):
  xx=buffers.inputs[slot,0];np.copyto(xx,x);a=s.address(xx);assert a['mod64']==0;ranges.append({'name':'input'+str(slot),'begin':int(xx.ctypes.data),'bytes':int(xx.nbytes)})
 ranges.append({'name':'output','begin':int(yy.ctypes.data),'bytes':int(yy.nbytes)});assert int(yy.ctypes.data)%64==0
 refhelper=ct.CDLL(str(source/'build/bounds_ref.so'));refhelper.p5_profile_ranges.argtypes=helper.p5_profile_ranges.argtypes;refhelper.p5_profile_ranges.restype=ct.c_int;rv=(ct.c_uint64*20)();assert refhelper.p5_profile_ranges(hr,rv,20)==20
 refranges=[{'name':'context_header','begin':int(hr),'bytes':int(rv[3])}]+[{'name':name,'begin':int(rv[4+2*i]),'bytes':int(rv[5+2*i])} for i,name in enumerate(c['range_names'][:7]+['scratch_slot0'])]+[rr for rr in ranges if rr['name'].startswith('input') or rr['name']=='output']
 refproofs=[]
 for name,data in expected.items():
  rr=next(x for x in refranges if x['name']==name);assert rr['bytes']==len(data) and digest(rr['begin'],rr['bytes'])==hashlib.sha256(data).hexdigest();refproofs.append({'name':name,'sha256':digest(rr['begin'],rr['bytes'])})
 (out/'process_maps.txt').write_text(Path('/proc/self/maps').read_text());s.save(out/'allocations.json',{'pid':os.getpid(),'affinity':sorted(os.sched_getaffinity(0)),'reference_context':hex(hr),'reference_sha256':c['reference']['sha256'],'context':hex(h),'inputs':[s.address(buffers.inputs[i,0]) for i in range(2)],'output':s.address(yy),'ranges':ranges,'reference_ranges':refranges,'reference_range_value_proofs':refproofs,'reference_p5_run_address':int(ct.cast(reference.lib.p5_run,ct.c_void_p).value),'range_value_proofs':proofs,'candidate_sha256':c['candidate_sha256'],'variants':c['variants'],'p5_run_address':int(ct.cast(cand.lib.p5_run,ct.c_void_p).value),'same_context_and_buffers_all_passes':True})
 perf=None;records=[]
 try:
  with (out/'quiet_windows.jsonl').open('x',buffering=1) as quiet,(out/'calibration.jsonl').open('x',buffering=1) as cal:
   s.quiet([c['cpu'],c['sibling']],cfg,quiet);iterations={}
   for v in c['variants']:
    for slot in range(2):
     xp=ptr(buffers.inputs[slot,0]);call=lambda:(reference.lib.p5_run(hr,xp,yp,1) if v['id']==2 else cand.lib.p5_run(h,xp,yp,v['id']));assert call()==0 and errors(yy,ref)['passed'];n=1
     while True:
      begin=time.perf_counter_ns()
      for _ in range(n):assert call()==0
      elapsed=time.perf_counter_ns()-begin;s.emit(cal,{'slot':slot,'calls':n,'elapsed_ns':elapsed})
      if elapsed>=300000000:break
      n*=2
     iterations[v['id'],slot]=max(n,math.ceil(n*c['target_record_ns']/elapsed))
   seq=[(e,v,slot) for e in c['events'] for v in c['variants'] for slot in range(2)];rotation=int(out.name.split('-')[-1])%len(seq);seq=seq[rotation:]+seq[:rotation]
   if rotation%2:seq.reverse()
   for e,v,slot in seq:
    s.quiet([c['cpu'],c['sibling']],cfg,quiet);xp=ptr(buffers.inputs[slot,0]);call=lambda:(reference.lib.p5_run(hr,xp,yp,1) if v['id']==2 else cand.lib.p5_run(h,xp,yp,v['id']))
    for _ in range(20):assert call()==0
    assert errors(yy,ref)['passed'];stem=f"v{v['id']}-ldlat{e['ldlat']}-slot{slot}";native=out/(stem+'.perf.data');ctlr,ctlw=os.pipe();ackr,ackw=os.pipe()
    args=['taskset','-c','0','perf','record','--no-inherit','-t',str(os.getpid()),'-D','-1','--control',f'fd:{ctlr},{ackw}','-e',f"cpu/event=0xcd,umask=0x1,ldlat={e['ldlat']}/upp",'-c',str(e['period']),'-d','-W','--sample-cpu','-m','64','-o',str(native)]
    s.save(out/(stem+'.command.json'),args)
    with (out/(stem+'.record.log')).open('x') as log:
     perf=subprocess.Popen(args,stdout=log,stderr=subprocess.STDOUT,pass_fds=(ctlr,ackw));os.close(ctlr);os.close(ackw);acks=[]
     def control(command):
      os.write(ctlw,(command+'\n').encode());assert select.select([ackr],[],[],20)[0],('Missing perf control ack',command,perf.poll());answer=os.read(ackr,4096).decode();assert 'ack' in answer,('Perf control closed',perf.poll(),str(out/(stem+'.record.log')));acks.append({'command':command,'reply':answer})
     try:
      control('enable');cpu=time.thread_time_ns();begin=time.perf_counter_ns();n=iterations[v['id'],slot]
      for _ in range(n):assert call()==0
      elapsed=time.perf_counter_ns()-begin;cpu=time.thread_time_ns()-cpu;control('disable')
     finally:
      stop_sent=perf.poll() is None
      if stop_sent:perf.send_signal(signal.SIGINT)
      rc=perf.wait(timeout=30);os.close(ctlw);os.close(ackr)
    passed=errors(yy,ref)['passed'];row={'variant':v['id'],'variant_name':v['name'],'ldlat':e['ldlat'],'period':e['period'],'slot':slot,'calls':n,'elapsed_ns':elapsed,'thread_cpu_ns':cpu,'possible_descheduling':cpu/elapsed<.98,'passed':bool(passed),'perf_returncode':rc,'intentional_sigint_sent':stop_sent,'control_acks':acks};s.save(out/(stem+'.json'),row);records.append(row);assert (rc==0 or rc==-signal.SIGINT and stop_sent) and passed and elapsed>=c['minimum_record_ns'],row
    with (out/(stem+'.events.txt')).open('x') as f:subprocess.run(['perf','evlist','-v','-i',str(native)],stdout=f,stderr=subprocess.STDOUT,check=True)
    attrs=(out/(stem+'.events.txt')).read_text();assert 'precise_ip: 2' in attrs or 'precise_ip: 3' in attrs,attrs
    import re
    resolved=re.search(r'config1\s*}\s*:\s*0x([0-9a-f]+)',attrs);assert resolved and int(resolved[1],16)==e['ldlat'],attrs
    assert 'config: 0x1cd' in attrs,attrs
    dumpcmd=['perf','script','-D','-i',str(native)]
    dump=subprocess.run(dumpcmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,check=True)
    lost={name:len(re.findall(r'PERF_RECORD_'+name+r'\b',dump.stdout)) for name in ['LOST','LOST_SAMPLES','THROTTLE','UNTHROTTLE']}
    s.save(out/(stem+'.loss.json'),{'passed':not any(lost.values()),'record_type_counts':lost,'command':dumpcmd,'native_dump_sha256':hashlib.sha256(dump.stdout.encode()).hexdigest(),'dump_returned':False})
    assert not any(lost.values()),('Lost/throttled PEBS records',lost)
    for field in ['ip','addr','weight','data_src']:
     with (out/(stem+'.perf.script.'+field+'.txt')).open('x') as f,(out/(stem+'.decode-'+field+'.log')).open('x') as err:subprocess.run(['perf','script','-i',str(native),'-F',field],stdout=f,stderr=err,check=True)
    print('LOAD_PASS',stem,flush=True)
  s.save(out/'complete.json',{'passed':True,'records':len(records),'candidate_unchanged':True});s.verify(cfg)
 finally:
  if perf is not None and perf.poll() is None:perf.send_signal(signal.SIGINT);perf.wait(timeout=30)
  reference.lib.p5_destroy(hr);cand.lib.p5_destroy(h);yy=yp=xp=call=xx=None;buffers.close()
if __name__=='__main__':work(Path(sys.argv[1]),Path(sys.argv[2]),json.loads((H/'config.json').read_text()))
