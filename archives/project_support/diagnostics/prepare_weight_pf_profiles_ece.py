"""ECE-only matched reprofile workflows for an advancing weight-prefetch candidate."""
from pathlib import Path
import ast,hashlib,json,os,tarfile
assert os.uname().nodename.split('.')[0]=='ece006';R=Path('/scratch/nmsharma/project2_1x1');os.sched_setaffinity(0,{0})
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();run='compact-weight-prefetch-v1-run-20261031T171432Z-4034173-ce44f829';digest='c086f26830722273359629aa58c95178df6303d3888c70b6a761c08e987ed7e3';ref={'run':'block-major-input-v1-run-20261031T071830Z-3842696-c58af10f','sha256':'533ab30d7c4b445e807a8ff0a6a9ed283512cc332b19fc326b574accc8c621c1'}
assert (R/'results/raw'/run/'complete.json').exists() and sha(R/'results/raw'/run/'build/libpanel5_candidate.so')==digest
for old,new in [('matched_stall_profile_v5','matched_stall_profile_v6'),('winner_load_profile_v6','winner_load_profile_v7')]:
 B=R/'diagnostics'/new;B.mkdir()
 for p in (R/'diagnostics'/old).iterdir():
  if p.is_file() and p.name!='manifest.json':(B/p.name).write_text(p.read_text().replace(old,new).replace(old.replace('_','-'),new.replace('_','-')))
 c=json.loads((B/'config.json').read_text());c.update(frozen_run=run,source_diagnostic='compact_weight_prefetch_v1',candidate_sha256=digest,reference=ref,variants=[{'id':0,'name':'compact_no_prefetch'},{'id':1,'name':'compact_weight_pf16'},{'id':2,'name':'exact_working_91_baseline','native_id':1}]);c['scope']='Matched bounded-weight-prefetch follow-up: same compact layout/context/output/two aligned backings for variants0/1; exact533ab30d#1 working91%baseline in separate independently mapped context. Three processes, fresh gates, verified small groups or PEBS. Diagnostic only, overlapping events and conditional samples, not exclusive causal cycles.';(B/'config.json').write_text(json.dumps(c,indent=2)+'\n')
 if new.startswith('winner'):
  p=B/'bounds.cpp';p.write_text(p.read_text().replace('../block_major_input_v1/','../compact_weight_prefetch_v1/'))
  p=B/'bounds_ref.cpp';p.write_text(p.read_text().replace('../stall_store_v1/','../block_major_input_v1/'))
  p=B/'run_profile.py';p.write_text(p.read_text().replace('diagnostics/block_major_input_v1/candidate.cpp','diagnostics/compact_weight_prefetch_v1/candidate.cpp'))
  p=B/'classify.py';p.write_text(p.read_text().replace("ik=(offset%16384)//64 if v['id']==1 else offset//320","ik=(offset%16384)//64"))
 (B/'README.txt').write_text(c['scope']+' Fresh24432guardsEACH/3053shapes and280numerics/35captures. Counter378batches or PEBS36passes; exact config records thresholds/periods and3process/2backings. Rawtraces/assembly ECE-only.\n')
 for p in B.glob('*.py'):ast.parse(p.read_text())
 (B/'manifest.json').write_text(json.dumps({'files':{p.name:sha(p) for p in B.iterdir() if p.is_file()}},indent=2)+'\n')
P=R/'results/weight-pf-profile-tools.tar.gz'
with tarfile.open(P,'x:gz') as t:
 for name in ['matched_stall_profile_v6','winner_load_profile_v7']:
  for p in (R/'diagnostics'/name).iterdir():
   if p.is_file():t.add(p,arcname=str(p.relative_to(R)),recursive=False)
Path(str(P)+'.sha256').write_text(sha(P)+'  '+P.name+'\n');print(P,sha(P))
