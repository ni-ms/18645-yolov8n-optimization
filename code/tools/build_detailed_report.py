#!/usr/bin/env python3
"""Create a separate expanded report while retaining every compact-report block.

This is document authoring only: no target execution or assembly access.
The classmate's attachment is not an input to this builder.
"""
from pathlib import Path
import hashlib
import json

ROOT = (Path(__file__).resolve().parents[2] / '.project')
source = ROOT / 'report/report.tex'
text = source.read_text()
markers = [
    ('kernel', r'\section*{1. Kernel Description}'),
    ('peak', r'\section*{2. Performance Peak}'),
    ('chains', r'\qa{2(d)}'),
    ('tiles', r'\section*{3. Kernel Design and Assembly}'),
    ('assembly_review', r'\qa{3(c)}'),
    ('twelve', r'\textbf{Why 12-by-8'),
    ('reuse', r'\qa{3(d)}'),
    ('kernel_source', r'\qa{3(e)}'),
    ('layout', r'\section*{4. Layout and Memory Hierarchy}'),
    ('capacity', r'\textbf{Capacity and address effects.}'),
    ('alignment_matrix', r'\textbf{Full alignment study.}'),
    ('fusion_scope', 'The shown kernel implements bias'),
    ('measurement', r'\section*{5. Measured Results and Interpretation}'),
    ('original_peaks', r'\qa{5(b--c)}'),
    ('current_figure', r'\includegraphics[width=\linewidth]{generated/current91/current_results.pdf}'),
    ('current_result', r'\textbf{Retained primary:'),
    ('opencv', r'\textbf{Matched OpenCV comparison.}'),
    ('targets', r'\textbf{What remains below target.}'),
    ('validation', r'\textbf{Validation.}'),
    ('limits', r'\textbf{Limits.}'),
    ('evidence', r'{\scriptsize\raggedright\textbf{Evidence.}'),
    ('end', r'\end{document}'),
]
positions = [text.index(marker) for _, marker in markers]
assert positions == sorted(positions)
blocks = {}
for (name, _), first, last in zip(markers, positions, positions[1:]):
    blocks[name] = text[first:last].replace(r'\newpage', '').strip() + '\n\n'

preamble = text[:text.index(r'\begin{document}')]
preamble = preamble.replace(r'\setlength{\emergencystretch}{1em}', r'\setlength{\emergencystretch}{3em}')
preamble = preamble.replace(r'\setlength{\parskip}{3pt}', r'\setlength{\parskip}{4pt}')
preamble = preamble.replace(r'\fancyhead[R]{\small Project 2}', r'\fancyhead[R]{\small Project 2: detailed report}')
preamble = preamble.replace('Kernel Design and Performance}', 'Detailed Kernel Design and Performance}')
preamble += r'''
\newcommand{\detail}[1]{\par\noindent\textbf{#1}\enspace}
\begin{document}
{\Large\bfseries YOLOv8n FP32 Pointwise Convolution\par}
{\normalsize Detailed kernel design and performance analysis\par}
{\small Nikhil Sharma \hfill 31 October 2026\par}
{\small Expanded companion to the four-page report; the original report is retained separately.\par}
'''

pages = []
pages.append(blocks['kernel'] + r'''
\detail{What the equation means in this kernel.}
A pointwise filter combines channels at one spatial position. It does not scan a spatial neighborhood. For fixed output channel $o$, the coefficient $W[oC+k]$ is reused at every position $s$. For fixed $s$, the same input value contributes to several output channels. These two directions of reuse lead to the rectangular output tile rather than a separate scalar dot product for every output.

For the primary case, $C=256$, $O=256$, and $S=20(20)=400$. There are $OS=256(400)=102{,}400$ independent outputs, each with 256 ordered multiply-add updates. Counting one multiplication and one addition per update gives
\[
F=OS\,C(1+1)=256(400)(256)(2)=52{,}428{,}800\ \text{useful FLOP}.
\]
Bias initialization is part of execution but is excluded from this useful-work count. Loads, stores, address calculations and fences also consume cycles without increasing the numerator.

\detail{Why spatial SIMD is a natural starting point.}
In contiguous NCHW, positions $X[kS+s],\ldots,X[kS+s+7]$ are eight adjacent FP32 values. Broadcasting one weight lets an eight-lane FMA update eight different positions of the same output channel. Each lane retains its own ascending-$k$ reduction. No cross-lane sum or change to the public tensor layout is needed for correctness.

\detail{Public interface and buffer assumptions.}
The API in \path{include/p2.h} creates a context, copies the weights and optional bias, and accepts a current input/output pair for each call. Context creation checks dimension products; calls on one context are serialized. Input and output buffers are contiguous, nonoverlapping and valid for the declared extents. Ownership preparation is separate from recurring input conversion: changing the input requires fresh input processing on every call. The public output remains NCHW.
''')

