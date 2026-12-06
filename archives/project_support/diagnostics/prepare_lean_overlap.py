"""Prepare one Lean-modelled two-buffer schedule; generate target code on ECE only."""
from pathlib import Path
import json
import shutil

R = Path(__file__).resolve().parents[1]
B = R / 'diagnostics/lean_overlap_v1'
BASE = R / 'diagnostics/copy_prefetch_v2'
WINNER = R / 'diagnostics/stall_store_v1'
B.mkdir()
skip = {'manifest.json', 'fixed_tiles.h', 'tail_tiles.h', 'pack_tiles.h',
        'preparation_review.json', 'preparation-tests.txt', 'syntax-only-preparation.log'}
for p in BASE.iterdir():
    if p.is_file() and p.name not in skip:
        (B / p.name).write_text(p.read_text().replace('copy_prefetch_v2', 'lean_overlap_v1')
                              .replace('copy-prefetch-v2', 'lean-overlap-v1'))
for name in ['candidate.cpp', 'generate_fixed.py', 'generate_tail.py', 'generate_pack.py']:
    (B / name).write_text((WINNER / name).read_text())
for name in ['PanelCopy.lean', 'lean-toolchain']:
    shutil.copy2(R / 'proofs/panel_copy_overlap' / name, B / name)

c = json.loads((B / 'config.json').read_text())
oldnames = [v['name'] for v in c['variants']]
names = ['nt_copy_control', 'nt_copy_compute_overlap']
for i, v in enumerate(c['variants']):
    v.update(name=names[i], copy_prefetch_rows=0, copy_spatial_unroll=False,
             stream_output=True, load_ahead=False, copy_batch_rows=4,
             double_buffer_overlap=bool(i),
             specialization='Exact primary only: variant0 retains baseline full-panel copy; '
             'variant1 copies next panel four rows after each main M6 microkernel, first64 '
             'of168 main calls, alternating two stride80 buffers. Same orderedFMA/252+4/NTfence.')
for case in c['cases']:
    case['operations'] = [dict(zip(oldnames, names)).get(n, n) for n in case['operations']]
c.update(diagnostic='lean_overlap_v1',
         study='One two-buffer software pipeline, motivated by precise copy-load profile; no speed prediction.',
         scope='Five-shape full public calls; primary-only implementation. Full35 numerical gates. No adoption.',
         preceding_verified_study='archives/experiments/35_copy_prefetch_spatial_unroll/primary_unroll_pair.json',
         course_review='Separate current and next stride80 panels; each finished main microkernel '
         'is followed by one four-row next-panel copy until64 pieces complete. All168 main calls '
         'and four 4-channel tails retain baseline order in Width64 panels. Final Width16 has no next copy.',
         proof_source='proofs/panel_copy_overlap/PanelCopy.lean',
         proof_scope='Lean schedule/index model; manual C++ correspondence plus native gates, not binary verification.')
c['protocol']['recurring_packing_policy'] = (
    'Both primary variants copy409600validbytes/call. Control packs full panel; overlap primes first '
    'panel then interleaves64 four-row next-panel copies with main microkernels. All copies/NTfence '
    'inside public call; no per-call allocation. Both share enlarged primary scratch40960+16floats.')
c['protocol']['loop_order_policy'] = (
    'Same M6/U4/fullC/panel64/stride80/252+4 ascending FP32FMA, NT main output for64B alignment '
    'and cached fallback. Only input-copy scheduling and primary scratch capacity differ from frozen baseline.')
c['protocol']['goal_policy'] = c['goal_policy'] = (
    'Allsix aligned medians per shape in one frame; primary90/95 and allfive>80. '
    'Compare overlap against same-context enlarged-scratch control and exact frozen90%winner.')
c['protocol']['context_policy'] = (
    'Two variants share constructor/context, primary enlarged scratch40960+16floats; '
    'exact frozen baseline and other controls separate. No internal address equality across libraries.')
c['controls_predeclared'] = (
    'Exact primarybd709f01variant1, compact3 forC192/C512, layout3 forC80, '
    'existingf06d0752variant0 forS100; preceding prefetch preserved as an additional control.')
(B / 'config.json').write_text(json.dumps(c, indent=2) + '\n')

