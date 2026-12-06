"""ECE-only orientation source generation, syntax/reproduction checks and freeze."""
import csv
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile

assert os.uname().sysname=='Linux' and os.uname().nodename.split('.')[0]=='ece006','ECE only'
os.sched_setaffinity(0,{0});root=Path('/scratch/nmsharma/project2_1x1');os.chdir(root)
assert not (root/'build/suite.lock').exists(),'Prior native controller active'
b=root/'diagnostics/stall_confirm_v1';assert not (b/'manifest.json').exists() and not (b/'fixed_tiles.h').exists()
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();c=json.loads((b/'config.json').read_text());ref=c['frozen_unroll'];lib=root/ref['library'];assert sha(lib)==ref['sha256'];previous=lib.parent.parent;assert (previous/'complete.json').is_file()
with (previous/'analysis/peak_goals.csv').open() as f:goals=list(csv.DictReader(f))
pc=json.loads((previous/'run_config.json').read_text())
for case in c['cases'][:1]:
 best=max((g for g in goals if g['case_id']==case['case_id']),key=lambda g:float(g['minimum_of_six_aligned_process_medians']))
 assert case['unroll_variant_id']==next(v['id'] for v in pc['variants'] if v['name']==best['variant'])
assert all(sha(b/n)==sha(previous/'diagnostic_sources'/n) for n in ['candidate.cpp','guard.cpp','generate_fixed.py','generate_tail.py','generate_pack.py'])
for generator in ['generate_fixed.py','generate_tail.py','generate_pack.py']:
 subprocess.run([sys.executable,str(b/generator)],check=True,env=os.environ|{'PYTHONDONTWRITEBYTECODE':'1'})
with (b/'syntax-only-preparation.log').open('xb') as f:
 result=subprocess.run(['g++','-std=c++17','-mavx2','-mfma','-fsyntax-only',str(b/'candidate.cpp')],stdout=f,stderr=subprocess.STDOUT)
assert result.returncode==0,'Preserve syntax failure; do not overwrite'
with (b/'preparation-tests.txt').open('xb') as f:
 result=subprocess.run([sys.executable,str(b/'test_preparation.py')],stdout=f,stderr=subprocess.STDOUT,env=os.environ|{'PYTHONDONTWRITEBYTECODE':'1'})
assert result.returncode==0,'Preserve preparation failure; do not overwrite'
log=(b/'preparation-tests.txt').read_text();assert 'Ran 28 tests' in log and log.rstrip().endswith('OK') and 'skipped=' not in log
r={'local_date':'2026-10-30 America/Los_Angeles','state':'ECE_prepared_native_pending','ECE_preparation_checks':28,'Mac_preparation_checks_passed':27,'Mac_source_reproduction_explicitly_deferred':True,'source_header_and_register_constraints_generated_on_ECE':True,'ECE_syntax_only_passed':True,'native_kernel_validation_pending':True,'planned_guard_calls_each':24432,'planned_guard_shapes':3053,'planned_numerical_checks':280,'planned_timing_batches':3465,'planned_output_checks':1215,'exact_unroll_control_ids':[x['unroll_variant_id'] for x in c['cases']],'all_prior_attempts_retained':True}
with (b/'preparation_review.json').open('x') as f:json.dump(r,f,indent=2);f.write('\n')
files={p.name:sha(p) for p in sorted(b.iterdir()) if p.is_file() and p.name!='manifest.json'}
with (b/'manifest.json').open('x') as f:json.dump({'diagnostic':'stall_confirm_v1','files':files},f,indent=2);f.write('\n')
p=root/'results/stall-confirm-v1-tools.tar.gz'
with p.open('xb') as stream,tarfile.open(fileobj=stream,mode='w:gz') as t:
 for f in sorted(b.iterdir()):
  if f.is_file():t.add(f,arcname=str(f.relative_to(root)),recursive=False)
with tarfile.open(p) as t:
 for m in t.getmembers():assert hashlib.sha256(t.extractfile(m).read()).hexdigest()==sha(root/m.name)
h=sha(p)
with Path(str(p)+'.sha256').open('x') as f:f.write(h+'  '+p.name+'\n')
receipt={'passed':True,'package':str(p.relative_to(root)),'sha256':h,'bytes':p.stat().st_size,'files':len(files)+1,'prepared_sources_and_members_verified':True,'preparation_review':r,'new_native_results':False}
with (root/'results/stall-confirm-v1-preparation.json').open('x') as f:json.dump(receipt,f,indent=2);f.write('\n')
print(json.dumps(receipt,indent=2))
