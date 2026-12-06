"""ECE-only one bounded weight-prefetch test from frozen compact533ab30d#1."""
from pathlib import Path
import datetime,hashlib,json,os,re,subprocess,sys,tarfile,uuid
assert os.uname().sysname=='Linux' and os.uname().nodename.split('.')[0]=='ece006','Target generation ECE only'
os.sched_setaffinity(0,{0});R=Path('/scratch/nmsharma/project2_1x1');os.chdir(R);assert not (R/'build/suite.lock').exists()
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();read=lambda p:json.loads(p.read_text())
BASE=R/'diagnostics/block_major_input_v1';WF=R/'diagnostics/block_major_driver_v1';B=R/'diagnostics/compact_weight_prefetch_v1';B.mkdir();digest='533ab30d7c4b445e807a8ff0a6a9ed283512cc332b19fc326b574accc8c621c1';run='block-major-input-v1-run-20261031T071830Z-3842696-c58af10f'
assert sha(R/'results/raw'/run/'build/libpanel5_candidate.so')==digest and (R/'results/raw'/run/'complete.json').exists();assert all(sha(BASE/n)==h for n,h in read(BASE/'manifest.json')['files'].items())
skip={'manifest.json','fixed_tiles.h','tail_tiles.h','pack_tiles.h','preparation-tests.txt','preparation_review.json','syntax-only-preparation.log'}
for p in WF.iterdir():
 if p.is_file() and p.name not in skip:(B/p.name).write_text(p.read_text().replace('block_major_driver_v1','compact_weight_prefetch_v1').replace('block-major-driver-v1','compact-weight-prefetch-v1').replace('compact_baseline_control','compact_no_prefetch').replace('compact_driver','compact_weight_pf16'))
for n in ['candidate.cpp','generate_fixed.py','generate_pack.py','generate_tail.py','PanelCopy.lean','proof_receipt.json','lean-toolchain']:(B/n).write_bytes((BASE/n).read_bytes())
c=read(B/'config.json')
for i,v in enumerate(c['variants']):
 v.pop('driver_reuse',None);v.update(prefetch=bool(i),weight_prefetch_channels=16 if i else 0,specialization='Primary compact M6/U4/fullC only; controlnoPF vs owned packed6 prefetch16channelsahead. Exact original compact helper; no rejected driver or overlap. Same packing/math/output/fence.')
