"""Stage exactly one input-layout intervention; all generated constraints stay ECE-only."""
from pathlib import Path
import hashlib,json,shutil,tarfile,subprocess
R=Path(__file__).resolve().parents[1];B=R/'diagnostics/block_major_input_v1';B.mkdir();A=R/'archives/experiments/38_block_major_input_packing'
assert json.loads((R/'archives/experiments/37_overlap_regression_profile/precise_loads/verification.json').read_text())['passed']
skip={'manifest.json','fixed_tiles.h','tail_tiles.h','pack_tiles.h','preparation_review.json','preparation-tests.txt','syntax-only-preparation.log','proof_receipt.json','PanelCopy.lean','lean-toolchain'}
for p in (R/'diagnostics/lean_overlap_v2').iterdir():
 if p.is_file() and p.name not in skip:(B/p.name).write_text(p.read_text().replace('lean_overlap_v2','block_major_input_v1').replace('lean-overlap-v2','block-major-input-v1'))
for n in ['PanelCopy.lean','lean-toolchain','proof_receipt.json']:shutil.copy2(R/'proofs/block_major_input_v1'/n,B/n)
for n in ['candidate.cpp','generate_pack.py','generate_fixed.py','generate_tail.py']:shutil.copy2(R/'diagnostics/stall_store_v1'/n,B/n)
c=json.loads((B/'config.json').read_text());names=['nt_copy_control','nt_block_major'];old=[v['name'] for v in c['variants']]
for i,v in enumerate(c['variants']):
 v.update(name=names[i],double_buffer_overlap=False,block_major_input=bool(i),pack_stride=16 if i else 80,specialization='Primary only; same outer64, M6/U4/fullC/packed6/252+4/NTguard/SFENCE; baseline source traversal and four-row grouping. Only scratch destination layout and compute addresses differ.')
for case in c['cases']:case['operations']=[dict(zip(old,names)).get(x,x) for x in case['operations']]
c.update(diagnostic='block_major_input_v1',study='One profile-driven single-buffer within-panel block-major input layout.',scope='Full-five public calls; primary-only layout change. Same35capture validation; no adoption.',preceding_verified_study='archives/experiments/37_overlap_regression_profile/precise_loads/verification.json',proof_source='proofs/block_major_input_v1/PanelCopy.lean',proof_sha256=hashlib.sha256((B/'PanelCopy.lean').read_bytes()).hexdigest(),proof_scope='18 checked model theorems, manual C++ correspondence; not C++/ISA/performance proof.',course_review='Four spatial blocks within outer64; each C256x16 contiguous16KiB; source traversal unchanged k+=4 then s+=16 with eight vector loads before eight stores. Full panel copied before compute.')
c.pop('workflow_correction',None)
c['protocol']['recurring_packing_policy']='409600validbytes copied everyprimarycall, allcopy/setup/252+4output/fence timed. No percallallocation. Both variants retain baselineC96+16 scratch (98368bytes primary).'
c['protocol']['context_policy']='Two new variants share exact baseline-sized context and output; frozencontrols use separate contexts. No internaladdress equality assumed.'
c['protocol']['loop_order_policy']='Retained singlebuffer fullpanelcopy, outer64/M6/U4/fullC/packed6/252+4, orderedFP32FMA. Only destination mapping and corresponding compute addressing change.'
c['protocol']['goal_policy']=c['goal_policy']='Allsix aligned medians decide primary90/95 and allfive>80. Require pairedgain over new samecontextcontrol and exact frozenbd709f01variant1 before advancing; no adoption.'
(B/'config.json').write_text(json.dumps(c,indent=2)+'\n')
p=B/'candidate.cpp';s=p.read_text();i=s.index('template<int C,int S,int O,int Mode>')
fn='''// Correspondence: proofs/block_major_input_v1/cpp_correspondence.json.
template<bool Compact,bool Stream> static __attribute__((always_inline)) inline void primary_layout(P5Context&a,const float*x,float*y){
 constexpr int C=256,S=400,XS=Compact?16:80;
 float*packed=a.panel_data();
 for(int p0=0;p0<S;p0+=64){
  const int width=std::min(64,S-p0);
  if constexpr(Compact){if(width==64)pack_block_major<64>(x+p0,packed);else pack_block_major<16>(x+p0,packed);}
  else{if(width==64)pack_four_rows<64>(x+p0,packed);else pack_four_rows<16>(x+p0,packed);}
  for(int s=0;s<width;s+=16){
   const float*in=Compact?packed+(size_t)(s/16)*C*16:packed+s;
   for(int o=0;o<252;o+=6)
    fixed_tile<6,true,4,C,XS,S,false,true,Stream>(in,a.wp6.data()+(size_t)(o/6)*C*6,a.b.data()+o,y+(size_t)o*S+p0+s,0,C);
   apply_fresh<4,2>(in,a.w.data()+(size_t)252*C,a.b.data()+252,y+(size_t)252*S+p0+s,C,XS,S,0,C,true);
  }
 }
}
'''
s=s[:i]+fn+s[i:];start=s.index(' if constexpr(C==256&&S==400&&O==256){',s.index('template<int C,int S,int O,int Mode>'));end=s.index(' else if constexpr(C==384',start)
s=s[:start]+''' if constexpr(C==256&&S==400&&O==256){
  if(((uintptr_t)y&63)==0){primary_layout<Mode==1,true>(a,x,y);_mm_sfence();return;}
  primary_layout<Mode==1,false>(a,x,y);
 }
'''+s[end:];p.write_text(s)
p=B/'generate_pack.py';s=p.read_text();s=s.replace("a+=[' }','}'];return '\\n'.join(a)+'\\n'","a+=[' }','}'];baseline='\\n'.join(a)+'\\n';compact=baseline.replace('pack_four_rows','pack_block_major').replace('dst+(k+','dst+(s/16)*256*16+(k+').replace(')*80+s+',')*16+');return baseline+compact")
# The generated compact destination is block*4096+(k+r)*16+v*8.
assert 'compact=baseline.replace' in s;p.write_text(s)
# Restore baseline-size accounting in every copied workflow fixture/guard/analyzer.
for name in ['analyze.py','test_preparation.py','guard.cpp']:
 p=B/name;s=p.read_text();s=s.replace("case['C']*(160 if (case['C'],case['S'],case['O'])==(256,400,256) else 96)","case['C']*96").replace("x.shape[1]*(160 if (x.shape[1],x.size//x.shape[1],w.shape[0])==(256,400,256) else 96)","x.shape[1]*96").replace('(size_t)C*((C==256&&S==400&&O==256)?160:96)','(size_t)C*96').replace('nt_copy_compute_overlap','nt_block_major');p.write_text(s)
