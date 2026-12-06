"""Pure observer boundary and workflow checks; no target code or raw assembly."""
import ast,importlib.util,json
from pathlib import Path
R=Path(__file__).resolve().parents[1];B=R/'diagnostics/winner_load_profile_v5'
spec=importlib.util.spec_from_file_location('roles',B/'classify.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
ranges=[{'name':'scratch_allocation','begin':1000,'bytes':163904},{'name':'scratch_slot0','begin':1024,'bytes':81920},{'name':'scratch_slot1','begin':82944,'bytes':81920}]
for addr,expected in [(1000,'scratch_allocation'),(1024,'scratch_slot0'),(82943,'scratch_slot0'),(82944,'scratch_slot1'),(164863,'scratch_slot1'),(164864,'scratch_allocation'),(164904,'outside_recorded_buffers')]:assert mod.range_role(addr,ranges)[0]==expected
for folder in ['matched_stall_profile_v4','winner_load_profile_v5']:
 b=R/'diagnostics'/folder;c=json.loads((b/'config.json').read_text());assert c['processes']==3 and [x['id'] for x in c['variants']]==[0,1,2]
 assert c['variants'][2]['native_id']==1 and c['reference']['sha256'].startswith('bd709f01') and c['candidate_sha256'].startswith('f2129c12')
 for p in b.glob('*.py'):ast.parse(p.read_text())
print('PASS: two scratch-slot boundaries, reference identity/native ID and syntax; target execution deferred to ECE.')
