#!/usr/bin/env python3
"""ECE-only study: identified binaries, complete logs, durations and result archive."""
import datetime,json,os,platform,shutil,subprocess,sys,time,tarfile,hashlib
from pathlib import Path
R=Path(__file__).resolve().parents[1]
def main():
 os.chdir(R)
 if platform.system()!='Linux' or platform.machine()!='x86_64':raise RuntimeError('ECE Linux x86_64 is required.')
 cpu=Path('/proc/cpuinfo').read_text()
 if 'E5-2640 v4' not in cpu or ' avx2 ' not in cpu or ' fma ' not in cpu:raise RuntimeError('The declared Broadwell CPU and ISA are required.')
 cpu_id=int(os.environ.get('P2_CPU','0'))
 if cpu_id not in os.sched_getaffinity(0):raise RuntimeError('Requested CPU is outside the permitted affinity.')
 start=time.perf_counter();stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ');out=R/'results/raw'/('suite-target-'+stamp);out.mkdir(parents=True)
 lock=R/'build/suite.lock';lock.parent.mkdir(exist_ok=True)
 try:lock.mkdir()
 except FileExistsError:raise RuntimeError('Another study owns build/suite.lock; inspect its status before retrying.')
 python=sys.executable;cxx=os.environ.get('CXX','g++');env=os.environ.copy();env.update(CXX=cxx,PYTHON=python,P2_PYTHON=python,P2_BASELINE_CONFIGURATION='wheel' if os.environ.get('P2_USE_WHEEL')=='1' else 'verified-source-matched-compiler');phases=[];lib='build/libp2.so'
 def run(name,cmd):
  t=time.perf_counter();print('START',name,flush=True)
  with (out/(name+'.log')).open('w') as f:rc=subprocess.run(cmd,env=env,stdout=f,stderr=subprocess.STDOUT).returncode
  phases.append({'name':name,'argv':cmd,'seconds':time.perf_counter()-t,'exit_code':rc});(out/'stages.json').write_text(json.dumps(phases,indent=2)+'\n')
  if rc:raise RuntimeError(name+' failed; see '+str(out/(name+'.log')))
  print('PASS',name,round(phases[-1]['seconds'],2),'s',flush=True)
 try:
  for folder in ['src','include','tools','configs']:shutil.copytree(R/folder,out/'attempt_sources'/folder,ignore=shutil.ignore_patterns('__pycache__'))
  if os.environ.get('P2_USE_WHEEL')!='1':run('opencv_reference',['sh','tools/build_opencv_reference.sh'])
  os.sched_setaffinity(0,{cpu_id})
  run('build',['sh','tools/build.sh'])
  run('assembly',[python,'tools/inspect_assembly.py','build/p2.intel.s','--out',str(out/'assembly.json')])
  run('guard_build',[cxx,'-std=c++17','-O3','-Iinclude','src/guard_pages.cpp',str(R/lib),'-o','build/guard_pages'])
  run('guard_pages',['./build/guard_pages'])
  san=os.environ.get('P2_SANITIZER_CXX',cxx)
  run('sanitizer_build',[san,'-std=c++17','-O1','-g','-mavx2','-mfma','-fsanitize=address,undefined','-fno-sanitize-recover=all','-fno-omit-frame-pointer','-ffp-contract=off','-Iinclude','src/p2.cpp','src/guard_pages.cpp','-o','build/guard_sanitized'])
  run('sanitizers',['./build/guard_sanitized'])
  run('numerical',[python,'tools/validate.py','--lib',lib,'--out',str(out/'validation.json')])
  run('tile_entry_checks',[python,'tools/diagnostic_tiles.py','--lib',lib,'--check-only','--out',str(out/'tile_entry_checks.json')])
  run('zero_packing',[python,'tools/prove_layout.py','--lib',lib,'--out',str(out/'layout_proof.json')])
  shutil.copy2(out/'validation.json',R/'results/raw/validation_native.json')
  for rep in range(1,4):run('timing_'+str(rep),[python,'tools/benchmark.py','--out',str(out/f'repeat-{rep}')])
  run('diagnostic',[python,'tools/diagnostic_tiles.py','--lib',lib,'--out',str(out/'diagnostic.json')])
  run('analysis',[python,'tools/analyze.py','--target',str(out)])
  run('hundred_images',[python,'tools/validate_100.py','--lib',lib,'--selection','results/processed/selection.json','--out',str(out/'validation_100.json')])
  run('baseline_trace',['sh','tools/trace_baseline.sh',str(out/'baseline_trace')])
  artifact_paths=['build/libp2.so','build/p2.intel.s','build/libp2.disassembly.txt','build/compiler.txt','build/command.txt','build/guard_pages','build/guard_sanitized']
  identities={f:hashlib.sha256((R/f).read_bytes()).hexdigest() for f in artifact_paths}
  (out/'artifact_identities.json').write_text(json.dumps(identities,indent=2)+'\n')
  meta={'passed':True,'mode':'target','elapsed_s':time.perf_counter()-start,'stages':phases,'target_performance_measured':True,'baseline_configuration':env['P2_BASELINE_CONFIGURATION'],'results_path':str(out)}
  (out/'complete.json').write_text(json.dumps(meta,indent=2)+'\n');(R/'results/latest_target.txt').write_text(str(out.relative_to(R))+'\n')
  package=R/'results'/('suite-target-'+stamp+'.tar.gz')
  with tarfile.open(package,'w:gz') as t:
   for folder in [out,R/'src',R/'include',R/'tools',R/'configs',R/'results/processed',R/'report/generated/figures']:t.add(folder,arcname='figures' if folder == R/'report/generated/figures' else str(folder.relative_to(R)))
   for f in artifact_paths:t.add(R/f,arcname=f)
   for f in ['README.md','requirements-target.txt','evidence/builds_asset.json','evidence/import_receipt.json','evidence/model_inputs_receipt.json','evidence/broadwell_instructions.json']:
    t.add(R/f,arcname=f)
   t.add(R/'docs',arcname='docs')
   t.add(R/'results/latest_target.txt',arcname='results/latest_target.txt')
   launch=env.get('P2_LAUNCH_LOG_DIR')
   if launch:t.add(launch,arcname='results/raw/'+Path(launch).name)
   ref=R/'build/opencv_reference_status.json'
   if ref.exists() and env['P2_BASELINE_CONFIGURATION']!='wheel':
    t.add(ref,arcname=str(ref.relative_to(R)))
    for libpath in json.loads(ref.read_text())['dnn_libraries']:
     lp=Path(libpath)
     if lp.is_file():t.add(lp,arcname='build/baseline/'+lp.name,recursive=False)
  digest=hashlib.sha256(package.read_bytes()).hexdigest();package.with_suffix(package.suffix+'.sha256').write_text(digest+'  '+package.name+'\n')
  print('Result archive:',package,flush=True);print(json.dumps(meta,indent=2),flush=True)
 except BaseException as exc:
  failed=out/'failure_state';failed.mkdir(exist_ok=True)
  saved={}
  for f in ['build/libp2.so','build/p2.intel.s','build/libp2.disassembly.txt','build/compiler.txt','build/command.txt','build/guard_pages','build/guard_sanitized']:
   fp=R/f
   if fp.is_file():
    shutil.copy2(fp,failed/fp.name)
    saved[f]={'sha256':hashlib.sha256(fp.read_bytes()).hexdigest(),'mtime_ns':fp.stat().st_mtime_ns,'note':'File present at failure; may predate this attempt if its build stage was not reached.'}
  (out/'failure.json').write_text(json.dumps({'passed':False,'error':str(exc),'stages':phases,'preserved_files':saved},indent=2)+'\n')
  if (out/'complete.json').exists():
   failed_meta=json.loads((out/'complete.json').read_text());failed_meta.update(passed=False,error=str(exc))
   (out/'complete.json').write_text(json.dumps(failed_meta,indent=2)+'\n')
  raise
 finally:lock.rmdir()
if __name__=='__main__':main()