p=B/'test_preparation.py';s=p.read_text();start=s.index('    def test_concrete_overlap_schedule_and_scratch_lifetime(self):');end=s.index('    def test_primary_unroll_exact_coverage_and_order(self):',start)
s=s[:start]+'''    def test_block_major_exact_mapping_copy_order_and_readiness(self):
        for salt in [0,1000000]:
            seen=[]
            for p0 in range(0,400,64):
                width=min(64,400-p0);packed=[-1]*(256*96+16);source_order=[]
                for k in range(0,256,4):
                    for s in range(0,width,16):
                        for r in range(4):
                            for v in range(2):
                                for lane in range(8):
                                    pos=s+v*8+lane;src=(k+r)*400+p0+pos;dst=(s//16*256+k+r)*16+v*8+lane
                                    self.assertLess(dst,16384);self.assertEqual(packed[dst],-1);packed[dst]=src+salt
                                    source_order.append(src);seen.append(src)
                for k in range(256):
                    for s in range(width):self.assertEqual(packed[((s//16)*256+k)*16+s%16],k*400+p0+s+salt)
                self.assertTrue(all(x==-1 for x in packed[256*width:]))
                self.assertEqual(len(source_order),256*width)
            self.assertEqual(sorted(seen),list(range(256*400)));self.assertEqual(len(seen)*4,409600)

'''+s[end:];p.write_text(s)
p=B/'build.py';p.write_text(p.read_text().replace("count('depends on axioms:')==10","count('depends on axioms:')==18"))
(B/'README.txt').write_text('One primary-only singlebuffer block-major input layout. Retained outer64/M6/U4/fullC/packed6/252+4/bias/ascendingFP32FMA/NTalignmentguard/cachedfallback/SFENCE. Both variants baseline98368byteworkspace. All409600validcopybytes timed. Baseline source traversal/fourrowgrouping/eightloads-before-stores retained; destination block4096floats+k16+lane and computeXS16. No overlap, prefetch or parametersweep. Fresh24432guardsEACH/3053shapes/280numerics BEFORE3465batches/1215checks under unchangedprotocol. ECE-only generation/execution/assembly/inspection.18 Lean modeltheorems with manualcorrespondence; not C++/ISA/performanceproof. No adoption/replay.\n')
(B/'bottleneck_model.json').write_bytes((A/'preimplementation_hypothesis.json').read_bytes())
s=(R/'diagnostics/prepare_lean_overlap_guard_fix_ece.py').read_text().replace('lean_overlap_v2','block_major_input_v1').replace('lean-overlap-v2','block-major-input-v1').replace('proofs/panel_copy_overlap','proofs/block_major_input_v1').replace('2026-10-30','2026-10-31')
(R/'diagnostics/prepare_block_major_input_ece.py').write_text(s)
# Pure harness checks only. Generated constraints are not invoked on Mac.
with (A/'local-preparation-tests.txt').open('x') as f:r=subprocess.run(['/Users/nikms/miniconda3/envs/dimensionalityreduction/bin/python',str(B/'test_preparation.py')],stdout=f,stderr=subprocess.STDOUT)
assert r.returncode==0,(A/'local-preparation-tests.txt')
P=A/'local_preparation_sources.tar.gz'
with tarfile.open(P,'x:gz') as t:
 for p in B.iterdir():
  if p.is_file():t.add(p,arcname=str(p.relative_to(R)),recursive=False)
 p=R/'diagnostics/prepare_block_major_input_ece.py';t.add(p,arcname=str(p.relative_to(R)),recursive=False)
print(P)
