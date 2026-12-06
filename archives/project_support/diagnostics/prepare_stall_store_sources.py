"""Prepare a stall-targeted cached/NT output comparison; native generation stays ECE-only."""
from pathlib import Path
import hashlib,json,tarfile
R=Path(__file__).resolve().parents[1];old=R/'diagnostics/primary_packbatch_v1';b=R/'diagnostics/stall_store_v1';assert not b.exists();b.mkdir()
skip={'manifest.json','fixed_tiles.h','tail_tiles.h','pack_tiles.h','preparation_review.json','preparation-tests.txt','syntax-only-preparation.log'}
for p in old.iterdir():
 if p.is_file() and p.name not in skip:(b/p.name).write_text(p.read_text().replace('primary_packbatch_v1','stall_store_v1').replace('primary-packbatch-v1','stall-store-v1'))
c=json.loads((b/'config.json').read_text());oldnames=[v['name'] for v in c['variants']]
for i,v in enumerate(c['variants']):v.update(name=['cached_output','stream_output'][i],copy_batch_rows=4,stream_output=bool(i),output_rebalance='252+4 unchanged',specialization='Primary-only output policy; both use four-row input copy and retained M6/U4/fullC/stride80/252+4. NT requires64-byte output alignment, otherwise cached fallback; fence inside every NT call.')
c['cases'][0]['operations']=[dict(zip(oldnames,[v['name'] for v in c['variants']])).get(x,x) for x in c['cases'][0]['operations']];c['cases'][0]['unroll_variant_id']=1
c['frozen_unroll']={'library':'results/raw/primary-packbatch-v1-run-20261031T025410Z-3706603-fb948571/build/libpanel5_candidate.so','sha256':'593cbc2e5e22dd4a1a0fcf368b5435a0a017d74d819838cf2efb568c0f022e80','variant_count':2}
c['build']['guard_expected_calls']=24432
c['preceding_verified_study']='archives/experiments/26_matched_stall_profile/README.md'
c['study']='Stall-targeted NT output test: matched same-context profile retains memory-pending~6.1% and store-buffer~4.2% indicators. Reduce output RFO/cache pollution, measure complete call including SFENCE. No predicted gain.'
c['course_review']='One output-store intervention. SB counter excludes sync draining; reducing SB without reducing full-call cycles is not a win. No frontend unroll sweep while starvation remains below0.5% issue slots.'
c['protocol']['loop_order_policy']='Both primary variants use four-row copy/M6/U4/fullC/252+4/panel64/stride80. Only full main output stores differ cached vsNT; cached four-channel cleanup unchanged.'
c['protocol']['recurring_packing_policy']='Every valid input copied each call in both variants. Every NT call includesSFENCE after all panels;64-byte output guard with cached fallback avoids partial-line mixing. No downstream cold-output-read or pipeline claim; all public-call work charged.'
(b/'config.json').write_text(json.dumps(c,indent=2)+'\n')
p=b/'candidate.cpp';s=p.read_text().replace('bool Batch=false>','bool Batch=false,bool Stream=false>').replace('XS,S,PF,true>','XS,S,PF,true,Stream>').replace('XS,S,PF,false>','XS,S,PF,false,Stream>')
oldcall=' if constexpr(C==256&&S==400&&O==256)chunk_driver<C,S,O,6,4,0,false,false,64,80,false,false,false,false,false,(Mode==1)>(a,x,y);'
assert oldcall in s;s=s.replace(oldcall,''' if constexpr(C==256&&S==400&&O==256){
  if constexpr(Mode==1){if(((uintptr_t)y&63)==0){
   chunk_driver<C,S,O,6,4,0,false,false,64,80,false,false,false,false,false,true,true>(a,x,y);
   _mm_sfence();return;
  }}
  chunk_driver<C,S,O,6,4,0,false,false,64,80,false,false,false,false,false,true,false>(a,x,y);
 }''');p.write_text(s)
