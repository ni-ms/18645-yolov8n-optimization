"""ECE-only exact-winner load profile: frozen artifacts, fresh gates, serialized."""
from pathlib import Path
import datetime,json,os,shutil,subprocess,sys,traceback
from classify import classify
R=Path('/scratch/nmsharma/project2_1x1');H=Path(__file__).resolve().parent
assert os.uname().nodename.split('.')[0]=='ece006';os.sched_setaffinity(0,{0})
for name in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS']:os.environ[name]='1'
c=json.loads((H/'config.json').read_text());sys.path.insert(0,str(R/'diagnostics'/c['source_diagnostic']));import support as s
s.target_check();assert all(s.sha(H/n)==h for n,h in s.read(H/'manifest.json')['files'].items());old=R/'results/raw'/c['frozen_run'];cfg=s.read(old/'run_config.json');s.verify(cfg);assert (old/'complete.json').is_file() and s.sha(old/'build/libpanel5_candidate.so')==c['candidate_sha256']
out=R/'results/raw'/('winner-load-profile-v9-run-'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+str(os.getpid()));out.mkdir();print('ATTEMPT:',out,flush=True);lock=R/'build/suite.lock';lock.mkdir();s.save(lock/'profile_owner.json',{'pid':os.getpid(),'attempt':str(out)})
def run(args,log):
 with log.open('x') as f:p=subprocess.run(args,cwd=R,stdout=f,stderr=subprocess.STDOUT)
 assert p.returncode==0,(p.returncode,str(log))
try:
 shutil.copytree(H,out/'diagnostic_sources');s.save(out/'run_config.json',cfg);b=out/'build';b.mkdir()
 for n in ['identity.json','libpanel5_candidate.so','libpanel5_candidate_san.so','guard_candidate','guard_sanitized','candidate.disassembly.txt','native_loop_summary.json']:shutil.copy2(old/'build'/n,b/n)
 refold=R/'results/raw'/c['reference']['run'];assert s.sha(refold/'build/libpanel5_candidate.so')==c['reference']['sha256'];shutil.copy2(refold/'build/libpanel5_candidate.so',b/'libreference.so')
 ids=s.read(b/'identity.json');assert all(s.sha(b/n)==h for n,h in ids.items())
 for exe,log in [('guard_candidate','guard.log'),('guard_sanitized','sanitizers.log')]:run(['taskset','-c','18',str(b/exe)],b/log)
 run(['taskset','-c','18',str(R/'.venv-target/bin/python'),str(R/'diagnostics'/c['source_diagnostic']/'validate.py'),'--attempt',str(out)],b/'numerical-validation.log');assert s.read(out/'candidate_validation.json')['checks']==280
 print('GATES_PASS 24432each/3053shapes numerical280',flush=True)
 run([cfg['build']['compiler'],'--version'],b/'observer-compiler.txt');assert '8.5.0' in (b/'observer-compiler.txt').read_text()
 target_source=(R/'diagnostics'/c['source_diagnostic']/'candidate.cpp').read_text();observer_source=(R/'diagnostics/pipeline_weight_lookahead_v1/candidate.cpp').read_text();class_text=lambda t:t[t.index('struct P5Context {'):t.index('extern "C" int p5_validate_shape')];assert class_text(target_source)==class_text(observer_source)
 command=[cfg['build']['compiler'],*cfg['build']['flags'],'-fPIC','-shared','-fvisibility=hidden','-ffunction-sections','-fdata-sections',str(H/'bounds.cpp'),'-Wl,--gc-sections','-o',str(b/'bounds.so')];run(command,b/'observer-build.log');s.save(b/'observer-command.json',command)
 run([cfg['build']['compiler'],*cfg['build']['flags'],'-fPIC','-shared','-fvisibility=hidden','-ffunction-sections','-fdata-sections',str(H/'bounds_ref.cpp'),'-Wl,--gc-sections','-o',str(b/'bounds_ref.so')],b/'observer-ref-build.log')
 for nn in ['candidate.disassembly.txt','native_loop_summary.json']:shutil.copy2(refold/'build'/nn,b/('reference.'+nn))
 exports=subprocess.check_output(['nm','-D','--defined-only',str(b/'bounds.so')],text=True);(b/'observer-exports.txt').write_text(exports);assert [x.split()[-1] for x in exports.splitlines() if x.split()[-1].startswith('p5_')]==['p5_profile_ranges']
 run(['perf','--version'],out/'perf-version.txt');(out/'mem-loads-sysfs.txt').write_text(Path('/sys/bus/event_source/devices/cpu/events/mem-loads').read_text());assert 'event=0xcd,umask=0x1' in (out/'mem-loads-sysfs.txt').read_text();(out/'ldlat-format.txt').write_text(Path('/sys/bus/event_source/devices/cpu/format/ldlat').read_text());run(['perf','list','--details','mem_trans_retired.load_latency_gt_4'],out/'event-description.txt')
 all_records=[]
 for repeat in range(1,c['processes']+1):
  run([str(R/'.venv-target/bin/python'),'-u',str(H/'profile_worker.py'),str(out/f'repeat-{repeat}'),str(out)],out/f'worker-{repeat}.log');print('PROFILE_REPEAT_PASS',repeat,flush=True);all_records+=classify(out,out/f'repeat-{repeat}',c)
 assert len(all_records)==36;s.verify(cfg);assert all(s.sha(b/n)==h for n,h in ids.items());s.save(out/'complete.json',{'passed':True,'processes':3,'profile_passes':36,'samples':sum(x['samples'] for x in all_records),'candidate_unchanged':True,'scope':c['scope']});print('DONE:',out,flush=True)
except BaseException as e:s.save(out/'failure.json',{'error':str(e),'traceback':traceback.format_exc()});raise
finally:
 (lock/'profile_owner.json').unlink();lock.rmdir();s.archive_attempt(out)
