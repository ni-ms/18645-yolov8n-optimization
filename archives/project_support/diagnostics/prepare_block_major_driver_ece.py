"""ECE-only single follow-up to the user-promoted exact91%primary baseline."""
from pathlib import Path
import ast,hashlib,json,os,subprocess,sys,tarfile
assert os.uname().sysname=='Linux' and os.uname().nodename.split('.')[0]=='ece006','All target-source generation ECE only'
os.sched_setaffinity(0,{0});R=Path('/scratch/nmsharma/project2_1x1');os.chdir(R)
assert not (R/'build/suite.lock').exists(),'Existing native controller; preserve lock'
BASE=R/'diagnostics/block_major_input_v1';B=R/'diagnostics/block_major_driver_v1';B.mkdir()
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();read=lambda p:json.loads(p.read_text())
assert all(sha(BASE/n)==h for n,h in read(BASE/'manifest.json')['files'].items())
run='block-major-input-v1-run-20261031T071830Z-3842696-c58af10f';digest='533ab30d7c4b445e807a8ff0a6a9ed283512cc332b19fc326b574accc8c621c1';lib=R/'results/raw'/run/'build/libpanel5_candidate.so';assert (lib.parent.parent/'complete.json').exists() and sha(lib)==digest
skip={'manifest.json','fixed_tiles.h','tail_tiles.h','pack_tiles.h','preparation-tests.txt','preparation_review.json','syntax-only-preparation.log'}
for p in BASE.iterdir():
 if p.is_file() and p.name not in skip:(B/p.name).write_text(p.read_text().replace('block_major_input_v1','block_major_driver_v1').replace('block-major-input-v1','block-major-driver-v1').replace('frozen_store_previous','frozen_working_baseline').replace('frozen_tail_best','frozen_90_reference').replace('nt_copy_control','compact_baseline_control').replace('nt_block_major','compact_driver'))
# The already checked address/lifetime model and all math/copy generators remain exact.
for name in ['generate_fixed.py','generate_pack.py','generate_tail.py','PanelCopy.lean','proof_receipt.json','lean-toolchain']:(B/name).write_bytes((BASE/name).read_bytes())
c=read(B/'config.json');old90=c['frozen_tile'].copy();c['frozen_tile']={'library':str(lib.relative_to(R)),'sha256':digest,'variant_count':2};c['frozen_tail']=old90
for case in c['cases']:
 case['tail_variant_id']=1 if case['C']==256 else 0
 c['expected_current_controls'][0].update(library=str(lib.relative_to(R)),sha256=digest,variant_id=1)