p = B / 'candidate.cpp'
s = p.read_text()
s = s.replace('scratch((size_t)c*96+16)',
              'scratch((size_t)c*((c==256&&s==400&&o==256)?160:96)+16)')
start = s.index('template<int C,int S,int O,int Mode>')
pipeline = '''// Refinement map: proofs/panel_copy_overlap/PanelCopy.lean.
// Current buffer stays read-only throughout a panel; next buffer is written once.
template<bool Stream> static __attribute__((noinline)) void overlap_primary(P5Context&a,const float*x,float*y){
 constexpr int C=256,S=400,O=256,PS=80,SlotFloats=256*80;
 float*base=a.panel_data();
 pack_four_rows<64>(x,base);
 for(int p=0;p<7;++p){
  const int p0=p*64,width=p<6?64:16;
  const float*in=base+(p%2)*SlotFloats;
  float*next=base+((p+1)%2)*SlotFloats;
  int copied=0;
  for(int s=0;s<width;s+=16){
   for(int o=0;o<252;o+=6){
    fixed_tile<6,true,4,C,PS,S,false,true,Stream>(
      in+s,a.wp6.data()+(size_t)(o/6)*C*6,a.b.data()+o,y+(size_t)o*S+p0+s,0,C);
    if(p+1<7&&copied<256){
     const float*src=x+(size_t)copied*S+(p+1)*64;
     float*dst=next+(size_t)copied*PS;
     if(p+1<6)copy_four_rows_piece<64>(src,dst);
     else copy_four_rows_piece<16>(src,dst);
     copied+=4;
    }
   }
   // Exactly the baseline final four output channels, with ascending fullC FMA.
   apply_fresh<4,2>(in+s,a.w.data()+(size_t)252*C,a.b.data()+252,
                    y+(size_t)252*S+p0+s,C,PS,S,0,C,true);
  }
 }
}
'''
s = s[:start] + pipeline + s[start:]
start = s.index(' if constexpr(C==256&&S==400&&O==256){', s.index('template<int C,int S,int O,int Mode>'))
end = s.index(' else if constexpr(C==384', start)
s = s[:start] + ''' if constexpr(C==256&&S==400&&O==256){
  if(((uintptr_t)y&63)==0){
   if constexpr(Mode==1)overlap_primary<true>(a,x,y);
   else chunk_driver<C,S,O,6,4,0,false,false,64,80,false,false,false,false,false,true,true>(a,x,y);
   _mm_sfence();return;
  }
  if constexpr(Mode==1)overlap_primary<false>(a,x,y);
  else chunk_driver<C,S,O,6,4,0,false,false,64,80,false,false,false,false,false,true,false>(a,x,y);
 }
''' + s[end:]
p.write_text(s)

# The original full-panel helper stays byte-identical. Add a bounded four-row piece.
p = B / 'generate_pack.py'
s = p.read_text()
needle = " a+=[' }','}'];return '\\n'.join(a)+'\\n'"
assert needle in s
replacement = ''' a+=[' }','}']
 a+=['template<int Width> static __attribute__((noinline)) void copy_four_rows_piece(const float* __restrict__ src,float* __restrict__ dst){',
     ' static_assert(Width==16||Width==64,"valid next-panel widths");',
     ' for(int s=0;s<Width;s+=16){']
 for r in range(4):
  for v in range(2):a.append(f'  __m256 x{r}_{v}=_mm256_loadu_ps(src+{r}*400+s+{v*8});')
 a.append('  asm volatile("" : '+operands+');')
 for r in range(4):
  for v in range(2):a.append(f'  _mm256_store_ps(dst+{r}*80+s+{v*8},x{r}_{v});')
 a+=[' }','}'];return '\\n'.join(a)+'\\n' '''
s = s.replace(needle, replacement.rstrip())
p.write_text(s)

# Exact enlarged constructor workspace is checked by native and offline analyzers.
old = "case['C']*96+16+(case['O']*112+16 if case['S']==100 else 0)"
new = "case['C']*(160 if (case['C'],case['S'],case['O'])==(256,400,256) else 96)+16+(case['O']*112+16 if case['S']==100 else 0)"
for name in ['analyze.py', 'test_preparation.py']:
    p = B / name; s = p.read_text().replace(old, new)
    s = s.replace("references={'prefetch_spatial_unroll':'prefetch_loop_control'}",
                  "references={'nt_copy_compute_overlap':'nt_copy_control'}")
    p.write_text(s)
