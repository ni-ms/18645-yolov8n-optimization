"""Exact-winner ECE bottleneck profile, fresh native gates, serialized and additive."""
import datetime,hashlib,json,os,shutil,subprocess,sys,time,traceback
from pathlib import Path
from classify import classify
R=Path('/scratch/nmsharma/project2_1x1');H=Path(__file__).resolve().parent
assert os.uname().sysname=='Linux' and os.uname().nodename.split('.')[0]=='ece006','ECE only'
c=json.loads((H/'config.json').read_text());best=R/'results/raw'/c['frozen_run'];assert (best/'complete.json').is_file()
sys.path.insert(0,str(R/'diagnostics/unroll_layout_v1'));import support as s
s.target_check();cfg=s.read(best/'run_config.json');s.verify(cfg)
assert s.sha(best/'build/libpanel5_candidate.so')==c['candidate_sha256']
out=R/'results/raw'/('primary-bottleneck-profile-v2-run-'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+str(os.getpid()));out.mkdir();print('ATTEMPT:',out,flush=True)
lock=R/'build/suite.lock';lock.mkdir();owner=lock/'profile_owner.json';s.save(owner,{'pid':os.getpid(),'attempt':str(out)})
def run(args,log):
 with log.open('x') as f:p=subprocess.run(args,cwd=R,stdout=f,stderr=subprocess.STDOUT)
 assert p.returncode==0,(args,p.returncode,str(log))
