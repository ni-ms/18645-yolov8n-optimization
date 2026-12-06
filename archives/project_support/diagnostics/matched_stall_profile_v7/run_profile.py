"""ECE-only fresh gates then serialized matched counter profile; frozen kernel unchanged."""
import datetime,hashlib,json,os,re,shutil,subprocess,sys,traceback
from pathlib import Path
R=Path('/scratch/nmsharma/project2_1x1');H=Path(__file__).resolve().parent
assert os.uname().nodename.split('.')[0]=='ece006'
c=json.loads((H/'config.json').read_text());sys.path.insert(0,str(R/'diagnostics'/c['source_diagnostic']));import support as s
s.target_check();assert all(s.sha(H/n)==h for n,h in s.read(H/'manifest.json')['files'].items());old=R/'results/raw'/c['frozen_run'];cfg=s.read(old/'run_config.json');s.verify(cfg);assert (old/'complete.json').is_file() and s.sha(old/'build/libpanel5_candidate.so')==c['candidate_sha256']
out=R/'results/raw'/('matched-stall-profile-v7-run-'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+str(os.getpid()));out.mkdir();print('ATTEMPT:',out,flush=True);lock=R/'build/suite.lock';lock.mkdir();s.save(lock/'profile_owner.json',{'pid':os.getpid(),'attempt':str(out)})
def run(args,log):
 with log.open('x') as f:p=subprocess.run(args,cwd=R,stdout=f,stderr=subprocess.STDOUT)
 assert p.returncode==0,(args,p.returncode,str(log))
try:
 os.sched_setaffinity(0,{0});shutil.copytree(H,out/'diagnostic_sources');s.save(out/'run_config.json',cfg);b=out/'build';b.mkdir()
 for n in ['identity.json','libpanel5_candidate.so','libpanel5_candidate_san.so','guard_candidate','guard_sanitized']:shutil.copy2(old/'build'/n,b/n)
 refold=R/'results/raw'/c['reference']['run'];assert s.sha(refold/'build/libpanel5_candidate.so')==c['reference']['sha256'];shutil.copy2(refold/'build/libpanel5_candidate.so',b/'libreference.so')
 ids=s.read(b/'identity.json');assert all(s.sha(b/n)==h for n,h in ids.items())
 for exe,log in [('guard_candidate','guard.log'),('guard_sanitized','sanitizers.log')]:run(['taskset','-c','18',str(b/exe)],b/log)
 run(['taskset','-c','18',str(R/'.venv-target/bin/python'),str(R/'diagnostics'/c['source_diagnostic']/'validate.py'),'--attempt',str(out)],b/'numerical-validation.log');assert s.read(out/'candidate_validation.json')['checks']==280
 print('GATES_PASS',cfg['build']['guard_expected_calls'],'each/3053shapes, numerical280',flush=True)
 run(['/usr/bin/g++','-std=c++17','-O2','-shared','-fPIC',str(H/'counters.cpp'),'-o',str(b/'counters.so')],b/'counter-build.log')
 resolved=[]
 for event in c['events']:
  data=subprocess.check_output(['perf','list','--details',event['name']],text=True);(out/(event['name']+'.txt')).write_text(data);m=re.search(r'cpu/([^/]+)/',data);assert m,event
  fields=dict(re.findall(r'(event|umask|cmask|edge|inv|any)=(0x[0-9a-f]+|\d+)',m[1]));raw=int(fields['event'],0)|(int(fields['umask'],0)<<8)|(int(fields.get('cmask','0'),0)<<24)|(int(fields.get('edge','0'),0)<<18)|(int(fields.get('inv','0'),0)<<23)|(int(fields.get('any','0'),0)<<21);assert raw==int(event['raw'],16),(event,fields,hex(raw));resolved.append(event|{'kernel_encoding_verified':True})
 s.save(out/'event_encodings.json',resolved)
 for repeat in range(1,c['processes']+1):
  run([str(R/'.venv-target/bin/python'),'-u',str(H/'profile_worker.py'),str(out/f'repeat-{repeat}'),str(out)],out/f'worker-{repeat}.log');print('PROFILE_REPEAT_PASS',repeat,flush=True)
 s.verify(cfg);assert all(s.sha(b/n)==h for n,h in ids.items()) and s.sha(old/'build/libpanel5_candidate.so')==c['candidate_sha256'];s.save(out/'complete.json',{'passed':True,'processes':c['processes'],'accepted_records':c['processes']*c['rounds']*2*len(c['variants'])*len(c['events']),'kernel_changed':False,'scope':c['scope']});print('DONE:',out,flush=True)
except BaseException as e:s.save(out/'failure.json',{'error':str(e),'traceback':traceback.format_exc()});raise
finally:
 (lock/'profile_owner.json').unlink();lock.rmdir();s.archive_attempt(out)
