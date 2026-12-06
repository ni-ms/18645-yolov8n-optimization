"""Prepare separate layout-by-U4 source; no assembly or target execution."""
from pathlib import Path
import hashlib,json,shutil,tarfile
R=Path(__file__).resolve().parents[1];old=R/'diagnostics/unroll_best_v1';b=R/'diagnostics/unroll_layout_v1';assert not b.exists();b.mkdir()
skip={'manifest.json','fixed_tiles.h','tail_tiles.h','preparation_review.json','preparation-tests.txt','syntax-only-preparation.log'}
for p in old.iterdir():
 if not p.is_file() or p.name in skip:continue
 text=p.read_text().replace('unroll_best_v1','unroll_layout_v1').replace('unroll-best-v1','unroll-layout-v1').replace('frozen_major','frozen_unroll').replace('major_variant_id','unroll_variant_id')
 if p.name in {'analyze.py','test_preparation.py'}:text=text.replace("['C']*80+16","['C']*96+16").replace('x.shape[1]*80+16','x.shape[1]*96+16')
 (b/p.name).write_text(text)
c=json.loads((b/'config.json').read_text());v=json.loads((R/'archives/experiments/20_best_unroll/unroll-best-v1-summary-export-20261031T014829Z/verification.json').read_text())['runs'][0]
c['frozen_unroll']={'library':'results/raw/'+v['run']+'/build/libpanel5_candidate.so','sha256':v['summary']['candidate_sha256'],'variant_count':4}
for case,best in zip(c['cases'],v['best_cases']):case['unroll_variant_id']=next(x['id'] for x in c['variants'] if x['name']==best['variant'])
for x,(panel,stride) in zip(c['variants'],[(64,80),(32,48),(64,64),(64,96)]):
 x.update(name=f'u4_p{panel}_s{stride}',panel=panel,pack_stride=stride,unroll=4,specialization='Only primary panel/stride changes; retained U4/fullC/252+4; other geometries fixed',output_rebalance='252+4 unchanged')
c['preceding_verified_study']='archives/experiments/20_best_unroll/unroll-best-v1-summary-export-20261031T014829Z/verification.json'
c['study']='Focused primary ordered-U4 panel/stride interaction, compared with exact frozen current unroll/layout/tile/compact/tail controls.'
c['course_review']='Measured layout interaction follow-up; each new choice remains untested before native gates.'
c['controls_predeclared']='Prior completed per-family maximin six-median choices fixed before this package; current U4 candidate preserved as frozen_unroll.'
c['first_study_control_selection']='Frozen unroll per-case IDs selected from completed new-family peak goals; other exact controls unchanged.'
c['protocol']['context_policy']='Separate original/unroll/layout/tile/compact/tail/OpenCV contexts; four new variants share fixed weights and maximum stride96 scratch. Setup/storage recorded.'
c['protocol']['loop_order_policy']='Only primary uses U4 with (panel,stride)=(64,80),(32,48),(64,64),(64,96); all retain fullC and252+4 outputs. Other five measured algorithms unchanged.'
c['protocol']['goal_policy']='All six aligned medians decide primary90/95 and all five>80; exact unroll/layout/tile/compact/tail controls fixed before results.'
(b/'config.json').write_text(json.dumps(c,indent=2)+'\n')
p=b/'candidate.cpp';s=p.read_text().replace('scratch((size_t)c*80+16)','scratch((size_t)c*96+16)')
s=s.replace('chunk_driver<C,S,O,6,(1<<Mode),0,false,false,64,80,false,false,false,false>(a,x,y);','chunk_driver<C,S,O,6,4,0,false,false,(Mode==1?32:64),(Mode==0?80:Mode==1?48:Mode==2?64:96),false,false,false,false>(a,x,y);');assert '(1<<Mode)' not in s;p.write_text(s)
p=b/'analyze.py';s=p.read_text().replace("references={'m6_u1':'m6_u2','m6_u4':'m6_u2','m6_u8':'m6_u2'}","references={'u4_p32_s48':'u4_p64_s80','u4_p64_s64':'u4_p64_s80','u4_p64_s96':'u4_p64_s80'}");p.write_text(s)
(b/'README.txt').write_text('Separate focused ordered-U4 layout experiment. Native execution and assembly generation/inspection only ECE. Current U4 exact frozen control plus layout/tile/compact/tail retained. No timing results yet. Four primary panel/stride choices; recurring input copy and all output work timed. Fixed weights and max96-stride scratch separately recorded. GCC8.5/original flags unchanged.\n')
base=R/'archives/experiments/21_unroll_layout';base.mkdir()
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
p=base/'local_preparation_sources.tar.gz'
with p.open('xb') as f,tarfile.open(fileobj=f,mode='w:gz') as t:
 for q in sorted(b.iterdir()):t.add(q,arcname=str(q.relative_to(R)),recursive=False)
Path(str(p)+'.sha256').write_text(sha(p)+'  '+p.name+'\n')
print(json.dumps({'prepared':str(b),'files':len(list(b.iterdir())),'control_ids':[x['unroll_variant_id'] for x in c['cases']],'native_pending':True},indent=2))