c.update(diagnostic='compact_weight_prefetch_v1',study='One bounded packed-weight delivery hypothesis on exact91%compact input baseline.',scope='Primary-only weightprefetch; unchanged two-variant/full-five protocol. All recurring hints/guards/memoryeffects charged.',course_review='Current PEBS packed6weights1397 >30cycle samples,median42cycles,distributedthroughC. PF16 lead96idealcycles is onlyconditional arithmetic. Adds63000hints/call, may regress.',proof_source='proofs/block_major_input_v1/PanelCopy.lean',proof_scope='Reuse18checked map/lifetime/orderedFMA model; seven new boundedprefetch target/count lemmas and newmanualcorrespondence. No C++/ISA/performance proof.',preceding_verified_study='archives/experiments/40_block_major_driver/outcome.json',controls_predeclared='Exact533ab30d#1 primarybaseline plus historicalbd709f01#1; compact3 C192/C512,layout3 C80,f06d0752#0 S100 unchanged.')
c['protocol']['recurring_packing_policy']='Same409600validcopybytes and98368primaryworkspace; PFvariantadds63000boundedhints/call; allhint/guard/codegen/cleanup/fence coststimed, no recurringallocation.'
c['protocol']['loop_order_policy']='Both use original primary_layout compact helper,outer64/M6/U4/fullC/packed6/252+4. Only existing fixed_tile PFflag enabled in variant1. Ascending FP32FMA unchanged.'
c['protocol']['goal_policy']=c['goal_policy']='Require allsix primary cyclegains vs samecontextnoPF AND exact533ab30d#1; reporthistorical90%andfixedfourshapecontrols. Reprofile ifadvancing before stallmechanism claims. No sweep.'
p=B/'candidate.cpp';s=p.read_text();s=s.replace('template<bool Compact,bool Stream>','template<bool Compact,bool Stream,bool WeightPF=false>');start=s.index('inline void primary_layout');end=s.index('template<int C,int S,int O,int Mode>',start);block=s[start:end].replace('fixed_tile<6,true,4,C,XS,S,false,true,Stream>','fixed_tile<6,true,4,C,XS,S,WeightPF,true,Stream>');s=s[:start]+block+s[end:];s=s.replace('primary_layout<Mode==1,true>','primary_layout<true,true,Mode==1>').replace('primary_layout<Mode==1,false>','primary_layout<true,false,Mode==1>');s=s.replace('// Correspondence: proofs/panel_copy_overlap/cpp_correspondence.json.','// Correspondence: diagnostics/compact_weight_prefetch_v1/cpp_correspondence.json.').replace('// Correspondence: proofs/block_major_input_v1/cpp_correspondence.json.','// Correspondence: diagnostics/compact_weight_prefetch_v1/cpp_correspondence.json.');p.write_text(s)
proof='''import Std
/- Bounds/count model for primary owned packed6 PF16. Not an ISA or cache model. -/
namespace PrefetchBounds
def target (g k : Nat) := g*1536+(k+16)*6
 theorem target_in_owned_matrix (g k : Nat) (hg : g<42) (hk : k+16<256) : target g k < 64512 := by
  unfold target
  omega
 theorem target_in_own_group (g k : Nat) (hk : k+16<256) : g*1536 ≤ target g k ∧ target g k < (g+1)*1536 := by
  unfold target
  omega
 theorem enabled_iterations (j : Nat) (hj : j<60) : 4*j<256 ∧ 4*j+16<256 := by omega
 theorem disabled_tail (j : Nat) (hj : 60≤j) : ¬ 4*j+16<256 := by omega
 theorem enabled_counter (k : Nat) : (k+16<256 ↔ k/4<60) := by omega
 theorem line_margin (g j : Nat) (hg : g<42) (hj : j<60) : 15 ≤ target g (4*j) ∧ target g (4*j)+15 < 64512 := by
  unfold target
  omega
 theorem hint_budget : (400/16)*42*60=63000 := by omega
#print axioms target_in_owned_matrix
#print axioms target_in_own_group
#print axioms enabled_iterations
#print axioms disabled_tail
#print axioms enabled_counter
#print axioms line_margin
#print axioms hint_budget
end PrefetchBounds
'''
(B/'PrefetchBounds.lean').write_text(proof);assert not re.search(r'\b(sorry|admit|axiom)\b',proof)
lean=Path('/scratch/nmsharma/p2-lean-toolchain/lean-4.19.0-linux/bin/lean');version=subprocess.check_output([str(lean),'--version'],text=True);assert 'version 4.19.0' in version
out=R/'results'/('compact-weight-proof-check-'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+uuid.uuid4().hex[:8]);out.mkdir();(out/'PrefetchBounds.lean').write_text(proof);(out/'version.txt').write_text(version)
with (out/'proof-check.log').open('x') as f:r=subprocess.run([str(lean),str(B/'PrefetchBounds.lean')],stdout=f,stderr=subprocess.STDOUT)
text=(out/'proof-check.log').read_text();deps=re.findall(r'depends on axioms: \[([^]]*)\]',text);passed=r.returncode==0 and len(deps)==7 and 'warning:' not in text and all(set(x.split(', '))<={'propext','Classical.choice','Quot.sound'} for x in deps)
receipt={'passed':passed,'lean_version':version.strip(),'proof_sha256':sha(B/'PrefetchBounds.lean'),'theorem_roots':7,'dependencies':deps,'transcript_sha256':sha(out/'proof-check.log'),'lean_binary_sha256':sha(lean),'toolchain_archive_sha256':sha(lean.parents[2]/'lean-4.19.0-linux.tar.zst'),'output':str(out.relative_to(R)),'scope':'Owned hint address/count model; cacheline margin for float-aligned64Bline, not ISA correctness or performance'}
(out/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n');print('PROOF_RECEIPT',str(out),passed,flush=True);assert passed,'Preserve failed proof transcript'
(B/'prefetch_proof_receipt.json').write_text(json.dumps(receipt,indent=2)+'\n');c['prefetch_proof_sha256']=receipt['proof_sha256'];(B/'config.json').write_text(json.dumps(c,indent=2)+'\n')
p=B/'build.py';s=p.read_text();needle="    compiler = config['build']['compiler']";extra='''    hint_proof=s.read(HERE/'prefetch_proof_receipt.json')
    s.require(hint_proof['passed'] and hint_proof['proof_sha256']==config['prefetch_proof_sha256']==s.sha(HERE/'PrefetchBounds.lean'),'Prefetch proof identity mismatch')
    run(['/scratch/nmsharma/p2-lean-toolchain/lean-4.19.0-linux/bin/lean',str(HERE/'PrefetchBounds.lean')],'prefetch-proof-check.log')
    hint_text=(folder/'prefetch-proof-check.log').read_text()
    s.require(hint_text.count('depends on axioms:')==7 and 'sorryAx' not in hint_text and 'warning:' not in hint_text,'Prefetch proof check/audit failed')

''';assert needle in s;s=s.replace(needle,extra+needle);p.write_text(s)
(B/'cpp_correspondence.json').write_text(json.dumps({'state':'manual C++/model correspondence; native validation required','candidate_source_sha256':sha(B/'candidate.cpp'),'fixed_generator_sha256':sha(B/'generate_fixed.py'),'fixed_generator_identical_to_frozen91':sha(B/'generate_fixed.py')==sha(BASE/'generate_fixed.py'),'existing_model':'proofs/block_major_input_v1/PanelCopy.lean','new_model':'PrefetchBounds.lean','new_proof_sha256':receipt['proof_sha256'],'hint_address':'fixed_tile packed6 w+(k+16)*6 only ifk+16<ke; ke256,k0..252 step4; currentwbase=group*1536floats,g<42','bounds':'Seven lemmas check own group/matrix,valid60iterations/tailguard,cacheline margin,count63000; no dereference or performance model','arithmetic':'Hints do not change C++value dataflow; same generator/FMA calls/order/weights/input/bias/252+4/cleanup. Original18 modeltheorems apply; compiler/ISA is separate native obligation','scratch':'Original compact mapping/copy/readiness/lifetime unchanged,98368byteworkspace and409600validcopybytes perprimarycall','excluded':['Compiler/ISA proof','cache residency and causal stall share','floating-point environment changes','performance prediction']},indent=2)+'\n')
(B/'README.txt').write_text('One primary-only bounded packed6-weight PF16 trial on frozen533ab30d#1 compact baseline. Bothvariants original primary_layout, compact block-major input; only PFflag differs.63,000hints/call guardk+16<256, allcharged; same409600copybytes/98368workspace/M6/U4/fullC/252+4/FMAorder/NTguard/fallback/fence. Reuse18checked map/reduction model plus7newhintbounds/count lemmas. Allnew targetsource/proofgeneration, reproduction,compiler/target/assembly work ECE-only. Exactworking91%,historical90%andfourshapecontrols retained.24432guardsEACH/3053shapes/280numerics BEFORE3465batches/1215checks unchanged. No sweep/policy/replay.\n')
(B/'bottleneck_model.json').write_text(json.dumps({'one_hypothesis':'Bounded weight prefetch16channels ahead may improve distributed packed6 delivery; no speed prediction','profile':'archives/experiments/41_compact_weight_prefetch/profile_weight_analysis.json','conditional_ideal_lead_cycles':96,'hints_each_primarycall':63000,'known_risks':['extra instructions/branch/codegen','RFO/cache pollution or redundant fetch','sample selection/threshold uncertainty'],'prior_distinction':'OldM6U2/KC128/panel32 PF trial differs from currentM6U4/fullC/compactblockmajor'},indent=2)+'\n')
for ref in c['expected_current_controls']:
 q=R/ref['library'];assert sha(q)==ref['sha256'] and (q.parent.parent/'complete.json').exists()
for n in ['generate_fixed.py','generate_pack.py','generate_tail.py']:subprocess.run([sys.executable,str(B/n)],check=True)
for args,name in [(['g++','-std=c++17','-mavx2','-mfma','-fsyntax-only',str(B/'candidate.cpp')],'syntax-only-preparation.log'),([sys.executable,str(B/'test_preparation.py')],'preparation-tests.txt')]:
 with (B/name).open('x') as f:r=subprocess.run(args,stdout=f,stderr=subprocess.STDOUT)
 assert r.returncode==0,'Preserve failure '+name
assert 'Ran 28 tests' in (B/'preparation-tests.txt').read_text() and 'skipped=' not in (B/'preparation-tests.txt').read_text()
(B/'preparation_review.json').write_text(json.dumps({'state':'ECE_prepared_native_pending','all_new_source_generation_and_reproduction_on_ECE':True,'ECE_preparation_checks':28,'Mac_target_source_generation_reproduction_or_execution':False,'map_model_theorems_reused':18,'new_checked_hint_bounds_theorems':7,'planned_guards_each':24432,'guard_shapes':3053,'planned_numerics':280,'planned_batches':3465,'planned_outputchecks':1215,'math_and_copy_generators_identical_to_frozen91':all(sha(B/n)==sha(BASE/n) for n in ['generate_fixed.py','generate_pack.py','generate_tail.py'])},indent=2)+'\n')
files={p.name:sha(p) for p in B.iterdir() if p.is_file()};(B/'manifest.json').write_text(json.dumps({'diagnostic':'compact_weight_prefetch_v1','files':files},indent=2)+'\n');P=R/'results/compact-weight-prefetch-v1-tools.tar.gz'
with tarfile.open(P,'x:gz') as t:
 for p in B.iterdir():
  if p.is_file():t.add(p,arcname=str(p.relative_to(R)),recursive=False)
Path(str(P)+'.sha256').write_text(sha(P)+'  '+P.name+'\n');print(json.dumps({'passed':True,'package':str(P),'sha256':sha(P),'files':len(files)+1,'proof_check':str(out)},indent=2))