try:
 os.sched_setaffinity(0,{0});shutil.copytree(H,out/'diagnostic_sources');s.save(out/'run_config.json',cfg)
 build=out/'build';build.mkdir()
 for name in ['libpanel5_candidate.so','libpanel5_candidate_san.so','guard_candidate','guard_sanitized','identity.json']:shutil.copy2(best/'build'/name,build/name)
 ids=s.read(build/'identity.json');assert all(s.sha(build/n)==h for n,h in ids.items())
 for name,log in [('guard_candidate','guard.log'),('guard_sanitized','sanitizers.log')]:run(['taskset','-c','18',str(build/name)],build/log)
 run(['taskset','-c','18',str(R/'.venv-target/bin/python'),str(R/'diagnostics/unroll_layout_v1/validate.py'),'--attempt',str(out)],build/'numerical-validation.log')
 assert s.read(out/'candidate_validation.json')['checks']==560
 print('GATES_PASS optimized+sanitizer48848each, numerical560',flush=True)
 command=['/usr/bin/g++','-std=c++17','-O2',str(H/'driver.cpp'),'-ldl','-o',str(build/'profile_driver')];run(command,build/'driver-build.log');s.save(build/'driver-command.json',command)
 sys.path.insert(0,str(R/'tools'));import numpy as np
 from common import load_case
 case=next(x for x in s.read(R/'data/cases/cases.json') if x['case_id']==c['case_id']);x,w,b,ref=load_case(case)
 data=out/'data';data.mkdir()
 for name,array in [('input',x),('weights',w),('bias',b),('reference',ref)]:np.ascontiguousarray(array,dtype=np.float32).tofile(data/(name+'.bin'))
 s.save(out/'input_identity.json',{p.name:s.sha(p) for p in data.iterdir()})
 run(['perf','--version'],out/'perf-version.txt');run(['lscpu'],out/'cpu.txt')
 capabilities={};cap=out/'capabilities';cap.mkdir()
 for name,events in c['groups'].items():
  group='{'+','.join(e+':u' for e in ['cycles','instructions']+events)+'}'
  with (cap/(name+'.txt')).open('x') as f:p=subprocess.run(['perf','stat','-x,','-e',group,'/usr/bin/true'],stdout=f,stderr=subprocess.STDOUT)
  text=(cap/(name+'.txt')).read_text();capabilities[name]={'returncode':p.returncode,'unsupported':p.returncode!=0 or '<not supported>' in text or '<not counted>' in text,'events':events}
 s.save(out/'capabilities.json',capabilities)
 stats=out/'counter_batches';stats.mkdir();records=[]
 with (out/'quiet_windows.jsonl').open('x',buffering=1) as q:
  for rnd in range(c['rounds']):
   s.quiet([18,38],cfg,q);seq=[(name,slot) for name in c['groups'] for slot in range(2)];seq=seq[rnd:]+seq[:rnd]
   if rnd%2:seq.reverse()
   for name,slot in seq:
    stem=f'r{rnd}-{name}-slot{slot}';meta=stats/(stem+'.json');csv=stats/(stem+'.csv');stdout=stats/(stem+'.stdout.txt')
    if capabilities[name]['unsupported']:
     records.append({'round':rnd,'group':name,'slot':slot,'state':'unsupported retained; no target profile for this group'});continue
    group='{'+','.join(e+':u' for e in ['cycles','instructions']+c['groups'][name])+'}'
    args=['taskset','-c','18','perf','stat','--no-big-num','-x,','-o',str(csv),'-e',group,str(build/'profile_driver'),str(data),str(build/'libpanel5_candidate.so'),str(c['counter_calls']),str(slot),str(meta)]
    run(args,stdout);assert s.read(meta)['passed'];records.append({'round':rnd,'group':name,'slot':slot,'state':'recorded','metadata':str(meta.relative_to(out)),'counts':str(csv.relative_to(out))})
   print('COUNTER_ROUND_PASS',rnd,flush=True)
  s.save(out/'counter_inventory.json',records)
  sampling=out/'sampling';sampling.mkdir();sample_receipts=[]
  for event in c['sampling']:
   for slot in range(2):
    s.quiet([18,38],cfg,q);stem=event['name']+'-slot'+str(slot);native=sampling/(stem+'.perf.data');meta=sampling/(stem+'.json')
    args=['taskset','-c','18','perf','record','-e',event['event'],'-c',str(event['period']),'-o',str(native),'--',str(build/'profile_driver'),str(data),str(build/'libpanel5_candidate.so'),str(event['calls']),str(slot),str(meta)]
    with (sampling/(stem+'.record.log')).open('x') as f:p=subprocess.run(args,cwd=R,stdout=f,stderr=subprocess.STDOUT)
    receipt={'name':event['name'],'slot':slot,'returncode':p.returncode,'event':event['event'],'period':event['period']}
    if p.returncode==0:
     script=sampling/(stem+'.perf.script.txt')
     with script.open('x') as f:subprocess.run(['perf','script','-i',str(native),'-F','sym,symoff,dso'],check=True,stdout=f,stderr=subprocess.PIPE)
     summary=classify(best/'build/candidate.disassembly.txt',script,sampling/(stem+'.derived.json'));receipt.update(passed=True,samples=summary['samples'])
    else:receipt.update(passed=False,limits='Failed capability/attempt retained; no sampled attribution claim.')
    sample_receipts.append(receipt);print('SAMPLING_RECORDED',stem,p.returncode,flush=True)
 s.save(out/'sampling_receipts.json',sample_receipts);s.verify(cfg);assert all(s.sha(build/n)==h for n,h in ids.items()) and s.sha(best/'build/libpanel5_candidate.so')==c['candidate_sha256']
 s.save(out/'complete.json',{'passed':True,'counter_records':len(records),'successful_counter_records':sum(x['state']=='recorded' for x in records),'sampling':sample_receipts,'fresh_guard_calls_each':48848,'fresh_numerical_checks':560,'kernel_mutated':False,'performance_target_claim':False,'source_library_sha256':c['candidate_sha256'],'scope':'Separate bottleneck diagnostic. Model79 Broadwell E5v4, user-only events, quiet CPU18/sibling38, no forced attribution from sampling alone.'})
 print('PROFILE_COMPLETE',out,flush=True)
except BaseException as e:
 s.save(out/'failure.json',{'error':str(e),'traceback':traceback.format_exc()});raise
finally:
 owner.unlink();lock.rmdir();s.archive_attempt(out)