p = B / 'test_preparation.py'; s = p.read_text()
start = s.index('    def test_bounded_prefetch_targets_and_recurring_bytes(self):')
end = s.index('    def test_primary_unroll_exact_coverage_and_order(self):', start)
s = s[:start] + '''    def test_concrete_overlap_schedule_and_scratch_lifetime(self):
        # Unique source-index values expose stale/current-slot/next-panel mistakes.
        for salt in [0,1000000]:
            mem=[[-1]*(256*80) for _ in range(2)]
            copied_positions=[]
            def piece(panel, row):
                width=64 if panel<6 else16
                for k in range(row,row+4):
                    for pos in range(width):
                        index=k*400+panel*64+pos
                        self.assertLess(index,256*400)
                        mem[panel%2][k*80+pos]=index+salt
                        copied_positions.append(index)
            for row in range(0,256,4):piece(0,row)
            for panel in range(7):
                width=64 if panel<6 else16; copied=0
                for spatial in range(0,width,16):
                    for output in range(0,252,6):
                        for k in range(256):
                            for pos in [spatial,spatial+7,spatial+8,spatial+15]:
                                self.assertEqual(mem[panel%2][k*80+pos],k*400+panel*64+pos+salt)
                        if panel+1<7 and copied<256:piece(panel+1,copied);copied+=4
                    for k in range(256):
                        for pos in range(spatial,spatial+16):
                            self.assertEqual(mem[panel%2][k*80+pos],k*400+panel*64+pos+salt)
                self.assertEqual(copied,256 if panel<6 else0)
                self.assertTrue(all(mem[panel%2][k*80+q]==-1 for k in range(256) for q in range(64,80)))
            self.assertEqual(sorted(copied_positions),list(range(256*400)))
            self.assertEqual(len(copied_positions)*4,409600)

''' + s[end:]
# Correct new constructor workspace in the synthetic real-worker fixture too.
s = s.replace("x.shape[1]*96+16+(w.shape[0]*112+16 if x.shape[-1]==100 else 0)",
              "x.shape[1]*(160 if (x.shape[1],x.size//x.shape[1],w.shape[0])==(256,400,256) else 96)+16+(w.shape[0]*112+16 if x.shape[-1]==100 else 0)")
s = s.replace('else16', 'else 16').replace('else0', 'else 0')
p.write_text(s)
(B / 'README.txt').write_text(
    'One Lean-modelled two-buffer software-pipelined copy/compute schedule. Exact primary only. '
    'Variant0 baseline full-panel copy and variant1 next-panel four-row pieces after each main M6 '
    'microkernel share enlarged primary scratch:40960+16floats (163904bytes), vs baseline98368bytes. '
    'Priming, all409600validcopybytes, final cleanup, NTmainoutput and SFENCE remain timed. '
    'No prefetch hints, no FMA reassociation, no per-call allocation. Current panel read-only, next '
    'panel complete after64 of168 main calls; final Width16 copies nothing. Same cached unaligned '
    'output fallback and all other shape algorithms. Lean4.19.0 proof covers schedule/index invariants '
    'and arbitrary deterministic orderedFMA; C++/ISA correspondence is manual plus native gates. '
    'Exact90%winnerbd709f01variant1 stays frozen and measured. Same24432guardcalls/3053shapes EACH '
    'optimized/sanitizer,280numerics/35captures BEFORE3465batches/1215checks,3process/2aligned/+16/'
    '7rounds/anchors/min50ms. All target generation/execution/inspection ECE-only. No adoption.\n')
(B / 'bottleneck_model.json').write_text(json.dumps({
    'state':'one untested scheduling hypothesis; no speed prediction',
    'profile':'archives/experiments/32_winner_load_attribution/independent_load_profile_review.json',
    'hypothesis':'Interleaving independent next-panel four-row copies and current-panel microkernels may overlap source delivery.',
    'costs':['same409600validcopybytes', 'extra copy-call/branch/address work',
             '65536 extra retained scratch bytes for both same-library variants',
             'larger live cache footprint', 'same output/fence/cleanup'],
    'limits':'Software interleaving does not guarantee hardware overlap. Long-load samples are not exclusive time.',
    'proof':'proofs/panel_copy_overlap/PanelCopy.lean'},indent=2)+'\n')
print(B)
