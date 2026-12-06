"""Prepare one profile-driven primary-only packed/direct comparison; no local target work."""
from pathlib import Path
import hashlib,json,tarfile
R=Path(__file__).resolve().parents[1];old=R/'diagnostics/unroll_layout_v1';b=R/'diagnostics/primary_direct_v1';assert not b.exists();b.mkdir()
skip={'manifest.json','fixed_tiles.h','tail_tiles.h','preparation_review.json','preparation-tests.txt','syntax-only-preparation.log'}
for p in old.iterdir():
 if p.is_file() and p.name not in skip:(b/p.name).write_text(p.read_text().replace('unroll_layout_v1','primary_direct_v1').replace('unroll-layout-v1','primary-direct-v1'))
c=json.loads((b/'config.json').read_text());oldnames=[v['name'] for v in c['variants']]
c['variants']=c['variants'][:2]
for i,v in enumerate(c['variants']):v.update(name=['packed_u4_control','direct_u4'][i],panel=64,pack_stride=80 if i==0 else 0,unroll=4,direct_input=bool(i),specialization='Only exact primary changes input access; same M6/U4/fullC/252+4 and packed6 coefficients',output_rebalance='252+4')
c['cases']=c['cases'][:1];case=c['cases'][0];case['operations']=[n for n in case['operations'] if n not in oldnames];case['operations'][5:5]=['packed_u4_control','direct_u4'];case['unroll_variant_id']=0
c['frozen_unroll']={'library':'results/raw/unroll-layout-v1-run-20261031T015039Z-3662931-69436dba/build/libpanel5_candidate.so','sha256':'498a2fea491a18c473ac22127b3d6f6e7a6ec6371b8b5dfabc82fbcefe779cd1','variant_count':4}
c['preceding_verified_study']='archives/experiments/23_primary_bottleneck_profile/README.md'
c['study']='Profile-driven primary screen only: input-copy loop5-6% of cycle samples, main reduction~92%, frontend starvation low. Test direct NCHW with same retained M6/U4/packed6 weights; no predicted gain.'
c['course_review']='One measured-cost intervention. Other four shapes unchanged in source, full35 numerical gates; their performance not measured in this primary-only screen.'
c['scope']='PRIMARY ONLY PERFORMANCE SCREEN; no all-five performance claim or policy adoption. Full35 captured numerical gates retained.'
c['build']['guard_expected_calls']=24424
c['protocol']['goal_policy']='All six aligned primary medians decide primary90/95 only; no other-shape performance claim. Compare exact frozen winning U4 and earlier controls.'
c['protocol']['loop_order_policy']='Primary M6/U4/fullC/252+4/panel64 fixed: cached input scratch stride80 versus original NCHW stride400 without input copy. Other four geometries fixed.'
c['protocol']['recurring_packing_policy']='Packed control copies every valid input; direct variant reads original NCHW and performs no input conversion. Output, cleanup and all public-call work charged; same fixed weight/context allocation separately recorded.'
c['protocol']['context_policy']='Two new variants share identical context; separate original/current-U4/layout/tile/compact/tail/OpenCV controls. No internal address equality across libraries.'
(b/'config.json').write_text(json.dumps(c,indent=2)+'\n')
p=b/'candidate.cpp';s=p.read_text().replace('p5_variant_count(){return 4;}','p5_variant_count(){return 2;}').replace('bool Balance,bool TailVec,bool Force>','bool Balance,bool TailVec,bool Force,bool Direct=false>')
a=s.index('static __attribute__((always_inline)) inline void chunk_driver');z=s.index('template<int C,int S,int O,int Mode>',a);part=s[a:z]
part=part.replace(' constexpr int KC=', ' constexpr int XS=Direct?S:PS;\n constexpr int KC=',1).replace('if constexpr(!Chunk){','if constexpr(!Chunk&&!Direct){').replace('if constexpr(Chunk){','if constexpr(Chunk&&!Direct){').replace('const float*in=Chunk?packed:packed+(size_t)kb*PS;','const float*in=Direct?x+p0+(size_t)kb*S:(Chunk?packed:packed+(size_t)kb*PS);')
part=part.replace('U,C,PS,S,PF','U,C,XS,S,PF').replace(',C,PS,S,0,len',',C,XS,S,0,len').replace('<3,Force,C,PS,S>','<3,Force,C,XS,S>').replace('<2,Force,C,PS,S>','<2,Force,C,XS,S>')
s=s[:a]+part+s[z:]
oldcall='chunk_driver<C,S,O,6,4,0,false,false,(Mode==1?32:64),(Mode==0?80:Mode==1?48:Mode==2?64:96),false,false,false,false>(a,x,y);';newcall='chunk_driver<C,S,O,6,4,0,false,false,64,80,false,false,false,false,(Mode==1)>(a,x,y);';assert oldcall in s;s=s.replace(oldcall,newcall)
s=s.replace('TAIL_VARIANT(2)\n','').replace('TAIL_VARIANT(3)\n','').replace('v>=4','v>=2').replace('case 2:p5_unroll_2(a,x,y);break;','').replace('case 3:p5_unroll_3(a,x,y);break;','');p.write_text(s)
p=b/'candidate.py';s=p.read_text().replace('expected_variants=4','expected_variants=2').replace('if expected_variants == 4:','if expected_variants == 2:');p.write_text(s)
p=b/'analyze.py';s=p.read_text().replace('len(checks) == 560','len(checks) == len(config[\'validation_cases\'])*len(config[\'variants\'])*4').replace("references={'u4_p32_s48':'u4_p64_s80','u4_p64_s64':'u4_p64_s80','u4_p64_s96':'u4_p64_s80'}","references={'direct_u4':'packed_u4_control'}").replace('all six aligned medians','all six aligned primary medians');p.write_text(s)
p=b/'worker.py';s=p.read_text().replace("validation['checks'] == 560","validation['checks'] == len(config['validation_cases'])*len(config['variants'])*4");p.write_text(s)
p=b/'test_preparation.py';s=p.read_text().replace('PASS: 48848','PASS: 24424').replace("'checks': 560","'checks': 280").replace('plan.count_rows(c), 1365','plan.count_rows(c), 231').replace("for case in c['cases']), 165","for case in c['cases']), 27").replace('len(round_rows), 39','len(round_rows), 33').replace("result['output_checks'], 1485","result['output_checks'], 243").replace("events.count('create-candidate'), 15","events.count('create-candidate'), 3")
needle='    def test_primary_unroll_exact_coverage_and_order(self):';test='''    def test_direct_primary_read_extent(self):
        C,S=256,400
        for p in range(0,S,64):
            width=min(64,S-p)
            for k in range(C):
                for offset in range(0,width,16):
                    first=k*S+p+offset;last=first+15
                    self.assertGreaterEqual(first,k*S)
                    self.assertLess(last,(k+1)*S)
                    self.assertLess(last,C*S)

''';s=s.replace(needle,test+needle);p.write_text(s)
(b/'bottleneck_model.json').write_text(json.dumps({'state':'profile-driven hypothesis, native pending','profile_source_run':'primary-bottleneck-profile-v1-run-20261031T023516Z-3693687','hypothesis':'Remove recurring input copy while preserving M6/U4/packed6 coefficients and ascending FMA. Direct accesses can increase translation/cache costs; no predicted gain.','primary_input_copy_bytes_control':409600,'primary_input_copy_bytes_direct':0,'useful_flops_unchanged':52428800,'scope':'Primary timing only; all35 captured numerical checks and3053 guard shapes retained.'},indent=2)+'\n')
(b/'README.txt').write_text('Profile-driven primary-only input-copy bypass screen. Two variants: packed U4 control vs direct NCHW U4, same M6/fullC/252+4 and packed6 weights. Input-copy loop had5-6% cycle samples; this is not a promised removable fraction. Direct access can regress memory/translation behavior. All recurring work charged; setup/storage separate. Full35 captured numerical gates; primary-only three-process/two-backing timing. Other-shape timings not measured, no all-five or policy claim. ECE-only assembly/source-register generation and target execution.\n')
base=R/'archives/experiments/24_profile_driven_direct';base.mkdir();p=base/'local_preparation_sources.tar.gz'
with p.open('xb') as f,tarfile.open(fileobj=f,mode='w:gz') as t:
 for q in sorted(b.iterdir()):
  if q.is_file():t.add(q,arcname=str(q.relative_to(R)),recursive=False)
Path(str(p)+'.sha256').write_text(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.name+'\n')
print(json.dumps({'source_draft_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'cases':len(c['cases']),'variants':len(c['variants']),'guard_calls_each':24424,'numerics':280,'timing_rows':693,'output_checks':243},indent=2))
