"""Finalize a new tail experiment only on ECE after independently fixed controls.

Adds an empty C++ extended-asm register constraint on ECE, reproduces source,
runs model/fake-backend preparation checks, and freezes source/package hashes.
Does not compile assembly, load a target library or time a kernel.
"""
import csv
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile

assert os.uname().sysname=='Linux' and os.uname().nodename.split('.')[0]=='ece006','ECE only'
os.sched_setaffinity(0,{0})
root=Path('/scratch/nmsharma/project2_1x1');os.chdir(root)
assert not (root/'build/suite.lock').exists(),'Prior native controller still active; do not remove its lock'
b=root/'diagnostics/tail_vector_v1';assert not (b/'manifest.json').exists()
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
c=json.loads((b/'config.json').read_text());ref=c['frozen_compact'];lib=root/ref['library'];assert sha(lib)==ref['sha256']
previous=lib.parent.parent;assert (previous/'complete.json').is_file()
with (previous/'analysis/peak_goals.csv').open() as f:goals=list(csv.DictReader(f))
pc=json.loads((previous/'run_config.json').read_text())
for case in c['cases']:
 g=max((x for x in goals if x['case_id']==case['case_id']),key=lambda x:float(x['minimum_of_six_aligned_process_medians']))
 assert case['compact_variant_id']==next(x['id'] for x in pc['variants'] if x['name']==g['variant'])
p=b/'generate_tail.py';s=p.read_text();needle="  t.append('   // ECE_REGISTER_BARRIER_'+str(n))";assert needle in s
helper='''def register_constraint(n):
    return '   if constexpr(Force){__asm__ __volatile__("" : '+','.join('\"+x\"(q%d)'%g for g in range(n))+');}'

'''
s=s.replace('def source():',helper+'def source():',1).replace(needle,'  t.append(register_constraint(n))',1);p.write_text(s)
subprocess.run([sys.executable,str(b/'generate_tail.py')],check=True,env=os.environ|{'PYTHONDONTWRITEBYTECODE':'1'})
with (b/'preparation-tests.txt').open('xb') as f:
 result=subprocess.run([sys.executable,str(b/'test_preparation.py')],stdout=f,stderr=subprocess.STDOUT,env=os.environ|{'PYTHONDONTWRITEBYTECODE':'1'})
assert result.returncode==0,'Preserved preparation failure; do not freeze/retry by overwriting'
log=(b/'preparation-tests.txt').read_text();assert 'Ran 24 tests' in log and log.rstrip().endswith('OK')
r={'local_date':'2026-10-30 America/Los_Angeles','state':'ECE_prepared_native_pending','preparation_checks':24,'preparation_host':os.uname().nodename,'source_and_empty_register_barrier_generated_on_ECE':True,'actual_assembly_inspection_location':'ECE only','native_kernel_validation_pending':True,'planned_guard_calls_each':48848,'planned_guard_shapes':3053,'planned_numerical_checks':560,'planned_timing_batches':4095,'planned_output_checks':1485,'all_prior_attempts_retained':True,'exact_compact_control_ids':[x['compact_variant_id'] for x in c['cases']]}
with (b/'preparation_review.json').open('x') as f:json.dump(r,f,indent=2);f.write('\n')
files={p.name:sha(p) for p in sorted(b.iterdir()) if p.is_file() and p.name!='manifest.json'}
with (b/'manifest.json').open('x') as f:json.dump({'diagnostic':'tail_vector_v1','files':files},f,indent=2);f.write('\n')
p=root/'results/tail-vector-v1-tools.tar.gz'
with p.open('xb') as stream,tarfile.open(fileobj=stream,mode='w:gz') as t:
 for f in sorted(b.iterdir()):
  if f.is_file():t.add(f,arcname=str(f.relative_to(root)),recursive=False)
with tarfile.open(p) as t:
 for m in t.getmembers():assert hashlib.sha256(t.extractfile(m).read()).hexdigest()==sha(root/m.name)
h=sha(p)
with Path(str(p)+'.sha256').open('x') as f:f.write(h+'  '+p.name+'\n')
receipt={'passed':True,'package':str(p.relative_to(root)),'sha256':h,'bytes':p.stat().st_size,'files':len(files)+1,'prepared_sources_and_members_verified':True,'preparation_review':r,'new_native_results':False}
with (root/'results/tail-vector-v1-preparation.json').open('x') as f:json.dump(receipt,f,indent=2);f.write('\n')
print(json.dumps(receipt,indent=2))
