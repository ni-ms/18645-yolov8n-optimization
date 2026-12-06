"""One corrective copy-loop unroll test following measured prefetch costs."""
from pathlib import Path
import hashlib,json,tarfile
R=Path(__file__).resolve().parents[1];old=R/'diagnostics/copy_prefetch_v1';b=R/'diagnostics/copy_prefetch_v2';b.mkdir();skip={'manifest.json','fixed_tiles.h','tail_tiles.h','pack_tiles.h','preparation_review.json','preparation-tests.txt','syntax-only-preparation.log'}
for p in old.iterdir():
 if p.is_file() and p.name not in skip:(b/p.name).write_text(p.read_text().replace('copy_prefetch_v1','copy_prefetch_v2').replace('copy-prefetch-v1','copy-prefetch-v2'))
p=b/'config.json';c=json.loads(p.read_text());names=[v['name'] for v in c['variants']];new=['prefetch_loop_control','prefetch_spatial_unroll']
for i,v in enumerate(c['variants']):v.update(name=new[i],copy_prefetch_rows=16,copy_spatial_unroll=bool(i),specialization='Both retain bounded16-rowT0prefetch/6000hints,NToutput+fence/four-rowcopy/M6/U4/252+4. Only compile-time unrolling of up-to4 spatial copy chunks differs; no FMA reorder.')
for case in c['cases']:
 case['operations']=[dict(zip(names,new)).get(n,'frozen_prefetch_previous' if n=='frozen_unroll_best' else n) for n in case['operations']];case['unroll_variant_id']=1 if case['C']==256 else 0
c['frozen_unroll']={'library':'results/raw/copy-prefetch-v1-run-20261031T055437Z-3816933-d1e61e97/build/libpanel5_candidate.so','sha256':'f06d075262d90f995c4acedd61e0ae59c3bd172bc1186679b3dc2b12c0ecd78b','variant_count':2};c['frozen_operation_families']['frozen_prefetch_previous']='unroll'
prior=json.loads((R/'archives/experiments/33_profile_driven_copy_prefetch/matched_five_shape_synthesis.json').read_text());c['expected_current_controls']=[{'case_id':x['case_id'],**x['exact_identity']} for x in prior['cases']]
c['goal_policy']='Allsix aligned medians per shape; primary90/95 and allfive>80 in one frame, exact prior NTwinner and latest other-shape controls retained.';c['protocol']['goal_policy']=c['goal_policy']
c['study']='Correct measured copy-prefetch overhead: V1 reduces pending events32–35% but adds18.6kinstructions and gives mixed full-call timing. Compare source-equivalentPFloop to explicitly spatial-unrolledPF with same6000hints and unchangedcompute.'
c['scope']='FIVE-SHAPE complete public-call experiment, primary-only corrective implementation; full35 numerical gates before timing, no policy adoption.'
c['course_review']='Keep16-rowprefetch and hint target/order, explicitly unroll1/4 spatial chunks and evaluate bounds once per row group. Target additional copy loop/address work identified by counters; static instruction count does not predict runtime.'
c['preceding_verified_study']='archives/experiments/34_copy_prefetch_followup/instruction_cost_comparison.json';c['controls_predeclared']='Primary exactNTbd709f01variant1 via frozen_store_previous. Prior PFf06d0752variant1 primary and latestS100f06variant0 via frozen_prefetch_previous; compact/layout current other shapes unchanged.'
c['protocol']['recurring_packing_policy']='Both primary variants execute6000boundedT0hints andcopy409600validbytes/call, same footprint/no allocation; all inside publiccall withNT fence. Only spatial copy-loop unrolling differs.'
p.write_text(json.dumps(c,indent=2)+'\n')
for p in b.glob('*.py'):
 if p.name not in ['config.json']:p.write_text(p.read_text().replace('frozen_unroll_best','frozen_prefetch_previous').replace("references={'nt_copy_prefetch16':'nt_copy_control'}","references={'prefetch_spatial_unroll':'prefetch_loop_control'}"))
