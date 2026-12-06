"""ECE-only frozen-binary reuse with fresh native safety and numerical gates."""
from pathlib import Path
import os,signal,shutil,subprocess,sys
import support as s
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1]
def run_stage(args, stream):
    process = subprocess.Popen(args, cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT,
                               start_new_session=True)
    try:
        return process.wait()
    except BaseException:
        try: os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError: pass
        try: process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            try: os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError: pass
            process.wait()
        raise


def build_and_validate(attempt,config):
 s.target_check();old=ROOT/'results/raw'/config['native_source_run'];s.require((old/'complete.json').is_file(),'Frozen run incomplete');ids=s.read(old/'build/identity.json');s.require(ids['libpanel5_candidate.so']==config['native_candidate_sha256'],'Frozen identity differs')
 core=['candidate.cpp','guard.cpp','fixed_tiles.h','tail_tiles.h','pack_tiles.h','tiles.h','tuned_tiles.h']
 s.require(all(s.sha(HERE/n)==s.sha(old/'diagnostic_sources'/n) for n in core),'Kernel source differs')
 folder=attempt/'build';folder.mkdir();commands=[]
 for p in (old/'build').iterdir():
  if p.is_file() and p.name not in ['guard.log','sanitizers.log','numerical-validation.log','commands.json','commands.jsonl']:shutil.copy2(p,folder/p.name)
 s.require(all(s.sha(folder/n)==h for n,h in ids.items()),'Copied artifact differs')
 def run(args,log):
  commands.append(args)
  with (folder/log).open('x') as f:returncode=run_stage(args,f)
  s.require(returncode==0,'Fresh native gate failed; retain '+log)
 for exe,lib,log in [('guard_candidate','libpanel5_candidate.so','guard.log'),('guard_sanitized','libpanel5_candidate_san.so','sanitizers.log')]:
  linked=subprocess.check_output(['ldd',str(folder/exe)],text=True);s.require(str(folder/lib) in linked,'Guard resolved different library');run(['taskset','-c',str(config['cpu']),str(folder/exe)],log)
 run(['taskset','-c',str(config['cpu']),sys.executable,'-u',str(HERE/'validate.py'),'--attempt',str(attempt)],'numerical-validation.log')
 s.save(folder/'commands.json',commands);s.save(folder/'frozen_reuse.json',{'passed':True,'source_run':config['native_source_run'],'artifacts':ids,'source_core_hashes':{n:s.sha(HERE/n) for n in core},'fresh_optimized_sanitizer_numerical_gates':True,'new_assembly_generation_or_inspection':False})
 s.require(all(s.sha(folder/n)==h for n,h in ids.items()),'Frozen artifacts changed during validation')