for i,v in enumerate(c['variants']):v.update(block_major_input=True,pack_stride=16,driver_reuse=bool(i),specialization='Primary only; both compact baseline and established-driver form use exactsame mapping, copyhelper, M6/U4/fullC/packed6/252+4/NTguard/fence. New variant changes driver/code-generation context only.')
c.update(diagnostic='block_major_driver_v1',study='One driver/code-generation isolation starting from promoted91%compact baseline.',scope='Primary-only change; unchanged full-five protocol and other-shape controls. Original90%reference separately retained.',frozen_operation_families={'frozen_working_baseline':'tile','frozen_prefetch_previous':'unroll','frozen_90_reference':'tail'},control_slot_notes='tile carries exact533ab30d#1 working91%baseline; tail carries exactbd709f01#1 historical90%reference. Previous tail library remains frozen outside this run.',preceding_verified_study='archives/experiments/38_block_major_input_packing/outcome.json',course_review='Keep within-panel compact address mapping and arithmetic fixed. Compare established generic chunk_driver specialization with existing primary_layout helper. Static opcode counts motivate inspection, not causal speedup.',proof_source='proofs/block_major_input_v1/PanelCopy.lean',proof_scope='Reuse exact18checked mapping/lifetime/ordered-FMA model; new manual driver correspondence and fresh native checks required.',controls_predeclared='Primary exact533ab30d#1 plus exactbd709f01#1; compact3 C192/C512, layout3 C80, f06d0752#0 S100 unchanged.')
c['protocol']['context_policy']='Both new variants share unchanged baseline-sized context/output. Exact91% and historical90%libraries use separate contexts; internal addresses not assumed equal.'
c['protocol']['loop_order_policy']='Both compact, fullpanelcopy, outer64/M6/U4/fullC/packed6/252+4 ascendingFP32FMA. Only driver implementation/code-generation context changes.'
c['protocol']['goal_policy']=c['goal_policy']='Allsix aligned primary medians must improve vs same-context compactcontrol AND exact533ab30d#1; also report old90%reference and predeclared four other-shape controls. No result-dependent retries.'
(B/'config.json').write_text(json.dumps(c,indent=2)+'\n')
p=B/'candidate.cpp';s=p.read_text();s=s.replace('bool Batch=false,bool Stream=false>','bool Batch=false,bool Stream=false,bool Compact=false>');s=s.replace('constexpr int XS=Direct?S:PS;','constexpr int XS=Direct?S:(Compact?16:PS);')
needle=' constexpr int Full=Balance&&M==6&&O%6==4?O-10:(Tail6&&O%5==1?O-6:(O/M)*M);'
assert needle in s;s=s.replace(needle,needle+'\n static_assert(!Compact||(C==256&&S==400&&O==256&&M==6&&U==4&&Panel==64&&PS==80&&!Chunk&&!Direct&&Batch&&KC==256),"exact compact primary");')
needle='    if(width==64)pack_four_rows<64>(x+p0,packed);else pack_four_rows<16>(x+p0,packed);'
assert needle in s;s=s.replace(needle,'    if constexpr(Compact){if(width==64)pack_block_major<64>(x+p0,packed);else pack_block_major<16>(x+p0,packed);}\n    else{if(width==64)pack_four_rows<64>(x+p0,packed);else pack_four_rows<16>(x+p0,packed);}',1)
start=s.index('   int s=0;for(;s<=width-16;s+=16){',s.index('inline void chunk_driver'));end=s.index('   if(s<width){',start);block=s[start:end];block=block.replace('    const float*wp=', '    const float*tile_in=Compact?packed+(size_t)(s/16)*C*16:in+s;\n    const float*wp=',1).replace('(in+s,','(tile_in,');s=s[:start]+block+s[end:]
# The remaining path is unreachable for primary width64/16, but use the matching address regardless.
start=s.index('   if(s<width){',start);end=s.index('// Correspondence:',start);tail=s[start:end].replace('   if(s<width){','   if(s<width){\n    const float*tail_in=Compact?packed+(size_t)(s/16)*C*16:in+s;',1).replace('(in+s,','(tail_in,');s=s[:start]+tail+s[end:]
start=s.index(' if constexpr(C==256&&S==400&&O==256){',s.index('template<int C,int S,int O,int Mode>'));end=s.index(' else if constexpr(C==384',start)
s=s[:start]+''' if constexpr(C==256&&S==400&&O==256){
  if(((uintptr_t)y&63)==0){
   if constexpr(Mode==0)primary_layout<true,true>(a,x,y);
   else chunk_driver<C,S,O,6,4,0,false,false,64,80,false,false,false,false,false,true,true,true>(a,x,y);
   _mm_sfence();return;
  }
  if constexpr(Mode==0)primary_layout<true,false>(a,x,y);
  else chunk_driver<C,S,O,6,4,0,false,false,64,80,false,false,false,false,false,true,false,true>(a,x,y);
 }
'''+s[end:];s=s.replace('// Correspondence: proofs/block_major_driver_v1/cpp_correspondence.json.','// Correspondence: diagnostics/block_major_driver_v1/cpp_correspondence.json.');p.write_text(s)
# Keep meaningful existing model/harness/negative-integrity tests; run all of them only on ECE.
correspondence={'state':'manual model-to-new-driver correspondence; not C++/ISA proof','proof_source':'proofs/block_major_input_v1/PanelCopy.lean','proof_sha256':sha(B/'PanelCopy.lean'),'candidate_source_sha256':sha(p),'new_driver':'chunk_driver Compact=true, C256,S400,O256,M6,U4,KC256,Panel64,PS80,XS16','address':'tile_in=packed+(s/16)*256*16; reduction k reads tile_in+k*16+lane','copy':'Exact baseline pack_block_major helper; fullcopy beforecompute; same source traversal and409600validbytes/call','readiness_lifetime':'Singlebuffer pack returns before all252+4 outputs; next panel overwrites after allcurrent compute','ordered_reduction':'Same fixed_tile generator, First=true/kb0/len256; cleanupapply_fresh4,2; samebias/ascendingFMA, no reassociation','fence':'Same64B alignmentguard, cachedfallback, SFENCE after aligned streaming publiccall','model_changes':False,'proof_theorems_reused':18,'native_validation_required':True}
(B/'cpp_correspondence.json').write_text(json.dumps(correspondence,indent=2)+'\n')
(B/'bottleneck_model.json').write_text(json.dumps({'hypothesis':'Driver specialization may reduce added move/address work while compact mapping and all arithmetic remain fixed; no speed prediction','profile':'archives/experiments/38_block_major_input_packing/candidate_reprofile/outcome.json','working_baseline_sha256':digest,'one_test_only':True},indent=2)+'\n')
(B/'README.txt').write_text('One driver/code-generation follow-up to exact533ab30d#1 promoted91%primary baseline. Both newvariants compact; only generic-driver versus primaryhelper structure differs. All math/copy generators byte-identical. Same18theorem model rechecked, newmanualcorrespondence. Exact533ab30d#1 and bd709f01#1 measured separately; four predeclaredother-shapecontrols unchanged. Same24432guardsEACH/3053shapes,280numerics BEFORE3465batches/1215checks. All sourcegeneration/constraints/compiler/target/assembly work ECE-only; no localsourcechecks. No newpolicy/replay.\n')
for ref in c['expected_current_controls']:
 q=R/ref['library'];assert sha(q)==ref['sha256'] and (q.parent.parent/'complete.json').exists()