pages.append(blocks['peak'] + blocks['chains'] + r'''
\detail{Latency and throughput answer different questions.}
Five-cycle FMA latency is the delay along one accumulator's dependency chain. Reciprocal throughput of 0.5 cycles/instruction is the rate possible with independent instructions. A single chain cannot use both FMA units continuously, but ten independent chains can fill the five-cycle gap:
\begin{center}\small
\begin{tabular}{@{}lrrrrrr@{}}
\toprule Issue cycle &0&1&2&3&4&5\\\midrule
First FMA slot &$a_0$&$a_2$&$a_4$&$a_6$&$a_8$&$a_0$, next $k$\\
Second FMA slot &$a_1$&$a_3$&$a_5$&$a_7$&$a_9$&$a_1$, next $k$\\\bottomrule
\end{tabular}
\end{center}
This schedule assumes operands are ready. It explains the chain count; it is not evidence that a real loop has no stalls.

\detail{Where the instruction-table rates come from.}
For one micro-operation that can use either of two equivalent ports, the isolated port bound is $1/2=0.5$ cycles/instruction. FMA uses ports 0/1, while loads and memory broadcasts share ports 2/3. Two loads and two broadcasts cannot both claim the full two-port capacity at once. One store-data port gives a one-store/cycle bound. ADD/CMP have a four-port model ($1/4=0.25$), while simple LEA has two eligible ports ($1/2=0.5$). Other instructions compete for the same resources.

The memory latency entries are upper bounds for particular dependence tests, not predictions for arbitrary cache or DRAM accesses. Likewise, $1/2.12\simeq0.472$ instructions/cycle describes the archived generic JNZ harness, not the branch latency of the convolution loop. The project has not measured the exact fused-pair latency or the sustained frequency during these timings. Its measured peak fractions therefore use hardware core cycles directly, with no assumed GHz conversion.
''')

pages.append(blocks['tiles'] + blocks['assembly_review'] + blocks['reuse'] + r'''
\detail{What the register expression includes.}
The $MV$ vector accumulators are live for the entire reduction. The $V$ input registers are reused across output channels, while one broadcast register holds the current scalar weight in all lanes. The bound $MV+V+1$ belongs to this resident-input schedule. Reloading inputs or changing SIMD orientation changes both the register count and the load work.

The operand bytes in the table are $V(32)+M(4)$ per reduction step: two 32-byte vectors plus five or six four-byte scalar broadcasts. Thus the useful-work ratios are $160/84=1.90476$ and $192/88=2.18182$ FLOP per explicitly requested operand byte. These are instruction-level reuse ratios, not measured DRAM arithmetic intensities.

\detail{The current unrolled loop is a separate emitted schedule.}
The 13/15-register and 21/24-instruction counts above describe the original one-step loops. The retained 91\% implementation uses ordered four-step unrolling. Its ECE-produced summary records 48 vector FMAs, 87 instructions and 16 YMM in the main U4 bodies, without vector stack accesses. The FMA issue floor for those four steps is $48/2=24$ cycles. An unrolled body can need additional temporaries, so its actual allocation need not equal the original 15-register source model. Static instruction counts and an arithmetic floor do not partition the measured full-call cost.
''')

