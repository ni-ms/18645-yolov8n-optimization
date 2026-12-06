"""Hash/metadata proof of frozen native reuse and exact retained shape controls."""
from pathlib import Path
import hashlib,json,sys
R=Path(__file__).resolve().parents[1];base=Path(sys.argv[1]);v=json.loads((base/'verification.json').read_text());assert v['passed'] and len(v['runs'])==1 and v['runs'][0]['complete']
run=v['runs'][0]['run'];p=base/'collected/results/raw'/run;c=json.loads((p/'run_config.json').read_text());b=p/'build';reuse=json.loads((b/'frozen_reuse.json').read_text());assert reuse['passed'] and reuse['fresh_optimized_sanitizer_numerical_gates'] and not reuse['new_assembly_generation_or_inspection']
old=R/'archives/experiments/30_load_ahead_registers/primary-load-ahead-v2-summary-export-20261031T035910Z/collected/results/raw'/reuse['source_run']
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert reuse['artifacts']==json.loads((old/'build/identity.json').read_text())
for n,h in reuse['artifacts'].items():assert sha(b/n)==sha(old/'build'/n)==h
for n,h in reuse['source_core_hashes'].items():assert sha(p/'diagnostic_sources'/n)==sha(old/'diagnostic_sources'/n)==h
assert c['native_candidate_sha256']==reuse['artifacts']['libpanel5_candidate.so']==c['frozen_unroll']['sha256']
assert c['cases'][0]['unroll_variant_id']==0 and c['cases'][0]['tile_variant_id']==1
assert c['frozen_tile']['sha256']=='bd709f01c095dcdbab8bb42685f02139d1d419d0cbaeb23acdcfda839ef772fd'
assert all('frozen_store_previous' in x['operations'] for x in c['cases'])
prior=json.loads((R/'archives/experiments/31_stall_five_shape_confirmation/documentation_before/optimization_summary.json').read_text())
controls=[]
for before in prior['cases'][1:]:
 case=next(x for x in c['cases'] if x['case_id']==before['case_id']);ref=before['exact_identity'];key='tail' if case['C']==384 else ref['family'];ident=c['frozen_'+key]
 assert ident['sha256']==ref['sha256'] and ident['library']==ref['library'] and case[key+'_variant_id']==ref['variant_id']
 controls.append({'case_id':case['case_id'],'family':key,'sha256':ident['sha256'],'variant_id':case[key+'_variant_id']})
commands=json.loads((b/'commands.json').read_text());assert len(commands)==3 and all(x[:3]==['taskset','-c','18'] for x in commands)
assert str(b/'guard_candidate').split('/collected/')[-1] in commands[0][-1] and str(b/'guard_sanitized').split('/collected/')[-1] in commands[1][-1]
result={'passed':True,'run':run,'scope':'five-shape confirmation of exact frozen binaries, no new kernel','exact_native_artifacts_verified':reuse['artifacts'],'core_source_files_identical':len(reuse['source_core_hashes']),'fresh_native_guard_sanitizer_numerical_commands_verified':3,'earlier_exact_streaming_control_verified':c['frozen_tile'],'latest_four_shape_controls_verified':controls,'independent_five_CSVs_identical':v['runs'][0]['all_five_CSVs_byte_identical'],'target_libraries_loaded_or_raw_assembly_inspected_on_Mac':False}
with (base.parent/'frozen_binary_confirmation_verification.json').open('x') as f:json.dump(result,f,indent=2);f.write('\n')
print(json.dumps(result,indent=2))