p=b/'candidate.cpp';s=p.read_text().replace('int CopyAhead=0>','int CopyAhead=0,bool CopyFlat=false>').replace('pack_four_rows<64,CopyAhead>','pack_four_rows<64,CopyAhead,CopyFlat>').replace('pack_four_rows<16,CopyAhead>','pack_four_rows<16,CopyAhead,CopyFlat>').replace('true,true,(Mode==1?16:0)>','true,true,16,(Mode==1)>').replace('true,false,(Mode==1?16:0)>','true,false,16,(Mode==1)>');p.write_text(s)
# Generator emits the identity register constraints and intrinsic source onECE only.
(b/'generate_pack.py').write_text('''"""ECE-only source generator: same bounded prefetches, explicit spatial chunks."""
from pathlib import Path
import os
def chunk(s,prefetch):
 a=[]
 if prefetch:
  for r in range(4):a.append(f'   __builtin_prefetch(src+(k+Ahead+{r})*400+{s},0,3);')
 for r in range(4):
  for v in range(2):a.append(f'   __m256 x{r}_{v}=_mm256_loadu_ps(src+(k+{r})*400+{s}+{v*8});')
 operands=','.join('"+x"(x%d_%d)'%(r,v) for r in range(4) for v in range(2));a.append('   asm volatile("" : '+operands+');')
 for r in range(4):
  for v in range(2):a.append(f'   _mm256_store_ps(dst+(k+{r})*80+{s}+{v*8},x{r}_{v});')
 return a
def source():
 assert os.uname().sysname=='Linux' and os.uname().nodename.split('.')[0]=='ece006','ECEonly'
 a=['#pragma once','#include <immintrin.h>','template<int Width,int Ahead=0,bool Flat=false> static __attribute__((noinline)) void pack_four_rows(const float* __restrict__ src,float* __restrict__ dst){',' static_assert((Width==16||Width==64)&&(Ahead==0||Ahead==16),"predeclared geometry");',' for(int k=0;k<256;k+=4){','  if constexpr(Flat){','   if constexpr(Ahead>0){if(k+Ahead<256){']
 for s in range(0,64,16):a+=[f'   if constexpr(Width>{s}){{']+chunk(str(s),True)+['   }']
 a+=['   }else{']
 for s in range(0,64,16):a+=[f'   if constexpr(Width>{s}){{']+chunk(str(s),False)+['   }']
 a+=['   }}else{']
 for s in range(0,64,16):a+=[f'   if constexpr(Width>{s}){{']+chunk(str(s),False)+['   }']
 a+=['   }','  }else{','   for(int s=0;s<Width;s+=16){','    if constexpr(Ahead>0)if(k+Ahead<256){']
 for r in range(4):a.append(f'     __builtin_prefetch(src+(k+Ahead+{r})*400+s,0,3);')
 a+=['    }']+chunk('s',False)+['   }','  }',' }','}'];return '\\n'.join(a)+'\\n'
if __name__=='__main__':(Path(__file__).parent/'pack_tiles.h').write_text(source())
''')
p=b/'test_preparation.py';s=p.read_text();needle='        self.assertEqual((6*64+16)*256*4,409600)';assert needle in s;s=s.replace(needle,needle+'''
        for width in [16,64]:
            rolled=[(k,s,r,v) for k in range(0,256,4) for s in range(0,width,16) for r in range(4) for v in range(2)]
            flat=[(k,s,r,v) for k in range(0,256,4) for s in [0,16,32,48] if s<width for r in range(4) for v in range(2)]
            self.assertEqual(flat,rolled)
''');p.write_text(s)
(b/'README.txt').write_text('Corrective source-copy unroll test after V1 prefetch lowers pending stalls32–35% but adds18.6kinstructions and mixedtiming. Both variants retain same16-rowT0prefetch/6000hints, four-rowcopy409600validbytes,NTmainoutput+per-callSFENCE,M6/U4/fullC/panel64/stride80/252+4. Variant0 has original spatial copy loop;variant1 emits1/4 compile-time spatial chunks with one bounds test per row group. Same source/destination order and hint targets;allcosts charged,no allocation or FMA reassociation. Fresh24432-call optimized/sanitizer EACH/3053shapes,280numerics/35captures before3465batches/1215checks,3process/2aligned/+16/7rounds/anchors/min50ms. Exact priorNTwinner, priorPF and latest S100f06control retained, other shape controls unchanged. Source/register-constraint/assembly generation and inspectionECE-only. No speedup/95% promise, no policy adoption.\n')
(b/'bottleneck_model.json').write_text(json.dumps({'state':'untested corrective source-loop hypothesis','evidence':'archives/experiments/34_copy_prefetch_followup/instruction_cost_comparison.json','previous_extra_instructions_per_call_range':[18554.199,18598.012],'previous_pending_stall_event_reduction_range':[.318172,.348569],'prior_full_call_cycle_reduction_range':[-.000650995,.001780241],'change':'Preserve same6000prefetchhints and sourcecopy order; explicitly unroll spatial copy chunks and hoist shared bounds condition. No compute change.','limits':'More static code can hurt frontend; fewer instructions need not reduce cycles. Full matched timing decides.'},indent=2)+'\n')
a=R/'archives/experiments/35_copy_prefetch_spatial_unroll';a.mkdir();p=a/'local_preparation_sources.tar.gz'
with p.open('xb') as f,tarfile.open(fileobj=f,mode='w:gz') as t:
 for q in sorted(b.iterdir()):
  if q.is_file():t.add(q,arcname=str(q.relative_to(R)),recursive=False)
Path(str(p)+'.sha256').write_text(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.name+'\n')
s=(R/'diagnostics/prepare_copy_prefetch_ece.py').read_text().replace('copy_prefetch_v1','copy_prefetch_v2').replace('copy-prefetch-v1','copy-prefetch-v2');(R/'diagnostics/prepare_copy_prefetch_unroll_ece.py').write_text(s)
print(hashlib.sha256(p.read_bytes()).hexdigest())
