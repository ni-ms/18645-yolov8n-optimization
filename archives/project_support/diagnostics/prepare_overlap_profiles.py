"""Version frozen profiling workflows; no target code generation/execution here."""
from pathlib import Path
import ast,hashlib,json,tarfile
R=Path(__file__).resolve().parents[1];A=R/'archives/experiments/37_overlap_regression_profile';A.mkdir()
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
protected={str(p.relative_to(R)):sha(p) for folder in ['diagnostics/stall_store_v1','diagnostics/lean_overlap_v2','proofs/panel_copy_overlap','resources','report'] for p in (R/folder).rglob('*') if p.is_file() and not p.is_symlink()}
(A/'protected_before.json').write_text(json.dumps(protected,indent=2)+'\n')
ref={'run':'stall-store-v1-run-20261031T034414Z-3747871-8aff6a3f','sha256':'bd709f01c095dcdbab8bb42685f02139d1d419d0cbaeb23acdcfda839ef772fd'}
for old,new in [('matched_stall_profile_v3','matched_stall_profile_v4'),('winner_load_profile_v4','winner_load_profile_v5')]:
 B=R/'diagnostics'/new;B.mkdir()
 for p in (R/'diagnostics'/old).iterdir():
  if p.is_file() and p.name not in ['manifest.json','test_preparation.py']:(B/p.name).write_text(p.read_text().replace(old,new).replace(old.replace('_','-'),new.replace('_','-')))
 c=json.loads((B/'config.json').read_text());c.update(frozen_run='lean-overlap-v2-run-20261031T064427Z-3832376-1f435846',source_diagnostic='lean_overlap_v2',candidate_sha256='f2129c1238bd7b08365cf551b633df4bf2abe08245643fd14f9cbca8c6a9e15e',reference=ref,variants=[{'id':0,'name':'full_panel_control'},{'id':1,'name':'overlap'},{'id':2,'name':'exact_frozen_winner','native_id':1}])
 c['scope']='Exact overlap variants0/1 share enlarged context and output/two aligned input backings; exact frozen winner uses separate verified context/library, same public buffers. Three processes. Fresh gates. Overlapping diagnostic events and conditional PEBS populations are not exclusive CPU time or predicted speedups.'
 (B/'config.json').write_text(json.dumps(c,indent=2)+'\n')
 p=B/'profile_worker.py';s=p.read_text();pos="h=cand.context(x,w,b);yy=buffers.output"
 # counters has different spacing
 if pos not in s:pos="h=cand.context(x,w,b);yy=buffers.output"
 assert pos in s
 s=s.replace(pos,"h=cand.context(x,w,b);reference=Candidate(source/'build/libreference.so',c['reference']['sha256']);hr=reference.context(x,w,b);yy=buffers.output")
 s=s.replace("cand.lib.p5_run(h,xp,yp,v['id'])","(reference.lib.p5_run(hr,xp,yp,1) if v['id']==2 else cand.lib.p5_run(h,xp,yp,v['id']))")
 s=s.replace('cand.lib.p5_destroy(h);','reference.lib.p5_destroy(hr);cand.lib.p5_destroy(h);')
 s=s.replace("'context':hex(h),","'reference_context':hex(hr),'reference_sha256':c['reference']['sha256'],'context':hex(h),")
 p.write_text(s)
 p=B/'run_profile.py';s=p.read_text();needle="ids=s.read(b/'identity.json');"
 s=s.replace(needle,"refold=R/'results/raw'/c['reference']['run'];assert s.sha(refold/'build/libpanel5_candidate.so')==c['reference']['sha256'];shutil.copy2(refold/'build/libpanel5_candidate.so',b/'libreference.so')\n "+needle)
 if new.startswith('winner'):
  s=s.replace("observer_source=(R/'diagnostics/stall_store_v1/candidate.cpp').read_text()","observer_source=(R/'diagnostics/lean_overlap_v2/candidate.cpp').read_text()")
  s=s.replace("assert len(all_records)==24","assert len(all_records)==36").replace("'profile_passes':24","'profile_passes':36")
  needle="exports=subprocess.check_output"
  s=s.replace(needle,"run([cfg['build']['compiler'],*cfg['build']['flags'],'-fPIC','-shared','-fvisibility=hidden','-ffunction-sections','-fdata-sections',str(H/'bounds_ref.cpp'),'-Wl,--gc-sections','-o',str(b/'bounds_ref.so')],b/'observer-ref-build.log')\n for nn in ['candidate.disassembly.txt','native_loop_summary.json']:shutil.copy2(refold/'build'/nn,b/('reference.'+nn))\n "+needle)
 p.write_text(s)
 if new.startswith('winner'):
  c['range_names']=['owned_weights','bias','packed5_weights','packed6_weights','packed8_weights','scratch_allocation','output_scratch','scratch_slot0','scratch_slot1'];(B/'config.json').write_text(json.dumps(c,indent=2)+'\n')
  s=(B/'bounds.cpp').read_text();(B/'bounds_ref.cpp').write_text(s)
  s=s.replace('../stall_store_v1/','../lean_overlap_v2/').replace('count!=20','count!=22').replace('return i;','out[i++]=(uintptr_t)a.panel_data()+256*80*sizeof(float);out[i++]=(size_t)a.C*80*sizeof(float);return i;');(B/'bounds.cpp').write_text(s)
  p=B/'profile_worker.py';s=p.read_text().replace('ct.c_uint64*20','ct.c_uint64*22').replace('h,values,20)==20','h,values,22)==22').replace("rr['name']=='packed_input'","rr['name']=='scratch_slot0'").replace("x['name']=='packed_input'","x['name']=='scratch_slot0'")
  needle="(out/'process_maps.txt').write_text"
  add="""refhelper=ct.CDLL(str(source/'build/bounds_ref.so'));refhelper.p5_profile_ranges.argtypes=helper.p5_profile_ranges.argtypes;refhelper.p5_profile_ranges.restype=ct.c_int;rv=(ct.c_uint64*20)();assert refhelper.p5_profile_ranges(hr,rv,20)==20
 refranges=[{'name':'context_header','begin':int(hr),'bytes':int(rv[3])}]+[{'name':name,'begin':int(rv[4+2*i]),'bytes':int(rv[5+2*i])} for i,name in enumerate(c['range_names'][:7]+['scratch_slot0'])]+[rr for rr in ranges if rr['name'].startswith('input') or rr['name']=='output']
 refproofs=[]
 for name,data in expected.items():
  rr=next(x for x in refranges if x['name']==name);assert rr['bytes']==len(data) and digest(rr['begin'],rr['bytes'])==hashlib.sha256(data).hexdigest();refproofs.append({'name':name,'sha256':digest(rr['begin'],rr['bytes'])})
 assert next(x for x in ranges if x['name']=='scratch_slot0')['begin']+81920==next(x for x in ranges if x['name']=='scratch_slot1')['begin']
 """
  s=s.replace(needle,add+needle).replace("'ranges':ranges,","'ranges':ranges,'reference_ranges':refranges,'reference_range_value_proofs':refproofs,'reference_p5_run_address':int(ct.cast(reference.lib.p5_run,ct.c_void_p).value),")
  p.write_text(s)
  p=B/'classify.py';s=p.read_text().replace("x['name']!='packed_input'","not x['name'].startswith('scratch_slot')")
  # Per-library address mapping: classify one variant recursively, opening its exact disassembly.
  s=s.replace("meta=json.loads((repeat/'allocations.json').read_text());dis=source/'build/candidate.disassembly.txt'","meta=json.loads((repeat/'allocations.json').read_text());isref=c.get('classify_reference',False);dis=source/('build/reference.candidate.disassembly.txt' if isref else 'build/candidate.disassembly.txt');\n if isref:meta['ranges']=meta['reference_ranges'];meta['p5_run_address']=meta['reference_p5_run_address']\n functions_dummy=0")
  s=s.replace("source/'build/native_loop_summary.json'","source/('build/reference.native_loop_summary.json' if isref else 'build/native_loop_summary.json')")
  s=s.replace("str(source/'build/libpanel5_candidate.so')","str(source/('build/libreference.so' if isref else 'build/libpanel5_candidate.so'))")
  s=s.replace("if 'pack_four_rows' in symbol:","if 'pack_four_rows' in symbol or 'copy_four_rows_piece' in symbol:")
  s=s.replace("elif symbol==f\"p5_unroll_{v['id']}\":","elif symbol==f\"p5_unroll_{v.get('native_id',v['id'])}\" or 'overlap_primary' in symbol:")
  s=s.replace("elif role=='packed_input':","elif role in ['scratch_slot0','scratch_slot1']:")
  s=s.replace("for v in c['variants']:\n   for slot", "for v in c['variants']:\n   if (v['id']==2)!=isref:continue\n   for slot")
  s=s.replace(' return results',' if not isref:results+=classify(source,repeat,c|{\'classify_reference\':True})\n return results')
  p.write_text(s)
 # syntax only, never imported target worker
 for p in B.glob('*.py'):ast.parse(p.read_text())
 (B/'manifest.json').write_text(json.dumps({'files':{p.name:sha(p) for p in B.iterdir() if p.is_file()}},indent=2)+'\n')
P=A/'profile_workflows.tar.gz'
with tarfile.open(P,'x:gz') as t:
 for d in ['matched_stall_profile_v4','winner_load_profile_v5']:
  for p in (R/'diagnostics'/d).iterdir():
   if p.is_file():t.add(p,arcname=str(p.relative_to(R)),recursive=False)
print(P)
