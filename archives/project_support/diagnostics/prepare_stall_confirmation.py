"""Prepare five-shape confirmation of an exact frozen native candidate (no kernel edit)."""
from pathlib import Path
import hashlib,json,sys,tarfile
R=Path(__file__).resolve().parents[1];name,run,digest,selected=sys.argv[1:];selected=int(selected);old=R/'diagnostics'/name;b=R/'diagnostics/stall_confirm_v1';b.mkdir()
skip={'manifest.json','fixed_tiles.h','tail_tiles.h','pack_tiles.h','preparation_review.json','preparation-tests.txt','syntax-only-preparation.log'}
for p in old.iterdir():
 if p.is_file() and p.name not in skip:(b/p.name).write_text(p.read_text().replace(name,'stall_confirm_v1').replace(name.replace('_','-'),'stall-confirm-v1'))
c=json.loads((b/'config.json').read_text());past=json.loads((R/'diagnostics/u4_balance_v1/config.json').read_text());oldnames=[v['name'] for v in past['variants']];newnames=[v['name'] for v in c['variants']]
c['cases']=past['cases']
for i,case in enumerate(c['cases']):
 ops=[]
 for op in case['operations']:
  if op in oldnames:
   if op==oldnames[0]:ops+=newnames
  else:ops.append(op)
 case['operations']=ops;case['unroll_variant_id']=selected if i==0 else 0;case['tail_variant_id']=2 if case['C']==384 else 0
c['frozen_unroll']={'library':f'results/raw/{run}/build/libpanel5_candidate.so','sha256':digest,'variant_count':2}
c['frozen_tail']={'library':'results/raw/u4-balance-v1-run-20261031T020238Z-3670969-cc318a61/build/libpanel5_candidate.so','sha256':'27e6e2e57d3845fe14e549bdc81618363ac757539ec68475e3db5331b8aa60b4','variant_count':4}
# Repurpose a protocol control slot for the earlier exact streaming binary.
c['frozen_tile']={'library':'results/raw/stall-store-v1-run-20261031T034414Z-3747871-8aff6a3f/build/libpanel5_candidate.so','sha256':'bd709f01c095dcdbab8bb42685f02139d1d419d0cbaeb23acdcfda839ef772fd','variant_count':2}
for i,case in enumerate(c['cases']):
 case['tile_variant_id']=1 if i==0 else 0
 case['operations']=['frozen_store_previous' if n=='frozen_tile_best' else n for n in case['operations']]
for p in b.iterdir():
 if p.is_file() and p.suffix=='.py':p.write_text(p.read_text().replace('frozen_tile_best','frozen_store_previous'))