pages.append(r'\section*{3. Alternative tiles: what the 12-by-8 experiment established}'+'\n'+blocks['twelve']+r'''
\detail{The limiting resource was different from the register budget.}
Both 12-by-8 orientations hold 96 scalar outputs in twelve vector accumulators, so they already exceed the ten-chain latency requirement. Twelve FMAs need at least $12/2=6$ issue cycles. Direct12 initially needs one input-vector load and twelve weight broadcasts, which require $13/2=6.5$ load-port cycles. The source-only schedule is therefore already load-limited before the two scalar stack reloads are counted:
\[
T_k\geq\max(6,5,6.5)=6.5,\qquad P\leq192/6.5=29.5385.
\]
The reviewed binary raises that load term to 7.5 cycles. These extra reads are scalar stack accesses, not spilled vector accumulators. Avoiding vector spills alone does not establish that a tile reaches the FMA peak.

\detail{Equal FLOP counts can require different numbers of reads.}
Six-by16 also performs 192 FLOP per reduction step, but it uses two input-vector loads and six broadcasts: $(2+6)/2=4$ load-port cycles, below its six-cycle FMA bound. Direct12 uses one vector load and twelve broadcasts. Although its source operands total $32+12(4)=80$ bytes, fewer than the six-by16 schedule's 88 bytes, it issues more load requests. A four-byte broadcast still consumes a load-port slot. Counting bytes alone therefore misses the resource that tightens the 12-by-8 bound.

\detail{Packed12 changes the SIMD axis.}
The packed kernel computes eight output channels in the eight lanes of a vector and keeps twelve spatial positions. Its activation transform makes input channels contiguous within a position:
\[
X_p[sC+k]=X[kS+s],\qquad O_p=8\lceil O/8\rceil,
\qquad Y_p[sO_p+o]\longrightarrow Y[oS+s].
\]
Weights pack once, but input packing and valid-output unpacking recur at the public NCHW boundary. Reading and writing each FP32 value costs $2(4)=8$ logical bytes, so the two conversions move $8CS+8OS$ logical bytes per call. Prepared-only computation omits those conversions and cannot establish the public-call winner.

This output-channel packing differs from the current six-channel kernel's packed weights. The current kernel still puts spatial positions in SIMD lanes and writes final NCHW output; its input scratch layout is a local performance choice.

\detail{The measurements explain why the idea stayed useful.}
In the original primary case, direct12 reached 14.3073 useful FLOP/cycle (44.71\% of peak), versus the original direct6's 13.4767 (42.11\%). It could beat that earlier six-channel implementation. Across the original corpus, packed12 beat packed4 on all 35 shapes; the locked policy kept packed12 on eight shapes. These observations explain the early promise without treating old calls as a matched test against the later 91\% baseline.

For direct12-by12, even ideal lane packing needs $\lceil12(12)/8\rceil=18$ accumulator registers before input or weight operands. A design of that size must change the schedule, split the tile or save partial sums. The current evidence does not test every such redesign and does not prove that all future 12-by-8 implementations are limited to the bounds above.
''')

pages.append(r'\section*{3. Current implementation: the arithmetic itself}'+'\n'+blocks['kernel_source']+r'''
\detail{Reading the excerpt.}
The twelve named accumulators cover six output channels and two spatial vectors per channel: $6(2)(8)=96$ outputs. In the current caller, $First=true$, so initialization broadcasts the six bias values. For each input channel, the two input loads supply positions 0--7 and 8--15. Every weight broadcast is reused by two FMAs, and both loaded vectors are reused across all six output channels.

The displayed block performs the first step of the ordered four-step body. The following blocks update each accumulator for $k+1$, then $k+2$, then $k+3$. Unrolling reduces loop-control frequency and changes scheduling opportunities while retaining the ascending accumulation order. It does not introduce a tree reduction or reassociate the FP32 sum.

\detail{How one tile contributes to a complete call.}
At $C=256$, one six-channel tile performs $192(256)=49{,}152$ useful FLOP. The primary has $252/6=42$ complete channel groups and $400/16=25$ spatial tiles, or $42(25)=1{,}050$ main tile calls. The final four channels add $2(4)(400)(256)=819{,}200$ FLOP:
\[
1{,}050(49{,}152)+819{,}200=52{,}428{,}800.
\]
All cleanup, stores and the streaming fence are included in public-call timing. Streaming stores have an output-alignment guard and a cached fallback. A later consumer's cache behavior is outside this isolated operator boundary, so these measurements do not establish a whole-network benefit from the store policy.
''')