for n in ['generate_fixed.py','generate_pack.py','generate_tail.py']:subprocess.run([sys.executable,str(B/n)],check=True)
for args,name in [(['g++','-std=c++17','-mavx2','-mfma','-fsyntax-only',str(B/'candidate.cpp')],'syntax-only-preparation.log'),([sys.executable,str(B/'test_preparation.py')],'preparation-tests.txt')]:
 with (B/name).open('x') as f:r=subprocess.run(args,stdout=f,stderr=subprocess.STDOUT)
 assert r.returncode==0,'Preserve failed '+name
assert 'Ran 28 tests' in (B/'preparation-tests.txt').read_text() and 'skipped=' not in (B/'preparation-tests.txt').read_text()
(B/'preparation_review.json').write_text(json.dumps({'state':'ECE_prepared_native_pending','all_new_target_sources_generated_on_ECE':True,'ECE_preparation_checks':28,'Mac_source_generation_or_reproduction':False,'same_guard_calls_each':24432,'same_guard_shapes':3053,'same_numerical_checks':280,'same_timing_batches':3465,'same_output_checks':1215,'all_math_and_copy_generators_byte_identical':all(sha(B/n)==sha(BASE/n) for n in ['generate_fixed.py','generate_pack.py','generate_tail.py'])},indent=2)+'\n')
files={p.name:sha(p) for p in B.iterdir() if p.is_file()};(B/'manifest.json').write_text(json.dumps({'diagnostic':'block_major_driver_v1','files':files},indent=2)+'\n')
P=R/'results/block-major-driver-v1-tools.tar.gz'
with tarfile.open(P,'x:gz') as t:
 for p in B.iterdir():
  if p.is_file():t.add(p,arcname=str(p.relative_to(R)),recursive=False)
Path(str(P)+'.sha256').write_text(sha(P)+'  '+P.name+'\n');print(json.dumps({'passed':True,'package':str(P),'sha256':sha(P),'files':len(files)+1}))