c['frozen_operation_families']={'frozen_store_previous':'tile'}
c['control_slot_notes']='Legacy internal frozen_tile context slot now carries explicitly labeled frozen_store_previous: exact streaming bd709f01 variant1 primary/0other. Earlier tile library remains preserved; shape-best compact/layout/u4_prefetch controls retained.'
c['native_source_run']=run;c['native_candidate_sha256']=digest;c['source_diagnostic_for_frozen_kernel']=name
c['study']='Five-shape confirmation, exact frozen library and optimized/sanitizer guards reused byte-for-byte; fresh safety/numerical gates before timing. Retain latest exact C192/C512 compact, C80 layout and S100 u4_prefetch controls. No new kernel or production policy.'
c['goal_policy']='All six aligned medians each shape; primary90/95 and allfive>80 evaluated in one confirmation frame. Preserve earlier negative cells and every sample.'
c['protocol']['recurring_packing_policy']+=' Exact frozen implementation, all source costs and per-call fences retained.'
(b/'config.json').write_text(json.dumps(c,indent=2)+'\n')
# Fresh executions, exact frozen binaries. No compilation or assembly inspection here.
(b/'build.py').write_text('''"""ECE-only frozen-binary reuse with fresh native safety and numerical gates."""
from pathlib import Path
import shutil,subprocess,sys
import support as s
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1]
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
  with (folder/log).open('x') as f:p=subprocess.run(args,cwd=ROOT,stdout=f,stderr=subprocess.STDOUT)
  s.require(p.returncode==0,'Fresh native gate failed; retain '+log)
 for exe,lib,log in [('guard_candidate','libpanel5_candidate.so','guard.log'),('guard_sanitized','libpanel5_candidate_san.so','sanitizers.log')]:
  linked=subprocess.check_output(['ldd',str(folder/exe)],text=True);s.require(str(folder/lib) in linked,'Guard resolved different library');run(['taskset','-c',str(config['cpu']),str(folder/exe)],log)
 run(['taskset','-c',str(config['cpu']),sys.executable,'-u',str(HERE/'validate.py'),'--attempt',str(attempt)],'numerical-validation.log')
 s.save(folder/'commands.json',commands);s.save(folder/'frozen_reuse.json',{'passed':True,'source_run':config['native_source_run'],'artifacts':ids,'source_core_hashes':{n:s.sha(HERE/n) for n in core},'fresh_optimized_sanitizer_numerical_gates':True,'new_assembly_generation_or_inspection':False})
 s.require(all(s.sha(folder/n)==h for n,h in ids.items()),'Frozen artifacts changed during validation')
''')
p=b/'build.py';s=p.read_text().replace('import shutil,subprocess,sys','import os,signal,shutil,subprocess,sys');original=(old/'build.py').read_text();helper=original[original.index('def run_stage('):original.index('def build_and_validate(')];s=s.replace('def build_and_validate(',helper+'def build_and_validate(',1).replace("with (folder/log).open('x') as f:p=subprocess.run(args,cwd=ROOT,stdout=f,stderr=subprocess.STDOUT)\n  s.require(p.returncode==0","with (folder/log).open('x') as f:returncode=run_stage(args,f)\n  s.require(returncode==0");p.write_text(s)
p=b/'test_preparation.py';s=p.read_text().replace('plan.count_rows(c), 231','plan.count_rows(c), 1155').replace("for case in c['cases']), 27","for case in c['cases']), 135").replace("result['output_checks'], 243","result['output_checks'], 1215").replace("events.count('create-candidate'), 3","events.count('create-candidate'), 15");p.write_text(s)
(b/'README.txt').write_text('Five-shape confirmation of exact frozen native library/guards, copied byte-for-byte onECE. No new kernel. Fresh optimized and separateClangASan/UBSan guards each24432calls/3053shapes plus280numerics/35captures before3465accepted timing batches/1215output checks. Three processes/two aligned backings/+16/7rounds/anchors/min50ms, exact current primary and C192/C512compact/C80layout/S100u4_prefetch controls. All recurring copy/store-fence work charged; no production policy adoption/replay. Earlier negatives preserved. All target execution remainsECE-only.\n')
a=R/'archives/experiments/31_stall_five_shape_confirmation';a.mkdir();p=a/'local_preparation_sources.tar.gz'
with p.open('xb') as f,tarfile.open(fileobj=f,mode='w:gz') as t:
 for q in sorted(b.iterdir()):
  if q.is_file():t.add(q,arcname=str(q.relative_to(R)),recursive=False)
Path(str(p)+'.sha256').write_text(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.name+'\n')
# The base prep driver verifies chosen primary variant against its exact run.
prep=(R/({'primary_load_ahead_v1':'diagnostics/prepare_load_ahead_ece.py','primary_load_ahead_v2':'diagnostics/prepare_load_ahead_registers_ece.py','stall_store_v1':'diagnostics/prepare_stall_store_ece.py'}[name])).read_text().replace(name,'stall_confirm_v1').replace(name.replace('_','-'),'stall-confirm-v1')
prep=prep.replace("for case in c['cases']:","for case in c['cases'][:1]:").replace("'planned_timing_batches':693","'planned_timing_batches':3465").replace("'planned_output_checks':243","'planned_output_checks':1215")
prep=prep.replace("for generator in ['generate_fixed.py'", "assert all(sha(b/n)==sha(previous/'diagnostic_sources'/n) for n in ['candidate.cpp','guard.cpp','generate_fixed.py','generate_tail.py','generate_pack.py'])\nfor generator in ['generate_fixed.py'")
(R/'diagnostics/prepare_stall_confirmation_ece.py').write_text(prep)
print(json.dumps({'draft_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'source_diagnostic':name,'exact_frozen_native':digest,'new_kernel':False}))
