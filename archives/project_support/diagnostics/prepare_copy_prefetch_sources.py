"""Prepare one profile-directed original-input prefetch test; ECE generation only."""
from pathlib import Path
import hashlib,json,re,tarfile
R=Path(__file__).resolve().parents[1];base=R/'diagnostics/stall_confirm_v1';winner=R/'diagnostics/stall_store_v1';b=R/'diagnostics/copy_prefetch_v1';b.mkdir();skip={'manifest.json','fixed_tiles.h','tail_tiles.h','pack_tiles.h','preparation_review.json','preparation-tests.txt','syntax-only-preparation.log'}
for p in base.iterdir():
 if p.is_file() and p.name not in skip:(b/p.name).write_text(p.read_text().replace('stall_confirm_v1','copy_prefetch_v1').replace('stall-confirm-v1','copy-prefetch-v1'))
for n in ['candidate.cpp','generate_fixed.py','generate_tail.py','generate_pack.py','build.py']:(b/n).write_text((winner/n).read_text().replace('stall_store_v1','copy_prefetch_v1').replace('stall-store-v1','copy-prefetch-v1'))
c=json.loads((b/'config.json').read_text());oldnames=[v['name'] for v in c['variants']];newnames=['nt_copy_control','nt_copy_prefetch16']
for i,v in enumerate(c['variants']):v.update(name=newnames[i],stream_output=True,load_ahead=False,copy_batch_rows=4,copy_prefetch_rows=16 if i else 0,specialization='Primary retains four-row copy/NToutput+fence/M6/U4/fullC/252+4. Only bounded T0 prefetch of source rows16 ahead differs. No compute-load lookahead or FMA reordering.')
for case in c['cases']:case['operations']=[dict(zip(oldnames,newnames)).get(n,n) for n in case['operations']]
for n in ['native_source_run','native_candidate_sha256','source_diagnostic_for_frozen_kernel']:c.pop(n,None)
c['frozen_unroll']['library']='results/raw/stall-confirm-v1-run-20261031T040046Z-3759827-042c33b2/build/libpanel5_candidate.so'
c['study']='Profile-directed original-input copy prefetch after exact winner PEBS:96.6–100% >128-cycle kernel samples map to original-input copying; compute mostlyshort loads. Compare NTcopycontrol vsNTcopyPF16 across allfive shapes with latest exact controls.'
c['scope']='FIVE-SHAPE full-public-call measured study, primary-only implementation change. Full35 numerical gates, no policy adoption.'
c['goal_policy']='All six aligned medians per shape; evaluate primary90/95 and allfive>80 in this one frame. Exact prior winner and latest four other-shape controls retained.'
c['course_review']='One hypothesis: T0-prefetch four upcoming source rows at matching spatial chunk,16 rows ahead. Dominant Width64 copy group has32 vector stores (conditional store-port lower bound32cycles); four groups nominal128cyclelead versus observed copy-source latency median77–81.5/p90110–115 at threshold30. This is a conditional scheduling rationale, not measured overlap or predicted speedup.'
c['preceding_verified_study']='archives/experiments/32_winner_load_attribution/independent_load_profile_review.json'
c['protocol']['loop_order_policy']='No change to winning M6/U4/fullC/panel64/stride80/252+4. Both variants use NTmainoutput+per-callSFENCE with64B output guard/cachedfallback. Input-copy prefetch only for exactprimary.'
c['protocol']['recurring_packing_policy']='Every409600validinputbytes still copied each primary call; variant1 adds6000 bounded prefetch hints to later-valid source cachelines, all inside publiccall. No recurring allocation, cached output or uncharged conversion.'
c['controls_predeclared']='Exact Step61 winners: primarybd709f01 variant1 via frozen_store_previous; C192/C512compact3,C80layout3,S100afb63a42 variant0 via frozen_unroll. No post-hoc control substitution.'
prior=json.loads((R/'archives/experiments/31_stall_five_shape_confirmation/matched_five_shape_synthesis.json').read_text());c['expected_current_controls']=[{'case_id':x['case_id'],**x['exact_identity']} for x in prior['cases']]
(b/'config.json').write_text(json.dumps(c,indent=2)+'\n')
p=b/'candidate.cpp';s=p.read_text().replace('bool Stream=false>','bool Stream=false,int CopyAhead=0>').replace('pack_four_rows<64>','pack_four_rows<64,CopyAhead>').replace('pack_four_rows<16>','pack_four_rows<16,CopyAhead>');s=s.replace('if constexpr(Mode==1){if(((uintptr_t)y&63)==0){','if(((uintptr_t)y&63)==0){').replace('false,false,false,false,false,true,true>(a,x,y);','false,false,false,false,false,true,true,(Mode==1?16:0)>(a,x,y);').replace('_mm_sfence();return;\n  }}','_mm_sfence();return;\n  }').replace('false,false,false,false,false,true,false>(a,x,y);','false,false,false,false,false,true,false,(Mode==1?16:0)>(a,x,y);');p.write_text(s)
p=b/'generate_pack.py';s=p.read_text().replace('template<int Width>','template<int Width,int Ahead=0>');needle=' for r in range(4):\n  for v in range(2):a.append';assert s.count(needle)==2;s=s.replace(needle," a.append('  static_assert(Ahead==0||Ahead==16,\"predeclared source prefetch\");')\n a.append('  if constexpr(Ahead>0)if(k+Ahead<256){')\n for r in range(4):a.append(f'   __builtin_prefetch(src+(k+Ahead+{r})*400+s,0,3);')\n a.append('  }')\n"+needle,1);p.write_text(s)
p=b/'analyze.py';s=p.read_text().replace("references={'stream_load_ahead':'stream_control'}","references={'nt_copy_prefetch16':'nt_copy_control'}");s=s.replace("'All six aligned primary medians decide primary90/95 only; no other-shape performance claim. Compare exact frozen winning U4 and earlier controls.'","config['goal_policy']");p.write_text(s)
p=b/'test_preparation.py';s=p.read_text();start=s.index('    def test_lookahead_load_extent_count_and_fma_order(self):');end=s.index('    def ',start+10);s=s[:start]+'''    def test_bounded_prefetch_targets_and_recurring_bytes(self):
        counts={}
        for width in [16,64]:
            for ahead in [0,16]:
                targets=[(k+ahead+r)*400+s for k in range(0,256,4) for s in range(0,width,16) if ahead and k+ahead<256 for r in range(4)]
                self.assertEqual(len(targets),0 if ahead==0 else (256-ahead)*width//16)
                for p0 in ([384] if width==16 else [0,64,128,192,256,320]):
                    self.assertTrue(all(0<=t+p0 and t+p0+15<256*400 for t in targets))
                counts[width,ahead]=len(targets)
        self.assertEqual(6*counts[64,16]+counts[16,16],6000)
        self.assertEqual((6*64+16)*256*4,409600)

'''+s[end:];p.write_text(s)
(b/'README.txt').write_text('Profile-directed primary original-input prefetch experiment; complete five-shape measured comparison. Both variants retain winning four-row input copy/M6/U4/fullC/panel64/stride80/252+4 and NTmainoutput+per-callSFENCE with64B output guard/cachedfallback. Variant1 prefetches four source rows16 rows ahead at each16-position chunk, T0, only while k+16<256. All addresses within valid input;6000 hints/call, all409600validbytes still copied; no recurring allocation. Conditional128-cycle lead model for dominant64-position panel, no speed prediction. Maincompute unchanged. Fresh optimized/sanitizer24432calls each/3053shapes,280bitwise/FP64numerics/35captures BEFORE3465batches/1215checks,3process/2aligned/+16/7rounds/anchors/min50ms. Exact latest winners retained. All source/assembly generation, inspection and target execution ECE-only; all failures/samples preserved. No production policy adoption.\n')
(b/'bottleneck_model.json').write_text(json.dumps({'state':'one untested prefetch hypothesis, no prediction','profile':'archives/experiments/32_winner_load_attribution/independent_load_profile_review.json','copy_source_gt128_sample_fraction_range':[.9658119658119658,1.0],'copy_source_gt30_sample_fraction_range':[.4645669291338583,.5402298850574713],'reported_copy_gt30_latency_median_range':[77,81.5],'reported_copy_gt30_latency_p90_range':[110,115],'dominant_64pos_copy_stores_each4rows':32,'conditional_nominal_prefetch_lead_cycles':128,'prefetch_distance_rows':16,'prefetch_hints_each_primary_call':6000,'valid_input_bytes_each_call':409600,'limits':'Samples/latency weights are not exclusive stall time. Conditional store-throughput lead is not measured overlap. Prefetch can add traffic/evict useful data/regress; full-call cycles decide.'},indent=2)+'\n')
a=R/'archives/experiments/33_profile_driven_copy_prefetch';a.mkdir();p=a/'local_preparation_sources.tar.gz'
with p.open('xb') as f,tarfile.open(fileobj=f,mode='w:gz') as t:
 for q in sorted(b.iterdir()):
  if q.is_file():t.add(q,arcname=str(q.relative_to(R)),recursive=False)
Path(str(p)+'.sha256').write_text(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.name+'\n');print(hashlib.sha256(p.read_bytes()).hexdigest())
# ECE preparation uses exact declared control identity per case, not a primary-only predecessor.
s=(R/'diagnostics/prepare_load_ahead_ece.py').read_text().replace('primary_load_ahead_v1','copy_prefetch_v1').replace('primary-load-ahead-v1','copy-prefetch-v1')
start=s.index("ref=c['frozen_unroll']");end=s.index("for generator in",start)
s=s[:start]+'''
for ref in c['expected_current_controls']:
 lib=root/ref['library'];assert sha(lib)==ref['sha256'] and (lib.parent.parent/'complete.json').is_file()
 case=next(x for x in c['cases'] if x['case_id']==ref['case_id']);family='tile' if case['C']==256 else 'unroll' if case['C']==384 else ref['family'];selected=c['frozen_'+family]
 assert selected['sha256']==ref['sha256'] and case[family+'_variant_id']==ref['variant_id']
'''+s[end:]
s=s.replace("'planned_timing_batches':693","'planned_timing_batches':3465").replace("'planned_output_checks':243","'planned_output_checks':1215");(R/'diagnostics/prepare_copy_prefetch_ece.py').write_text(s)
