"""Separate ordered-U4 balance/prefetch factorial source preparation."""
from pathlib import Path
import hashlib,json,tarfile
R=Path(__file__).resolve().parents[1];old=R/'diagnostics/unroll_layout_v1';b=R/'diagnostics/u4_balance_v1';assert not b.exists();b.mkdir()
skip={'manifest.json','fixed_tiles.h','tail_tiles.h','preparation_review.json','preparation-tests.txt','syntax-only-preparation.log'}
for p in old.iterdir():
 if p.is_file() and p.name not in skip:(b/p.name).write_text(p.read_text().replace('unroll_layout_v1','u4_balance_v1').replace('unroll-layout-v1','u4-balance-v1'))
c=json.loads((b/'config.json').read_text());r=json.loads((R/'archives/experiments/21_unroll_layout/unroll-layout-v1-summary-export-20261031T020037Z/verification.json').read_text())['runs'][0]
c['frozen_unroll']={'library':'results/raw/'+r['run']+'/build/libpanel5_candidate.so','sha256':r['summary']['candidate_sha256'],'variant_count':4}
oldnames=[v['name'] for v in c['variants']]
for case,best in zip(c['cases'],r['best_cases']):case['unroll_variant_id']=next(v['id'] for v in c['variants'] if v['name']==best['variant'])
newnames=['u4_base','u4_balance','u4_prefetch','u4_balance_prefetch'];mapping=dict(zip(oldnames,newnames))
for i,v in enumerate(c['variants']):v.update(name=newnames[i],panel=64,pack_stride=80,unroll=4,prefetch=i>=2,balance=i%2==1,specialization='Only primary balanced final output groups and guarded weight prefetch change; other four measured shapes fixed',output_rebalance='246+5+5' if i%2 else '252+4')
for case in c['cases']:case['operations']=[mapping.get(x,x) for x in case['operations']]
c['preceding_verified_study']='archives/experiments/21_unroll_layout/unroll-layout-v1-summary-export-20261031T020037Z/verification.json'
c['study']='Ordered U4 primary 2x2 factorial: 252+4 versus246+5+5 cleanup, no-prefetch versus guarded16-channel-ahead weight prefetch. Native pending.'
c['course_review']='Balanced cleanup and guarded software prefetch combined in retained U4; no predicted gain.'
c['controls_predeclared']='Exact current layout/U4 family per-case maximin choices selected from independently verified completed study; older layout/tile/compact/tail unchanged.'
c['protocol']['loop_order_policy']='Primary M6 U4 fullC/KC256 panel64 stride80; 252+4 or246+5+5; guarded weight prefetch16 local reduction channels ahead. Other four measured shapes fixed. Ascending FMA and original GCC flags unchanged.'
c['protocol']['recurring_packing_policy']='Every valid primary input copied once/call; all cleanup, output and emitted prefetch work inside public call. No NT stores. Fixed weights/max96-stride scratch and S100 packed8 storage separately recorded.'
c['protocol']['context_policy']='Separate original/current-U4/layout/tile/compact/tail/OpenCV contexts; four new variants share the same fixed weights/max96 scratch; no address equality claim.'
(b/'config.json').write_text(json.dumps(c,indent=2)+'\n')
p=b/'candidate.cpp';s=p.read_text();oldcall='chunk_driver<C,S,O,6,4,0,false,false,(Mode==1?32:64),(Mode==0?80:Mode==1?48:Mode==2?64:96),false,false,false,false>(a,x,y);';newcall='chunk_driver<C,S,O,6,4,0,false,false,64,80,(Mode>=2),(Mode%2==1),false,false>(a,x,y);';assert oldcall in s;s=s.replace(oldcall,newcall);p.write_text(s)
p=b/'analyze.py';s=p.read_text();s=s.replace("references={'u4_p32_s48':'u4_p64_s80','u4_p64_s64':'u4_p64_s80','u4_p64_s96':'u4_p64_s80'}","references={'u4_balance':'u4_base','u4_prefetch':'u4_base','u4_balance_prefetch':'u4_base'}");p.write_text(s)
(b/'bottleneck_model.json').write_text(json.dumps({'state':'preparation-only calculation, no native result','primary_geometry':[256,400,256],'unroll_factors':[4],'panel_stride':[64,80],'main_register_source_budget':15,'output_schedules':[[252,4],[246,5,5]],'prefetch_ahead_channels':16,'prefetch_guard':'k+16<ke for each ordered U4 group','recurring_input_copy_bytes':409600,'conditional_cleanup_ideal_saving_cycles':6400,'calculation':'25 spatial tiles*256 reduction steps*(257-256) ideal cycles assuming5cy recurrence and ideal main issue; not an observed fraction or additive prediction','compiler_policy':'unchanged GCC8.5/original flags','limits':'Prefetch and compiler layout can regress; actual loads/register allocation/cycles require ECE checks.'},indent=2)+'\n')
(b/'README.txt').write_text('Separate ordered-U4 primary cleanup/prefetch factorial. Four variants retain panel64/stride80/fullC, original flags, FP32 ascending FMA. Only primary uses 252+4 vs246+5+5 and/or guarded16-channel weight prefetch. All recurring copies, cleanup and prefetch work charged; fixed setup/storage separate. Other four measured shapes fixed. Exact current U4-family and older layout/tile/compact/tail controls retained. ECE-only generation/assembly/target execution. Native pending.\n')
base=R/'archives/experiments/22_u4_balance';base.mkdir();p=base/'local_preparation_sources.tar.gz'
with p.open('xb') as f,tarfile.open(fileobj=f,mode='w:gz') as t:
 for q in sorted(b.iterdir()):
  if q.is_file():t.add(q,arcname=str(q.relative_to(R)),recursive=False)
Path(str(p)+'.sha256').write_text(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.name+'\n')
s=(R/'diagnostics/prepare_unroll_layout_ece.py').read_text().replace('unroll_layout_v1','u4_balance_v1').replace('unroll-layout-v1','u4-balance-v1');(R/'diagnostics/prepare_u4_balance_ece.py').write_text(s)
print(json.dumps({'source_pending_native':True,'current_control_ids':[x['unroll_variant_id'] for x in c['cases']],'draft_sha256':hashlib.sha256(p.read_bytes()).hexdigest()},indent=2))
