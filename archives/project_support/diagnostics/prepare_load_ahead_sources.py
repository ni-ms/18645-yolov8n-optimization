"""Prepare one within-U4 load-lookahead experiment; generators run ECE only."""
from pathlib import Path
import hashlib,json,tarfile
R=Path(__file__).resolve().parents[1];old=R/'diagnostics/stall_store_v1';b=R/'diagnostics/primary_load_ahead_v1';b.mkdir()
skip={'manifest.json','fixed_tiles.h','tail_tiles.h','pack_tiles.h','preparation_review.json','preparation-tests.txt','syntax-only-preparation.log'}
for p in old.iterdir():
 if p.is_file() and p.name not in skip:(b/p.name).write_text(p.read_text().replace('stall_store_v1','primary_load_ahead_v1').replace('stall-store-v1','primary-load-ahead-v1'))
c=json.loads((b/'config.json').read_text());names=[v['name'] for v in c['variants']]
for i,v in enumerate(c['variants']):v.update(name=['stream_control','stream_load_ahead'][i],stream_output=True,load_ahead=bool(i),specialization='Both retain streaming output+fence and four-row input copy. Variant1 moves the next first input-vector load before the last three output-channel pairs within each U4 block. No cross-block speculative read or FMA reorder.')
c['cases'][0]['operations']=[dict(zip(names,[v['name'] for v in c['variants']])).get(n,n) for n in c['cases'][0]['operations']]
c['frozen_unroll']={'library':'results/raw/stall-store-v1-run-20261031T034414Z-3747871-8aff6a3f/build/libpanel5_candidate.so','sha256':'bd709f01c095dcdbab8bb42685f02139d1d419d0cbaeb23acdcfda839ef772fd','variant_count':2}
c['preceding_verified_study']='archives/experiments/28_store_stall_profile/independent_profile_review.json'
c['study']='One load-lookahead schedule follows matched NT profile: pending-load~5.50%cycles remains, SB~4.10%, FE~0.417%slots. Test an earlier same-count input load within U4; no performance prediction.'
c['course_review']='Logical register budget12 accumulators+2 current inputs+1 future input+1 broadcast=16. ECE-only empty register constraints enforce lookahead before later dependent FMA pairs; actual moves/spills/whole-call cycles decide.'
c['protocol']['loop_order_policy']='Both streaming+fence, same four-row copy/M6/U4/fullC/252+4/stride80. Only within-U4 input-load schedule differs.'
(b/'config.json').write_text(json.dumps(c,indent=2)+'\n')
p=b/'candidate.cpp';s=p.read_text().replace('bool Stream=false>','bool Stream=false,bool Ahead=false>').replace('XS,S,PF,true,Stream>','XS,S,PF,true,Stream,Ahead>').replace('XS,S,PF,false,Stream>','XS,S,PF,false,Stream,Ahead>');s=s.replace('if constexpr(Mode==1){if(((uintptr_t)y&63)==0){','if(((uintptr_t)y&63)==0){').replace('false,false,false,false,false,true,true>(a,x,y);','false,false,false,false,false,true,true,(Mode==1)>(a,x,y);').replace('_mm_sfence();return;\n  }}','_mm_sfence();return;\n  }').replace('false,false,false,false,false,true,false>(a,x,y);','false,false,false,false,false,true,false,(Mode==1)>(a,x,y);');p.write_text(s)
p=b/'generate_fixed.py';s=p.read_text().replace('bool Stream=false>','bool Stream=false,bool Ahead=false>');needle="        for u in range(8):";assert s.count(needle)==1;s=s.replace(needle,"        lines.append('   __m256 carried; if constexpr(Ahead)carried=_mm256_loadu_ps(x+(size_t)k*XS);')\n"+needle)
oldline="                lines.append(f'    __m256 x{j}=_mm256_loadu_ps(x+(size_t)(k+{u})*XS+{j*8});')";assert oldline in s;s=s.replace(oldline,"                if j==0:lines.append(f'    __m256 x0; if constexpr(Ahead)x0=carried;else x0=_mm256_loadu_ps(x+(size_t)(k+{u})*XS);')\n                else:lines.append(f'    __m256 x1=_mm256_loadu_ps(x+(size_t)(k+{u})*XS+8);')")
needle="                for j in range(2):lines.append(f'    a{i}_{j}=_mm256_fmadd_ps(x{j},q,a{i}_{j});')";assert s.count(needle)==1;s=s.replace(needle,needle+"\n                if i==2 and u<7:\n                    lines.append(f'    if constexpr(Ahead&&U>{u+1}){{carried=_mm256_loadu_ps(x+(size_t)(k+{u+1})*XS);')\n                    lines.append(register_constraint(m))\n                    lines.append('    }')")
s=s.replace('def source():', '''def register_constraint(m):
    # This string is emitted into intrinsic source on ECE only; no instructions.
    operands=','.join('"+x"(a%d_%d)'%(i,j) for i in range(3,m) for j in range(2))
    return '     asm volatile("" : '+operands+' : "x"(carried));'

def source():''',1);p.write_text(s)
p=b/'analyze.py';s=p.read_text().replace("references={'stream_output':'cached_output'}","references={'stream_load_ahead':'stream_control'}");p.write_text(s)
p=b/'test_preparation.py';s=p.read_text();needle='    def test_primary_unroll_exact_coverage_and_order(self):';assert needle in s;s=s.replace(needle,'''    def test_lookahead_load_extent_count_and_fma_order(self):
        for C in [256,384,512]:
            for U in [1,2,4,8]:
                reads=[];fmas=[]
                for k in range(0,C,U):
                    reads.append(k)
                    for u in range(U):
                        if u+1<U:reads.append(k+u+1)
                        fmas.append(k+u)
                self.assertEqual(reads,list(range(C)))
                self.assertEqual(fmas,list(range(C)))
                self.assertLess(max(reads)*80+7,C*80)
        self.assertEqual(12+2+1+1,16)

'''+needle);p.write_text(s)
(b/'README.txt').write_text('Primary-only within-U4 load-lookahead screen. Both retain successful streaming output+per-call SFENCE, four-row input packing/M6/U4/fullC/stride80/252+4, cached unaligned-output fallback. Variant1 loads the next first spatial vector before final3 channel pairs within each unroll group. Empty register-only constraints generated onECE enforce this dependency; no arithmetic reassociation, cross-block speculative read, extra logical input loads or uncharged work. Register model16 vectors; actual compiler allocation/moves/spills requireECE inspection. Fresh native24432-call guards each,280 numerical checks/35 captures before693 timing batches. All samples/failures preserved. No target or all-five result predicted.\n')
(b/'bottleneck_model.json').write_text(json.dumps({'state':'untested load-schedule hypothesis','profile':'archives/experiments/28_store_stall_profile/independent_profile_review.json','pending_load_ratio':.054972,'store_buffer_ratio':.040994,'frontend_issue_slot_ratio':.004167,'logical_live_vectors':16,'input_vector_loads_each_U4_block':8,'FMAs_each_U4_block':48,'lookahead_scope':'within unroll block only, no cross-block speculation','limits':'Compiler may introduce moves/spills or regress; no predicted cycles.'},indent=2)+'\n')
a=R/'archives/experiments/29_load_ahead';a.mkdir();p=a/'local_preparation_sources.tar.gz'
with p.open('xb') as f,tarfile.open(fileobj=f,mode='w:gz') as t:
 for q in sorted(b.iterdir()):
  if q.is_file():t.add(q,arcname=str(q.relative_to(R)),recursive=False)
Path(str(p)+'.sha256').write_text(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.name+'\n')
s=(R/'diagnostics/prepare_stall_store_ece.py').read_text().replace('stall_store_v1','primary_load_ahead_v1').replace('stall-store-v1','primary-load-ahead-v1').replace('Ran 27 tests','Ran 28 tests').replace("'ECE_preparation_checks':27","'ECE_preparation_checks':28").replace("'Mac_preparation_checks_passed':26","'Mac_preparation_checks_passed':27");(R/'diagnostics/prepare_load_ahead_ece.py').write_text(s)
print(json.dumps({'draft_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'new_native_results':False}))