p=b/'generate_fixed.py';s=p.read_text().replace('bool PF,bool First>','bool PF,bool First,bool Stream=false>');s=s.replace("lines.append(f'  _mm256_storeu_ps(y+{i}*YS+{j*8},a{i}_{j});')","lines.append(f'  if constexpr(Stream)_mm256_stream_ps(y+{i}*YS+{j*8},a{i}_{j});else _mm256_storeu_ps(y+{i}*YS+{j*8},a{i}_{j});')");assert 'if constexpr(Stream)' in s;p.write_text(s)
p=b/'guard.cpp';s=p.read_text();s=s.replace('for(bool end:{false,true})for(bool bias:{false,true}){','for(bool end:{false,true})for(bool bias:{false,true})for(int shift=0;shift<((C==256&&S==400&&O==256)?2:1);++shift){').replace('y((size_t)O*S,end)','y((size_t)O*S+shift,end)').replace('y.data','output')
needle='y((size_t)O*S+shift,end);';assert needle in s;s=s.replace(needle,needle+'\n   float*output=y.data+shift;');p.write_text(s)
p=b/'validate.py';s=p.read_text();needle='                                y = np.full_like(captured, np.nan)';assert needle in s;s=s.replace(needle,'''                                storage=np.empty(captured.size+16,dtype=np.float32)
                                offset=(-int(storage.ctypes.data))%64//4
                                y=storage[offset:offset+captured.size].reshape(captured.shape);y.fill(np.nan)
                                s.require(int(y.ctypes.data)%64==0,'Aligned numerical output failed.')''');p.write_text(s)
p=b/'analyze.py';s=p.read_text().replace("references={'packed_u4_copy4rows':'packed_u4_control'}","references={'stream_output':'cached_output'}");p.write_text(s)
p=b/'test_preparation.py';s=p.read_text().replace('PASS: 24424','PASS: 24432');needle='    def test_primary_unroll_exact_coverage_and_order(self):'
test='''    def test_streaming_alignment_and_line_boundary(self):
        for base in [0,4,16,32,64]:
            streaming=(base%64)==0
            if streaming:
                for o in range(252):
                    for pos in range(0,400,16):
                        self.assertEqual((base+4*(o*400+pos))%64,0)
                        self.assertEqual((base+4*(o*400+pos+8))%32,0)
                self.assertEqual((base+252*400*4)%64,0)
            else:self.assertIn(base,[4,16,32])

''';s=s.replace(needle,test+needle);p.write_text(s)
(b/'bottleneck_model.json').write_text(json.dumps({'state':'stall-targeted untested hypothesis','profile':'matched-stall-profile-v1-run-20261031T033743Z-3743016','memory_pending_ratio_approx':0.061,'store_buffer_ratio_approx':0.042,'frontend_issue_slot_ratio_below':0.005,'intervention':'Cache-line-aligned NT full-tile output; cached tail/fallback, per-public-call SFENCE; all input packing unchanged','limits':'Stall counters overlap. SB excludes sync drain; lower SB counts alone do not establish a faster call. Downstream output reads outside operator boundary.'},indent=2)+'\n')
(b/'README.txt').write_text('Primary-only stall-targeted cached vsNT output screen. Both retain four-row input packing/M6/U4/fullC/stride80/252+4 and ascending FMA. Full main tiles stream only for64-byte-aligned output; all other outputs cached fallback, cached final4 channels. SFENCE inside each NT public call. Fresh native guards additionally test shifted primary output; numerical outputs explicitly64-byte aligned to exercise NT. All35 numerical captures retained. No downstream pipeline/adoption claim. Source/assembly generation and target execution ECE-only. SB excludes sync draining, so counter reduction must accompany complete-call improvement.\n')
base=R/'archives/experiments/27_stall_targeted_store';base.mkdir();p=base/'local_preparation_sources.tar.gz'
with p.open('xb') as f,tarfile.open(fileobj=f,mode='w:gz') as t:
 for q in sorted(b.iterdir()):
  if q.is_file():t.add(q,arcname=str(q.relative_to(R)),recursive=False)
Path(str(p)+'.sha256').write_text(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.name+'\n')
s=(R/'diagnostics/prepare_primary_packbatch_ece.py').read_text().replace('primary_packbatch_v1','stall_store_v1').replace('primary-packbatch-v1','stall-store-v1').replace('Ran 26 tests','Ran 27 tests').replace("'ECE_preparation_checks':26","'ECE_preparation_checks':27").replace("'Mac_preparation_checks_passed':25","'Mac_preparation_checks_passed':26").replace("'planned_guard_calls_each':24424","'planned_guard_calls_each':24432");(R/'diagnostics/prepare_stall_store_ece.py').write_text(s)
print(json.dumps({'draft_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'expected_guard_calls_each':24432,'native_results_pending':True},indent=2))
