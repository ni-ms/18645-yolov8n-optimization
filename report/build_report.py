#!/usr/bin/env python3
"""Four-page report from verified ECE evidence; never runs a native kernel."""
import json,sys
from pathlib import Path
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Image
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import Font
ROOT=(Path(__file__).resolve().parents[1] / '.project')
pdfmetrics.registerFont(Font('Body','Helvetica','WinAnsiEncoding'))
pdfmetrics.registerFont(Font('BodyB','Helvetica-Bold','WinAnsiEncoding'))
pdfmetrics.registerFontFamily('Body',normal='Body',bold='BodyB')
NAVY=colors.HexColor('#143244');TEAL=colors.HexColor('#246b80');GREY=colors.HexColor('#586773')
styles={
 'title':ParagraphStyle('title',fontName='BodyB',fontSize=17,leading=20,textColor=NAVY,spaceAfter=7),
 'h':ParagraphStyle('h',fontName='BodyB',fontSize=11.6,leading=14,textColor=NAVY,spaceBefore=7,spaceAfter=5),
 'body':ParagraphStyle('body',fontName='Body',fontSize=9.4,leading=11.8,spaceAfter=6),
 'small':ParagraphStyle('small',fontName='Body',fontSize=7.3,leading=9.1,spaceAfter=4,textColor=GREY),
 'cell':ParagraphStyle('cell',fontName='Body',fontSize=8.1,leading=10.3),
 'head':ParagraphStyle('head',fontName='BodyB',fontSize=8.1,leading=10.3,textColor=colors.white),
 'equation':ParagraphStyle('equation',fontName='BodyB',fontSize=9.5,leading=13,textColor=TEAL,spaceAfter=7),
}
flow=[];statements=[];current_page=1

def record(kind,text,claims,line):
 statements.append(dict(statement_id=f'S{len(statements)+1:02d}',page=current_page,source_file='report/build_report.py',source_line=line,kind=kind,content=text,claim_ids=claims))
def p(text,style='body',claims=''):
 record('p',text,claims,sys._getframe(1).f_lineno);flow.append(Paragraph(text,styles[style]))
def h(text):
 record('h',text,'',sys._getframe(1).f_lineno);flow.append(Paragraph(text,styles['h']))
