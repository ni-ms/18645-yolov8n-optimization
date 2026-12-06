"""ECE-only versioning of matched observers after the one advancing layout study."""
from pathlib import Path
import ast,hashlib,json,os,tarfile
assert os.uname().nodename.split('.')[0]=='ece006'
R=Path('/scratch/nmsharma/project2_1x1');sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
run='block-major-input-v1-run-20261031T071830Z-3842696-c58af10f';digest='533ab30d7c4b445e807a8ff0a6a9ed283512cc332b19fc326b574accc8c621c1'
assert (R/'results/raw'/run/'complete.json').exists() and sha(R/'results/raw'/run/'build/libpanel5_candidate.so')==digest
for old,new in [('matched_stall_profile_v4','matched_stall_profile_v5'),('winner_load_profile_v5','winner_load_profile_v6')]:
 B=R/'diagnostics'/new;B.mkdir()
 for p in (R/'diagnostics'/old).iterdir():
  if p.is_file() and p.name!='manifest.json':(B/p.name).write_text(p.read_text().replace(old,new).replace(old.replace('_','-'),new.replace('_','-')))
 c=json.loads((B/'config.json').read_text());c.update(frozen_run=run,source_diagnostic='block_major_input_v1',candidate_sha256=digest,variants=[{'id':0,'name':'full_panel_control'},{'id':1,'name':'block_major'},{'id':2,'name':'exact_frozen_winner','native_id':1}]);c['scope']='Matched reprofile of exact advancing block-major binary; both single-buffer variants share baseline-sized context/output and two aligned inputs per each of3processes; exact frozenwinner has separate independently mapped context/library. Same verified small groups or PEBS. Overlapping diagnostic events, not exclusive CPU time or predicted speedups.'
 if new.startswith('winner'):
  c['range_names']=c['range_names'][:-1]
  p=B/'bounds.cpp';s=(B/'bounds_ref.cpp').read_text().replace('../stall_store_v1/','../block_major_input_v1/');p.write_text(s)
  p=B/'run_profile.py';s=p.read_text().replace("diagnostics/lean_overlap_v2/candidate.cpp","diagnostics/block_major_input_v1/candidate.cpp");p.write_text(s)
  p=B/'profile_worker.py';s=p.read_text().replace('ct.c_uint64*22','ct.c_uint64*20').replace('h,values,22)==22','h,values,20)==20');s=s.replace(" assert next(x for x in ranges if x['name']=='scratch_slot0')['begin']+81920==next(x for x in ranges if x['name']=='scratch_slot1')['begin']\n",'');p.write_text(s)
  p=B/'classify.py';s=p.read_text().replace("or 'copy_four_rows_piece' in symbol:","or 'copy_four_rows_piece' in symbol or 'pack_block_major' in symbol:");s=s.replace("elif role in ['scratch_slot0','scratch_slot1']:ik=offset//320","elif role in ['scratch_slot0','scratch_slot1']:ik=(offset%16384)//64 if v['id']==1 else offset//320");p.write_text(s)
 (B/'config.json').write_text(json.dumps(c,indent=2)+'\n')
 for p in B.glob('*.py'):ast.parse(p.read_text())
 (B/'manifest.json').write_text(json.dumps({'files':{p.name:sha(p) for p in B.iterdir() if p.is_file()}},indent=2)+'\n')
P=R/'results/block-major-profile-tools.tar.gz'
with tarfile.open(P,'x:gz') as t:
 for name in ['matched_stall_profile_v5','winner_load_profile_v6']:
  for p in (R/'diagnostics'/name).iterdir():
   if p.is_file():t.add(p,arcname=str(p.relative_to(R)),recursive=False)
Path(str(P)+'.sha256').write_text(sha(P)+'  '+P.name+'\n')
print(P,sha(P))