pages.append(blocks['layout']+r'''
\detail{Why packing is optional for correctness.}
For a direct full tile, $kS+s+\ell\leq CS-1$ and $(o+m)S+s+\ell\leq OS-1$ when $k<C$, $m<M$, $\ell<N$, $o\leq O-M$, and $s\leq S-N$. A contiguous spatial vector therefore reads valid NCHW data and stores directly to its public output positions. The original direct implementation needs no im2col expansion. The later scratch copy is chosen for speed, with its cost retained in the benchmark.

\detail{The current caller makes the layout concrete.}
The following exact source is \path{diagnostics/block_major_input_v1/candidate.cpp}, lines 197--211. The retained variant takes the compact branch, so $XS=16$ and each 16-position block has its own $C\times16$ region.
\lstinputlisting[firstnumber=197]{generated/current91/current_driver.cpp}
For example, at $p_0=64$, $s=20$ and $k=3$, the compact element index is $1(256)(16)+3(16)+4=4{,}148$, and it holds original input index $3(400)+64+20=1{,}284$. This is a change in placement, not in the value or reduction order.

Six full 64-position panels and one 16-position panel cover $6(64)+16=400$ positions. A six-channel coefficient group occupies $6(256)(4)=6{,}144$ bytes, or 6 KiB. Together with one 16 KiB input block, that is 22 KiB of operands before other live data. The context retains the original scratch allocation: $4[256(96)+16]=98{,}368$ bytes. Capacity and contiguous addressing motivate reuse, but neither alone proves cache residency or a particular speedup.

'''+blocks['capacity']+r'''
\detail{The useful block is smaller than the complete tensor footprint.}
For the primary shape, the public tensors alone occupy
\[
B_{\rm public}=4(CS+OC+OS+O).
\]
\begin{center}\small
\begin{tabular}{@{}lll@{}}
\toprule Public tensor & Bytes at C256/S400/O256 & KiB\\\midrule
Input &$4(256)(400)=409{,}600$ &400\\
Weights &$4(256)(256)=262{,}144$ &256\\
Output &$4(256)(400)=409{,}600$ &400\\
Bias &$4(256)=1{,}024$ &1\\\midrule
Total &1,082,368 &1,057\\\bottomrule
\end{tabular}
\end{center}
The KiB column divides bytes by 1,024. This logical footprint excludes owned context copies and scratch. All weights plus one input/output panel and bias total $256+64+64+1=385$ KiB, more than private L2. The loop need not keep all of those bytes resident at once. Its smaller input/coefficient reuse window is the useful design quantity; capacity arithmetic alone cannot establish misses or attribute the measured gain.
''')

pages.append(blocks['measurement']+blocks['original_peaks']+r'''
\detail{Reading cycles, elapsed time and peak fraction.}
For a batch containing $n$ calls, the hardware counter gives user-core cycles $U$. Dividing by $n$ gives cycles per public call; dividing useful FLOP by that value gives useful FLOP/core-cycle. Peak fraction is dimensionless. Elapsed public-call ratios are computed separately, so neither the candidate nor OpenCV is assigned an invented sustained frequency.

Immutable weight/context setup is excluded from repeated calls. The candidate still pays every input copy, output conversion where needed, cleanup and fence. OpenCV is the recorded source build at its \code{setInput+forward} boundary. A prepared microkernel or a different fused operator would answer a different comparison.

'''+blocks['alignment_matrix']+r'''
\detail{Protocol and interpretation.}
The current five-shape experiments use three independent processes, two aligned input backings and a separate input+16 reference, seven rotated/reversed rounds and original bracketing anchors. Calibration targets 75 ms and accepted batches last at least 50 ms. The plotted dots are seven-batch medians. Their min--max spans describe the observed processes/backings; they are not confidence intervals or a significance test. Original Figure 1 instead uses its recorded 21-batch aggregation.

'''+blocks['validation']+r'''
The optimized guard build tests protected buffer boundaries and valid extents. The separate sanitizer build checks its instrumented execution. Numerical checks cover the declared references and tested cases. These checks support correctness within their recorded coverage; they do not by themselves establish stable timing or a faster algorithm.
''')

pages.append(r'\section*{5. Current 91\% result and remaining cycle budget}'+'\n'+blocks['current_figure']+blocks['current_result']+r'''
\detail{One retained binary, two separate experiments.}
Original block-major run:\par
{\small\code{block-major-input-v1-run-20261031T071830Z-3842696-c58af10f}}\par
Latest baseline remeasurement:\par
{\small\code{scratch-halfline-phase-v1-run-20261031T213535Z-4132496-d10734cd}}\par
Both identify the retained library beginning \code{533ab30d}, variant 1. Their intervals are kept separate. A modest shift in these observations is not a measured regression caused by a source change, because the retained binary is unchanged.

\detail{Latest per-shape choices and matched OpenCV ratios.}
\begin{center}\small
\input{generated/current91/five_shape_table.tex}
\end{center}
'''+blocks['opencv']+r'''
Each elapsed ratio is $t_{\rm OpenCV}/t_{\rm candidate}$ from the same process and input backing. The algorithms selected on the other four shapes are named separately; the primary block-major change is not credited for their results.

'''+blocks['targets']+r'''
The arithmetic-only floor is $52{,}428{,}800/32=1{,}638{,}400$ cycles/call. The 95\% budget leaves $1{,}724{,}631.58-1{,}638{,}400=86{,}231.58$ cycles for every other cost combined. The required further reduction is $100(1-c_{95}/c_{\rm current})$, not a subtraction of percentage points from peak utilization. It remains a performance target, not a demonstrated outcome.
''')