def table(rows,widths,claims=''):
 record('table',rows,claims,sys._getframe(1).f_lineno)
 data=[[Paragraph(str(c),styles['head' if i==0 else 'cell']) for c in row] for i,row in enumerate(rows)]
 t=Table(data,colWidths=widths,hAlign='LEFT');t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),NAVY),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.HexColor('#f1f5f6'),colors.white]),('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),6),('RIGHTPADDING',(0,0),(-1,-1),6),('TOPPADDING',(0,0),(-1,-1),4),('BOTTOMPADDING',(0,0),(-1,-1),4)]));flow.extend([t,Spacer(1,4)])
def page():
 global current_page
 flow.append(PageBreak());current_page+=1

def footer(c,d):
 c.setFont('Body',7.4);c.setFillColor(GREY);c.drawString(43,25,'18-645 Project 2   Nikhil Sharma   29 October 2026');c.drawRightString(569,25,f'{d.page} / 4')

p('YOLOv8n FP32 pointwise convolution','title')
p('Nikhil Sharma | Native ECE study | Original study and full placement-controlled follow-up','small',claims='')
h('1  Computation and machine limits')
p('My assigned 1x1 kernel mixes channels at one spatial position and occurs at 25 eligible nodes per resolution [1, A:validation.json]. The study supports batch-one dense FP32 NCHW, one group, unit stride/dilation, zero padding, optional bias and identity activation. Let S=H*W, C be input channels and O output channels:',claims='C01,C03')
p('Y[o,s] = b[o] + sum over k=0..C-1 of W[o,k] X[k,s]','equation',claims='C02')
p('Each (o,s) is independent. Within one dot product, bias initialization, ascending-k accumulation and the final store are dependent. Spatial SIMD computes eight independent positions per YMM, broadcasting a shared coefficient. Multiple output channels reuse input vectors. Buffers are contiguous and nonoverlapping; context creation copies weights/bias and validates size products. [B:include/p2.h, src/p2.cpp; A:validation.json]',claims='C02,C03,C04')
p('The native machine is ECE006, Intel Xeon E5-2640 v4 (Broadwell): 16 architectural YMM registers, AVX2/FMA, 32 KiB L1D, 256 KiB L2/core and 25 MiB L3/socket. The original study used CPU4/SMT24; the full alignment study used CPU18/SMT38 on the same socket, with all three workers pinned to CPU18. Pinning did not reserve the sibling. GCC 8.5.0 builds candidate/source OpenCV 4.12.0 at -O3, without fast-math and with implicit contraction off; Clang 20.1.8 builds separate ASan/UBSan. Binaries are unchanged. [A,H:repeat-*/environment.json; H:host.json; B:build/]',claims='C05,C25')
table([
 ['Operation on Broadwell','Latency (core cycles)','Reciprocal throughput / units'],
 ['Vector FMA, eight FP32 lanes','5, accumulator dependence','0.5 cycles; ports 0/1'],
 ['Vector load / scalar broadcast','Load &lt;=6 / broadcast &lt;=7','0.5 cycles each; load ports 2/3'],
 ['Vector store','Data-to-memory &lt;=5','1 cycle; store data + address'],
 ['ADD / simple LEA','1 / 1','0.25 / 0.5 cycles'],
 ['CMP r64,r64 (opcode 39)','1, either input to flags','0.25 cycles; ports 0/1/5/6'],
 ['JNE rel8 (JNZ, reads ZF)','Not supplied by primary record','0.50 port model, p0/6; harness 2.12'],
 ],[170,158,198],claims='C06')
p('Primary memory latencies are dependence-test upper bounds. ELF bytes identify CMP_39 and short JNZ; CMP is macro-fusible with JNZ in the Broadwell record. Branch latency is unreported; its generic harness throughput is not fused-loop timing. Bounds assume operand residency and stated fusion. [2; evidence/loop_control_characterization.json]','small',claims='C06')
p('Two FMA pipes x eight lanes x two operations = <b>32 FLOP/core-cycle</b>. The 76.8 GFLOP/s reference assumes nominal 2.4 GHz, not measured sustained AVX frequency. Five-cycle recurrence with two FMAs/cycle motivates ten independent accumulator chains. [2; docs/tile_reasoning.txt]',claims='C07,C08')
p('<b>Evidence keys.</b> B = results/collected/suite-target-20261029T024716Z. A = B/results/raw/suite-target-20261029T024716Z. P = results/processed. F = results/collected/unstable-followup-20261029T073245Z-1651678/results/raw/unstable-followup-20261029T073245Z-1651678. G = results/collected/alignment-probe-20261029T161024Z-1842396/results/raw/alignment-probe-20261029T161024Z-1842396. H = results/collected/alignment-rerun-full-20261029T174515Z-1883027/results/raw/alignment-rerun-full-20261029T174515Z-1883027. T = results/analysis/alignment-rerun-full-20261029T174515Z-1883027-offline. [1] evidence/proposal.docx and handout.pdf. [2] evidence/broadwell_instructions.json and loop_control_characterization.json. Hashes/primary links: docs/native_artifact_index.csv and docs/loop_control_characterization.md. Full findings: report/full_alignment_findings.txt.','small',claims='')

page()
h('2  Register tiles and the 5x16 versus 6x16 result')
p('For M channels and V spatial vectors, A=M*V accumulators plus V input vectors and one broadcast require R=A+V+1&lt;=16. The generator enumerates all 30 feasible pairs under this schedule. The optimistic bound T&gt;=max(A/2,5,(M+V)/2) excludes setup, stores, loop work, tails and cache effects. [B:configs/variants.json; docs/tile_reasoning.txt]',claims='C08,C09')
table([
 ['Tile','Chains','Source YMM','Useful FLOP/k','Initial FLOP/cycle bound'],
 ['2x16 / 3x16 / 4x16','4 / 6 / 8','7 / 9 / 11','64 / 96 / 128','12.8 / 19.2 / 25.6'],
 ['5x16 (80 outputs)','10','13','160','32'],
 ['6x16 (96 outputs)','12','15','192','32'],
 ['4x24 (96 outputs)','12','16','192','32'],
 ],[123,62,80,92,169],claims='C08,C09')
p('At V=2, M&lt;=6. Five channels first supply ten chains; six is the largest feasible M. Both share the same arithmetic ceiling. The sixth channel improves input reuse and amortizes fixed work over 20% more outputs, but reduces source register headroom from three registers to one. [B:src/tiles_generated.h; P:native_assembly_review.csv]',claims='C09,C12')
table([
 ['Native reduction property','5x16','6x16'],
 ['Accumulator / input / broadcast registers','ymm3..12 / 0,1 / 2','ymm3..14 / 0,1 / 2'],
 ['FMAs / input loads / broadcasts per k','10 / 2 / 5','12 / 2 / 6'],
 ['True instructions / k unroll','21 / 1','24 / 1'],
 ['Vector stack accesses / calls in loop','0 / 0','0 / 0'],
 ['FMA / recurrence / load bounds, cycles/k','5 / 5 / 3.5','6 / 5 / 4'],
 ],[242,142,142],claims='C11,C12,C13,C14')
p('Actual disassembly at 0x20e8..0x214a and 0x3948..0x39ba confirms ascending-k pointer updates. Bias broadcasts are copied into the second spatial accumulators; epilogues store ten/twelve vectors and issue vzeroupper. Integer-register saves are legal stack traffic. Both loops have two adds, cmp and jne. Assuming four-wide front-end delivery and cmp/branch fusion gives 5/5.75 cycles, which does not tighten the 5/6 FMA bounds. [B:build/libp2.disassembly.txt]',claims='C11,C12,C13,C14')
p('The original 35-shape result is 12 six-channel wins, two five-channel wins and 21 ties; the separate 16-case follow-up is all ties. The new full study controls input offsets independently in the same backing/context within each process, with output offset zero. Its focused decisions are:',claims='C09,C29,C32')

table([['Full-study input offset', '5x16 wins', '6x16 wins', 'Ties'], ['0 bytes mod64', '1', '13', '21'], ['16 bytes mod64', '0', '19', '16']],[185, 115, 125, 101],claims='C09,C29,C32')
p("The aligned 5x16 win is C=80,S=400,O=80: 66.57 versus 71.45 us. O=80 divides by five but leaves two six-channel cleanup outputs, consistent with a tail advantage without isolating its cost. The offset-input comparison ties; the earlier S=100 win also ties here. At O=1 both labels execute the common 1x8 fallback. Neither placement has a raw variant in every shape's tie set. [T:controlled_comparisons.csv, tested_placement_tie_sets.csv; B:src/p2.cpp]",claims='C09,C15,C29')
p('Input0 beats input16 on 28/29/28 shapes for raw 5x16/6x16/panel64; the rest tie. For 29 shapes, 4*S is divisible by 64: full-16 load geometry predicts 0% versus 50% line splits. The six S=100 shapes cycle four channel phases, predicting 25% at both bases; all six retain placement ties for these kernels. These are address counts, not measured split-load events. The earlier independent output-control probe supports input causality on one shape. [T:stride_alignment_model.csv, input_placement_contrasts.csv; G:repeat-*]',claims='C29,C31,C32')

p('The archived checker incorrectly labels 62/74 instructions as steady state: its intervals include setup, stores and ret. The original is preserved; a corrected compiler-assembly check and actual-binary review agree on 21/24. Exact tile-call diagnostics include ctypes, initialization and stores, so their rates are not pure-loop throughput. [A:assembly.json, diagnostic.json; P:native_assembly_review.csv]','small',claims='C11,C13')

page()
h('3  Layout and memory hierarchy decisions')
p('<b>Direct execution needs no materialized intermediate tensor.</b> With s=h*W+w, ((k*H+h)*W+w)=k*S+s. Contiguous loads and ascending reductions write final NCHW vectors directly. The address/induction/bounds proof establishes feasibility; 17,000 comparisons on 500 captures also witnessed zero packed bytes and zero conversion calls. Original-order ownership copies are retained. This does not establish universal performance superiority. [docs/intermediate_representation_proof.txt; A:layout_proof.json]',claims='C10,C16')
p('Packed output-channel SIMD instead uses P-position by eight-channel tiles, P=4 or 12, with Op=8*ceil(O/8). Weight/bias padding is zero; invalid output channels are discarded:',claims='C17,C19')
p('Xp[s*C+k] = X[k*S+s]<br/>Wp[(ob*C+k)*8+l] = W[(8*ob+l)*C+k]<br/>Yp[s*Op+o] converts back to Y[o*S+s]','equation',claims='C18')
p('Weights pack once at construction; input/output conversions recur on every public call with preallocated scratch. Prepared math omits them. In the full study, separately measured pack/unpack medians sum to 9.8%-66.9% of packed12 public latency across both placements, a cost-scale comparison rather than additive attribution. [B:src/p2.cpp; T:performance_recomputed.csv]',claims='C19,C21')
table([['Full raw comparison: first / second', 'Input0: wins/losses/ties', 'Input16: wins/losses/ties'], ['Best direct / best packed', '29 / 6 / 0', '20 / 9 / 6'], ['Packed12 / packed4', '34 / 0 / 1', '34 / 0 / 1'], ['5x16 panel64 / output-major 5x16', '24 / 0 / 11', '27 / 1 / 7'], ['5x16 panel256 / output-major 5x16', '20 / 0 / 15', '21 / 0 / 14'], ['Panel64 / panel256', '11 / 1 / 23', '14 / 1 / 20']],[280, 123, 123],claims='C17,C23,C29')
p('The direct working set is 4*(CS+OC+OS+O) bytes; packed extra storage is 4*(SC+S*Op+Op*C+Op). At C=O=32,S=25600, direct data occupy 6.25 MiB. At C=512, panel64 input is 128 KiB and panel256 input is 512 KiB versus 256 KiB private L2. Spatial-panel-major traversal can bound input reuse across output groups, but no cache-miss experiment proves why it wins. [P:workloads.csv; B:src/p2.cpp]',claims='C22,C23')
p('The pressure controls avoid vector spills by changing reuse: 3x32 uses 13 YMM and 12 memory-operand FMAs plus three broadcasts/k; 5x24 uses 16 YMM and 15 such FMAs plus five broadcasts. Two load ports tighten optimistic bounds to 25.6/24 FLOP/core-cycle. Packed12 uses 14 YMM, but a scalar stack compare load gives 14 reads/k and a 27.43 load-port bound. These are models, not measured loop rates. [P:native_assembly_review.csv; B:build/libp2.disassembly.txt]',claims='C11,C14,C20')
p('All six aligned-input packed wins are S=100 shapes. 6x16/4x24 splits 14/10/11 at input0 and 14/15/6 at input16. Fused 5x16/4x24 beat their separate controls on 33/32 aligned and 31/33 offset shapes; remaining cases tie. Shared FMA cleanup limits interpretation. [T:controlled_comparisons.csv, performance_recomputed.csv]',claims='C09,C15,C29,C30')
table([['Complete external copy path', 'Input0: copy/raw/tie', 'Input16: copy/raw/tie'], ['Copy + 5x16', '0 / 18 / 17', '26 / 4 / 5'], ['Copy + 6x16', '0 / 20 / 15', '26 / 6 / 3'], ['Copy + 5x16 panel64', '0 / 15 / 20', '21 / 4 / 10']],[250, 138, 138],claims='C29,C33')
p('Every copy path includes recurring NumPy copy, native call and wrapper overhead; scratch is preallocated (25,600..4,915,200 logical bytes, plus 128 backing bytes). At O=1 copying costs about 2.12..2.22 times raw offset-input latency. This is not isolated memcpy latency or an implemented native dispatch API. A blanket copy rule is unsupported. [T:copy_counts.csv, controlled_comparisons.csv; H:driver_sources/tools/rerun_alignment.py]',claims='C19,C29,C33')
p('Concat, Sigmoid/Mul and DFL neighbors constrain cross-operator layouts. Compatible consumers and shared-format propagation are outside this isolated-layer implementation; no measured shared-layout benefit is claimed. [evidence/graph_neighbors.json]','small',claims='C24')

page()
h('4  Correctness and measured performance')
p('At |error|&lt;=1e-4+1e-4*|reference|, all 39 variants again passed 90,544 comparisons: 324 synthetic shapes, bias/no bias, changed inputs, unaligned buffers/ownership and 500 captures against FP64/OpenCV. The full matrix adds 19,320 checked outputs at both input placements, including complete copy paths. [H:validation.json, repeat-*/output_checks.jsonl]',claims='C04,C25,C26,C33')
table([
 ['Native evidence','Result'],
 ['Development maximum absolute / normalized error','1.9640717e-5 / 0.1257476 of tolerance'],
 ['Optimized guard pages; separate Clang ASan/UBSan','64,116 calls each; 411 shapes; passed'],
 ['Original exact tiles; rechecked zero-packed witness','216 checks / 36 functions; 17,000 comparisons; passed'],
 ['Original locked-policy first-100-image layer replay','5,000 cases passed; max error 2.2888184e-5 vs OpenCV'],
 ],[289,237],claims='C25,C26,C27')
p('Memory checks passed again on the identified native binaries. The original 5,000-case replay validates that original locked policy only; no new policy was selected/replayed or substituted into the detector. [H:guard_pages.log, sanitizers.log; A:validation_100.json]',claims='C25,C27,C30')
flow.append(Image(str(ROOT/'report/generated/figures/full_alignment_performance.png'),width=526,height=161.85))
p('Figure 1. Full-study public Conv+bias rates on the same 35 captured shapes. Left: input0; right: input16; output0 throughout. Median of process medians; whiskers span process medians, not confidence intervals. Candidate conversions and OpenCV setInput+forward are timed; setup/immutable weight preparation are excluded. [T:performance_recomputed.csv; figures/full_alignment_performance.png]','small',claims='C28,C29')
table([['Full public implementation', 'GFLOP/s range: input0 / input16', 'Max FLOP/user-cycle: 0 / 16'], ['OpenCV source', '2.26..76.70 / 2.27..74.89', '23.37 / 23.39'], ['5x16', '13.29..76.91 / 10.68..58.97', '24.56 / 18.78'], ['6x16', '13.44..71.82 / 10.86..56.95', '22.81 / 18.24'], ['5x16 panel64', '12.88..79.53 / 10.21..66.47', '25.49 / 21.21'], ['Packed12 public', '2.27..48.23 / 2.28..47.82', '15.29 / 15.31']],[175, 195, 156],claims='C07,C30,C31')
p('All 69,090 accepted batches meet 50 ms; one short attempt is retained/retried. All have valid hardware user cycles. Compare medians of process medians; separate only when gap&gt;max(2%, both process ranges). This is descriptive. Original, follow-up, probe and full-study samples are never pooled. [T:review.json; H:repeat-*/samples.jsonl]',claims='C28,C29,C31')
p('Residual variation remains: 305/3,010 public cells exceed 10% range; median ranges are 3.27%/3.31%, maxima 35.19%/56.81%. Only one sample is flagged for >=2% descheduling; no major faults occur. Sibling38 exceeds 10% busy in 21/8,270 coarse observer windows. Those logs and varying external page offsets do not isolate every cause; all qualified samples remain. [T:forensic_summary.json, public_cells_over_10pct.csv]',claims='C05,C29,C31,C32')
p('The 25.49 public FLOP/user-cycle maximum is 79.64% of the modeled 32 ceiling, not pure-loop throughput. Sustained AVX frequency, precise hardware attribution and replay of any changed policy: _____ &lt;to do&gt;. Two tested input offsets/output0 do not cover all legal placements. [T:public_peak_comparison.csv, review.json]','small',claims='C07,C27,C30,C31,C32,C33')

p('The original perf trace confirms runFastConv -> opt_AVX2::convBlock_F32 and packInputData for s320-i001-n006 only. I retain the original locked policy as a reproducible correctness choice, not a universal optimum. [A:baseline_trace/perf-report.txt, validation_100.json; report/full_alignment_findings.txt]','small',claims='C05,C27,C30')

out=ROOT/'report/generated/pdf/technical_report.pdf';out.parent.mkdir(parents=True,exist_ok=True)
(ROOT/'report/report_statements.json').write_text(json.dumps(statements,indent=2)+'\n')
doc=SimpleDocTemplate(str(out),pagesize=(612,792),leftMargin=43,rightMargin=43,topMargin=38,bottomMargin=49,title='YOLOv8n FP32 pointwise convolution',author='Nikhil Sharma')
doc.build(flow,onFirstPage=footer,onLaterPages=footer)
print(out)
