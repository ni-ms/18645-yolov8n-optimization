"""Prepare one evidence-driven copy-loop scheduling test; source/assembly generation ECE-only."""
from pathlib import Path
import hashlib,json,tarfile
R=Path(__file__).resolve().parents[1];old=R/'diagnostics/primary_direct_v1';b=R/'diagnostics/primary_packbatch_v1';assert not b.exists();b.mkdir()
skip={'manifest.json','fixed_tiles.h','tail_tiles.h','preparation_review.json','preparation-tests.txt','syntax-only-preparation.log'}
for p in old.iterdir():
 if p.is_file() and p.name not in skip:(b/p.name).write_text(p.read_text().replace('primary_direct_v1','primary_packbatch_v1').replace('primary-direct-v1','primary-packbatch-v1'))
c=json.loads((b/'config.json').read_text());oldnames=[v['name'] for v in c['variants']]
for i,v in enumerate(c['variants']):v.update(name=['packed_u4_control','packed_u4_copy4rows'][i],pack_stride=80,direct_input=False,copy_batch_rows=4 if i else 1,specialization='Primary copy-loop scheduling only; compute retains M6/U4/fullC/stride80/252+4 and packed6 weights')
case=c['cases'][0];mapping=dict(zip(oldnames,[v['name'] for v in c['variants']]));case['operations']=[mapping.get(x,x) for x in case['operations']]
c['frozen_unroll']={'library':'results/raw/primary-direct-v1-run-20261031T024547Z-3701144-d49bd822/build/libpanel5_candidate.so','sha256':'831bc7ee872bc7f050e8e93f733d4e4f2e0e34143301924265b43ae6ef8d7dd5','variant_count':2}
c['preceding_verified_study']='archives/experiments/24_profile_driven_direct/primary-direct-v1-summary-export-20261031T024937Z/verification.json'
c['study']='Profile-driven copy-loop scheduling screen: direct input lost3.03-3.25% cycles, retain stride80 packing and test four independent rows/load grouping. No predicted gain.'
c['course_review']='One copy-loop intervention; hardware stalls overlap and sampled copy cost is not a guaranteed removable fraction.'
c['protocol']['loop_order_policy']='Compute unchanged M6/U4/fullC/252+4/panel64/stride80. Current per-row copy versus four-row64-byte chunks with eight live vector values; register-only compiler barrier generated onECE.'
c['protocol']['recurring_packing_policy']='Both variants copy every valid input once each call; neither reads padding. Four-row copy is inside public call; all call overhead and emitted moves charged. Same fixed context storage.'
(b/'config.json').write_text(json.dumps(c,indent=2)+'\n')
p=b/'candidate.cpp';s=p.read_text().replace('#include "tail_tiles.h"','#include "tail_tiles.h"\n#include "pack_tiles.h"').replace('bool Direct=false>','bool Direct=false,bool Batch=false>')
a=s.index('  if constexpr(!Chunk&&!Direct){for(int k=0;k<C;++k){int s=0;');z=s.index('  for(int kb=0;kb<C;kb+=KC)',a)
s=s[:a]+'''  if constexpr(!Chunk&&!Direct){
   if constexpr(Batch){static_assert(C==256&&S==400&&PS==80,"exact primary pack geometry");
    if(width==64)pack_four_rows<64>(x+p0,packed);else pack_four_rows<16>(x+p0,packed);
   }else{for(int k=0;k<C;++k){int s=0;
    for(;s<=width-8;s+=8)_mm256_store_ps(packed+(size_t)k*PS+s,_mm256_loadu_ps(x+(size_t)k*S+p0+s));
    for(;s<width;++s)packed[(size_t)k*PS+s]=x[(size_t)k*S+p0+s];
   }}
  }
'''+s[z:]
oldcall='chunk_driver<C,S,O,6,4,0,false,false,64,80,false,false,false,false,(Mode==1)>(a,x,y);';assert oldcall in s;s=s.replace(oldcall,'chunk_driver<C,S,O,6,4,0,false,false,64,80,false,false,false,false,false,(Mode==1)>(a,x,y);');p.write_text(s)
p=b/'analyze.py';s=p.read_text().replace("references={'direct_u4':'packed_u4_control'}","references={'packed_u4_copy4rows':'packed_u4_control'}");p.write_text(s)
(b/'generate_pack.py').write_text('''"""ECE-only intrinsic/register-constraint source generation, never run on Mac."""
from pathlib import Path
import os
def source():
 assert os.uname().sysname=='Linux' and os.uname().nodename.split('.')[0]=='ece006','ECE only'
 a=['#pragma once','#include <immintrin.h>','template<int Width> static __attribute__((noinline)) void pack_four_rows(const float* __restrict__ src,float* __restrict__ dst){',' static_assert(Width==16||Width==64,"valid primary panel widths");',' for(int k=0;k<256;k+=4)for(int s=0;s<Width;s+=16){']
 for r in range(4):
  for v in range(2):a.append(f'  __m256 x{r}_{v}=_mm256_loadu_ps(src+(k+{r})*400+s+{v*8});')
 operands=','.join('"+x"(x%d_%d)'%(r,v) for r in range(4) for v in range(2))
 a.append('  asm volatile("" : '+operands+');')
 for r in range(4):
  for v in range(2):a.append(f'  _mm256_store_ps(dst+(k+{r})*80+s+{v*8},x{r}_{v});')
 a+=[' }','}'];return '\\n'.join(a)+'\\n'
if __name__=='__main__':(Path(__file__).parent/'pack_tiles.h').write_text(source())
''')
p=b/'test_preparation.py';s=p.read_text().replace('import generate_tail','import generate_tail\nimport generate_pack')
s=s.replace("self.assertEqual((runner.HERE/'tail_tiles.h').read_text(),generate_tail.source())","self.assertEqual((runner.HERE/'tail_tiles.h').read_text(),generate_tail.source())\n        self.assertEqual((runner.HERE/'pack_tiles.h').read_text(),generate_pack.source())")
needle='    def test_primary_unroll_exact_coverage_and_order(self):'
test='''    def test_four_row_copy_matches_valid_only_reference(self):
        C,S,PS=256,400,80
        source=list(range(C*S))
        for p in range(0,S,64):
            width=min(64,S-p);dest=[None]*(C*PS);seen=set()
            for k in range(0,C,4):
                for s in range(0,width,16):
                    for r in range(4):
                        for lane in range(16):
                            ix=(k+r)*S+p+s+lane;iy=(k+r)*PS+s+lane
                            self.assertNotIn(ix,seen);seen.add(ix);dest[iy]=source[ix]
            self.assertEqual(len(seen),C*width)
            for k in range(C):
                self.assertEqual(dest[k*PS:k*PS+width],source[k*S+p:k*S+p+width])
                self.assertTrue(all(x is None for x in dest[k*PS+width:(k+1)*PS]))

''';s=s.replace(needle,test+needle);p.write_text(s)
(b/'README.txt').write_text('Profile-driven PRIMARY-ONLY copy scheduling screen. Two variants retain full input packing and identical M6/U4/fullC/stride80/252+4 math: per-row baseline versus four-row copy with eight vector loads before stores. Copy helper noinline; empty register-only barrier and header generated entirely onECE; all moves/call costs charged. Same valid input copy bytes409600/call, no padding reads. Source25 predecessor direct input lost3.03-3.25%; this is a different same-layout copy hypothesis, no promised gain. All35 numerical gates and3053 guard shapes retained; other four timings not measured. No all-five/policy claim.\n')
(b/'bottleneck_model.json').write_text(json.dumps({'state':'profile-driven untested scheduling hypothesis','cycle_samples_copy_loop_percent':[4.957072358,5.7673278],'direct_input_screen_cycle_regression_percent':[3.03502767068107,3.2503805496042],'source_register_budget_copy_helper':8,'recurring_valid_input_copy_bytes_both_variants':409600,'limits':'Counters overlap and sampled instruction locations are not latency charges. Eight source vector values do not prove emitted allocation/spill behavior. Full native checks/whole-call replicated timing required.'},indent=2)+'\n')
base=R/'archives/experiments/25_profile_driven_packbatch';base.mkdir();p=base/'local_preparation_sources.tar.gz'
with p.open('xb') as f,tarfile.open(fileobj=f,mode='w:gz') as t:
 for q in sorted(b.iterdir()):
  if q.is_file():t.add(q,arcname=str(q.relative_to(R)),recursive=False)
Path(str(p)+'.sha256').write_text(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.name+'\n')
s=(R/'diagnostics/prepare_primary_direct_ece.py').read_text().replace('primary_direct_v1','primary_packbatch_v1').replace('primary-direct-v1','primary-packbatch-v1').replace("['generate_fixed.py','generate_tail.py']","['generate_fixed.py','generate_tail.py','generate_pack.py']").replace('Ran 25 tests','Ran 26 tests').replace("'ECE_preparation_checks':25","'ECE_preparation_checks':26").replace("'Mac_preparation_checks_passed':24","'Mac_preparation_checks_passed':25")
(R/'diagnostics/prepare_primary_packbatch_ece.py').write_text(s)
print(json.dumps({'draft_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'two_variant_primary_screen':True,'source_generators_not_executed_on_Mac':True},indent=2))