pages.append(r'\section*{5. Reliability, fusion opportunities and evidence}'+'\n'+blocks['limits']+r'''
\detail{What the observed variation permits us to say.}
Some timing cells have tight batches within a process but a shifted median in another process. Repeating batches therefore does not remove every placement/context effect. The 33 separated focused comparisons retain their direction, while exact speeds in unstable cells remain unresolved. Quiet gates and pinning do not reserve the entire physical core or eliminate all interference. Slow records remain part of the evidence.

The latest current-study minimum thread-CPU/elapsed ratio is 0.983802 against the predeclared 0.98 descheduling flag threshold. No short or flagged timing batches were removed from that run. Passing this check does not identify a physical cause for small cycle changes. Sample-location shares and overlapping hardware events likewise do not partition total CPU time into independent costs.

\detail{A fast arithmetic loop is different from a fast complete operator.}
The separate hot-cache study reached 97.602--98.519\% for one coefficient group and 97.015--97.778\% while cycling 42 groups. That microdiagnostic excludes recurring input preparation, omits the complete operator's four-channel cleanup and repeatedly uses one spatial tile/output pattern. It helps establish inner-loop headroom under favorable conditions, but it does not replace the approximately 91\% public-call result or establish whole-operator 95\%.

\detail{Proof, native correctness and speed.}
Lean proofs check stated layout/lifetime/ordered-reduction models. Manual correspondence connects those models to the implementation; it is not a mechanical proof of the C++ compiler or ISA. Guard, sanitizer and numerical runs then test the executable, and timing measures performance. A rejected performance trial can still be correct. The fixed-control all-five target and descriptive per-shape selections also remain separate; no new production dispatcher or 100-image replay has been adopted.

\detail{Memory traffic is a useful next hypothesis, with an explicit boundary.}
'''+blocks['fusion_scope']+r'''
For a hypothetical separately materialized activation on $T$ FP32 outputs, eliminating one intermediate write/read pair saves $2(4)T=8T$ logical bytes. At $T=102{,}400$, this is 819,200 bytes, or 0.78125 MiB. A compatible packed producer/consumer could avoid an unpack and a subsequent repack, saving $16OS$ logical bytes. Such arithmetic describes potential traffic, not measured savings or speedups.

The public contract currently returns NCHW with identity activation. Any SiLU epilogue needs its own register, accuracy and full-call checks; a Concat/layout handoff needs compatible strides, ownership and graph consumers. OpenCV already supports some activation/Concat fusion, so available savings must be established from the actual ECE graph rather than counted again from a diagram. These opportunities and the older worked traffic examples remain in companion sections S7/S8/S13.

\detail{Where the numbers and exact sources can be checked.}
The current full compute template is byte-identical across the historical/current baselines; its SHA256 begins \code{7ab1a6bd}. The current caller's source hash begins \code{993a3f92}. Complete hashes, both condition-median tables, 60 checked selected points, 30 latest OpenCV pairs and the original tile review are packaged under \path{generated/current91/}. Instruction timing inputs are the archived Broadwell records, not new measurements in this report. No target kernel execution, assembly generation or assembly inspection was performed on the Mac while preparing this document.

'''+blocks['evidence'])

assert len(pages) == 9
expanded = preamble + '\n\\newpage\n'.join(pages) + '\n\\end{document}\n'
coverage = []
for name, block in blocks.items():
    assert expanded.count(block) == 1, name
    coverage.append(dict(block=name, original_first_line=text[:positions[[n for n,_ in markers].index(name)]].count('\n')+1,
                         sha256=hashlib.sha256(block.encode()).hexdigest(), retained_verbatim=True,
                         detailed_page=next(i+1 for i,p in enumerate(pages) if block in p)))
for line in text[text.index(markers[0][1]):text.index(r'\end{document}')].splitlines():
    if line.strip() and line.strip() != r'\newpage':
        assert line in expanded, line
dest = ROOT / 'report/report_detailed.tex'
dest.write_text(expanded)
(ROOT / 'docs/report_detailed_coverage_20261031.json').write_text(json.dumps(dict(
    source='report/report.tex', source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
    detailed_source='report/report_detailed.tex', detailed_source_sha256=hashlib.sha256(dest.read_bytes()).hexdigest(),
    original_blocks=len(coverage), all_original_body_lines_retained=True,
    classmate_attachment_used_as_content=False, pages_planned=9, blocks=coverage,
    no_target_execution=True, no_assembly_access=True), indent=2)+'\n')
print('Separate detailed source written; all',len(coverage),'original content blocks and every original body line retained.')
