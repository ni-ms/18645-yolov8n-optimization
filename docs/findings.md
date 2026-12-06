# Experiment findings

Updated: 31 October 2026, America/Los_Angeles. [Current progress and next actions](../status.md) · [Project guide](../README.md)

The full alignment matrix, three-case diagnostic and whole-backing diagnostic are complete and independently reviewed. The whole-backing intervention establishes C512/panel64 input-backing sensitivity; the exact hardware mechanism and earlier C192 process shifts remain unresolved. No new production policy was selected or replayed. The primary LaTeX report and expanded supplement were reconciled on 31 October 2026 through Step 75, with exact-source C++ listings and measured vector graphs. Slides/notes, rehearsal and actual submission remain separate outstanding tasks.

**Historical starting point for the newer optimization:** The [panel5 v2 study](#panel5-course-v2) and [ECE tuning follow-up](#panel5-ece-tuning) are complete and independently verified. V2 missed80%; the improved candidate reaches **85.46–85.84% on C256/S400/O256** and **80.76–80.98% on C512/S400/O256** in all six aligned process/backing medians. The other three shapes and every90% target remain unmet. ECE-side assembly inspection and separate counter diagnostics informed the changes; raw assembly stayed on ECE.

**Historical systematic screen (superseded by the later scoped studies below):** systematic exact-winner profiling confirms identity activation, a measurable input-copy hot spot and cache/load/store stall signals. Direct input regresses; a same-layout copy implementation reduces paired primary cycles0.082–0.324% and reaches89.41–89.56% in a primary-only screen.90/95% remain unmet; earlier full-five results and below80% S100 evidence remain distinct. [Latest systematic outcome](#systematic-bottleneck-outcome). Original policy/official estimates unchanged.

**Latest matched frame (Step85):** one compact copy-loop interchange is0.147–0.609%slower than exact frozen533ab30d#1;reject. Candidate90.666–90.828%,exactbaseline90.961–91.219% in this separate frame. Primary90met/95unmet;predeclaredallfive>80unmet,descriptiveframemet. [Evidence](#block-first-copy). Baseline/currentformalreport and every earlier frame remain frozen.

**Latest diagnostic (Step83):** a fresh exact91% ECE region-sampling repeat independently verifies76,908samples/12passes,252A/A batches and zero loss/throttle. Main reduction is the largest sampled region; copy fractions remain period/process sensitive. An interactive region flame graph shows the derived hierarchy, not recorded call stacks or exclusive phase costs. [Fresh result](#region-profile-repeat-flame). Step82's80,209samples remain a separate verified run; no kernel change or additional full-five frame.

Read the [full matrix](#full-alignment-matrix), [timing audit](#timing-quality), [three-case diagnostic](#process-shift-diagnostic), and [whole-backing diagnostic](#whole-backing-diagnostic) for their complete evidence. The newer optimization sections below carry their own exact controls and target criteria. Earlier studies retain their own scope and wording. Statements about work being pending within those explicitly historical sections describe the state when that study was written.

## Contents

- [Original native study](#original-native-study)
- [Longer timing follow-up](#longer-timing-follow-up)
- [One-shape placement probe](#one-shape-placement-probe)
- [Recovered smoke and copy costs](#recovered-smoke)
- [Full alignment matrix](#full-alignment-matrix)
- [Timing repeatability audit](#timing-quality)
- [Returned three-case diagnostic](#process-shift-diagnostic)
- [Whole-backing diagnostic](#whole-backing-diagnostic)
- [Panel5 course v2 optimization study](#panel5-course-v2)
- [ECE tuning: observed80% on two shapes](#panel5-ece-tuning)
- [Fixed-shape specialization and counter diagnostic](#panel5-shape-specialization)
- [Interleaved six-channel layout](#panel6-layout-followup)
- [Stride and alternative tiles](#tile-followup)
- [Per-block copy and loop alignment](#chunk-copy-followup)
- [Weight-held compiler schedules](#weight-held-followup)
- [Compact panels and guarded prefetch](#compact-block-followup)
- [Four-position SIMD tail: all-five80% observed](#tail-vector-followup)
- [Paired output stores and later S100 control](#stream-output-followup)
- [Full-operator channel SIMD](#orientation-followup)
- [Reduction-major weights and valid-only output pitch](#reduction-major-followup)
- [Retained-kernel ordered unroll](#best-unroll-followup)
- [Ordered U4 panel/stride interaction](#unroll-layout-followup)
- [Ordered U4 cleanup/prefetch factorial](#u4-balance-followup)
- [13-study outcome checkpoint](#optimization95-followup-outcome)
- [Exact-winner profile and activation scope](#systematic-bottleneck-profile)
- [Profile-driven direct-input screen](#profile-driven-direct-screen)
- [Same-layout copy gain](#profile-driven-packbatch-screen)
- [Systematic follow-up outcome](#systematic-bottleneck-outcome)
- [Frozen 91% baseline: region cycles, A/A sensitivity and remaining gap](#systematic-region-profile)
- [Coarse copy/compute hardware-cycle timing](#copy-compute-timing)
- [Block-first compact copy traversal](#block-first-copy)
- [Hot-cache compute-ceiling diagnostic](#hot-cache-ceiling)
- [Serial32 scratch reuse inside outer64](#serial-subpanel32)
- [External BLIS/MKL numerical compatibility](#external-blas-comparison)
- [Fused first-use packing](#fused-pack-first-use)
- [Fresh ECE region-sampling repeat and flame graph](#region-profile-repeat-flame)

<a id="original-native-study"></a>

## Original native study

**Scope:** Historical notes for the original 35-shape study and early reporting revisions. Later-study pending statements below describe that earlier stage.

Final local reporting update on 29 October 2026

The report and plain-language version now state final limitations instead of drafting placeholders. Offline ELF/XML analysis supplies the exact CMP_39/JNZ Rel8 forms and primary CMP latency/throughput; the primary JNZ record has no latency entry. See docs/loop_control_characterization.md and evidence/loop_control_characterization.json. Original measurements and archives remain unchanged. Historical pending wording below describes the evidence at each study stage; the one-shape probe already establishes input-placement causality. The broader alignment/copy study still has no independently verified returned result here.

Pointwise convolution native findings

Evidence and scope

The verified ECE006 attempt suite-target-20261029T024716Z completed in 1,358.96 s
(22.65 minutes); its cached source-reference stage took 6.64 s. Earlier failed
setup attempts are excluded from that duration. It used GCC 8.5.0 for optimized
kernels and unmodified source OpenCV 4.12.0, and Clang 20.1.8 for ASan/UBSan.
All timing processes were pinned to logical CPU 4. Pinning did not reserve its
physical core or sibling. Evidence: [A]/complete.json, repeat-*/environment.json,
[B]/build/command.txt, build/opencv_reference_status.json and the compiler
producer string in build/guard_sanitized.

Path keys, relative to the project root:
[B] results/collected/suite-target-20261029T024716Z
[A] [B]/results/raw/suite-target-20261029T024716Z
[D] results/analysis/suite-target-20261029T024716Z
[P] results/processed
The archive and all audit/build hashes were independently checked without
loading any ELF binary on Mac. Frozen local captures match their imported
receipt, and archived source hashes match all three timing environments.
[D]/analysis_summary.json and tools/analyze_collected.py record this review.

Archive SHA256: fcbe5ea233d85784aa50d3bda81ee239ad902ec9a0cc6b2b2ddcb4a13876405c
Candidate SHA256: c580207a3ca581b5cf202fa23e94864662aeb9f28dece14fd04d008ee1b68662
DNN SHA256: 4d6318c6b53dd3a7499c546e2e7c4ac2466126e4fa8ed85e2f4ecb469f362fc1
Exact artifact hashes are also in docs/native_artifact_index.csv.

5x16 versus 6x16

Quantity per reduction channel       Source prediction  Native observation
Accumulator chains, 5x16 / 6x16      10 / 12            10 / 12 FMA destinations
Live-vector budget                  13 / 15            13 / 15 YMM used
Useful FLOPs                        160 / 192          10 / 12 eight-lane FMAs
Input loads; broadcasts              2+5 / 2+6          2+5 / 2+6
FMA / recurrence / load cycles       5/5/3.5; 6/5/4     Same instruction demands
Optimistic useful FLOP/core-cycle    32 / 32            Bound, not a measurement
Reduction unroll                    Ascending k        One k; ascending pointers
Vector spills or calls in reduction  Not required       None / none
True loop instructions              Unrefined          21 / 24
Evidence: [B]/configs/variants.json; build/libp2.disassembly.txt; [D]/direct_5_16.loop.json,
direct_6_16.loop.json; [P]/native_assembly_review.csv.

A=M*V, R=A+V+1, and T>=max(A/2,5,(M+V)/2) explain the common 32 bound at V=2.
Six channels perform 20% more work per iteration with the same two input loads,
but add a broadcast and two FMAs. Fixed loop work is two adds, cmp and jne.
Its greater reuse can help, while two extra accumulator vectors reduce source
register headroom from three registers to one. Neither tile spilled. Extra
register pressure alone therefore does not explain a 6x16 slowdown in this run.
Evidence: the source derivation in docs/tile_reasoning.txt and the exact loops.

The 5x16 loop at 0x20e8..0x214a uses ymm3..ymm12 for accumulators, ymm0/ymm1
for adjacent inputs, and ymm2 for broadcasts. The 6x16 loop at
0x3948..0x39ba uses ymm3..ymm14, ymm0/ymm1 and ymm2. Bias initializes one
vector per output channel then copies it into the second spatial accumulator.
The epilogues store ten/twelve vectors and issue vzeroupper; callee-saved
integer registers are pushed/popped. No reassociated reduction or k unrolling
was found. Direct-loop issue/load/recurrence bounds remain 5 and 6 cycles/k.
A conditional four-wide front-end model with cmp/branch fusion adds bounds
20/4=5 and 23/4=5.75; it does not tighten those ceilings. These are optimistic
resident-data models, excluding startup, stores, tails and cache/TLB effects.
Individual cmp/branch latency/throughput was not isolated: _____ <to do>.

The original [A]/assembly.json counted 62/74 instructions for these functions
because it selected a lexical region extending through stores and ret to a
backward null-bias setup branch. The archived output is unchanged. The reviewed
counts are 21/24, corroborated by compiler_assembly_rechecked.json in [D].
The future checker now prefers the shortest region with the same arithmetic
count. Do not treat the archived instruction_count as a steady-state count.

Public operations favor 6x16 on 12 shapes and 5x16 on 2, with 21 ties under the
predeclared rule. Examples (microseconds; parentheses are process range/median):
Case                    C,S,O          5x16           6x16          Decision
s320-i001-n024           64,1600,64     546.56 (0.49%) 493.31 (0.54%) 6x16
s320-i001-n199           80,400,80       72.07 (1.14%)  80.44 (0.75%) 5x16
s320-i001-n214           80,100,80       44.77 (0.09%)  46.16 (0.42%) 5x16
s320-i001-n121          192,1600,64    1068.17 (68.73%)1037.32 (59.80%) tie
Evidence: [P]/comparison_5x16_6x16.csv and all three [A]/repeat-*/samples.jsonl.

Both widths leave the same spatial remainder. O=80 divides by 5 and leaves two
6-channel cleanup outputs; S=100 leaves four spatial positions for either tile.
The two 5x16 wins are consistent with a cleanup advantage, but timings do not
isolate its causal contribution. At O=1 both variants use the same 1x8 channel
fallback, so their tie does not test 5x16/6x16 bodies. All 35 cleanup predictions
are in [P]/focused_5x16_6x16_model.csv; the implementation is [B]/src/p2.cpp.

Exact exported tile calls support correctness for 36 functions at six C values
(216 records). Their timings include ctypes overhead, bias and final stores;
they are not pure-loop cycle measurements. At C=256, 5x16 and 6x16 deliver
7.18 and 7.77 useful FLOP/user-core-cycle, respectively, over seven diagnostic
batches in one process. Capacity fits 32 KiB, but that is not proof of L1
residency. Evidence: [A]/tile_entry_checks.json and diagnostic.json.

Other tiles and refined pressure model

All 36 reviewed arithmetic loops preserve the declared fused/separate mode
and have no vector stack accesses or calls. The pressure controls avoided
spills by changing operand reuse: 3x32 uses 13 YMM and 12 memory-operand FMAs
plus three broadcasts per k; 5x24 uses 16 YMM and 15 memory-operand FMAs plus
five broadcasts. Two load ports imply >=7.5 and >=10 cycles/k, or <=25.6 and
<=24 useful FLOP/core-cycle, despite sufficient independent FMAs. The 4x24
separate multiply/add control uses 16 YMM by reloading one spatial input;
its nominal 17-value source budget did not force a vector spill. These are
compiler schedule observations, not buffer-overflow evidence. Artifacts:
[P]/native_assembly_review.csv, [D]/*loop.json and [B]/build/libp2.disassembly.txt.

6x16 versus 4x24 gives 12 wins, 11 losses and 12 ties. Fused 5x16 and 4x24 each
beat their separate multiply/add control on 31 shapes and tie on 4. The shared
FMA scalar/1x8 cleanup dilutes that arithmetic comparison for tail-heavy cases.
No pressure/non-FMA control is the numerically fastest candidate on any shape.
Evidence: [P]/controlled_comparisons.csv and selection.json.

Packing and traversal at the public boundary

Fastest direct versus fastest packed public operations: 24 direct wins,
6 packed wins and 5 ties. Packed P=12 beats P=4 on all 35 shapes. Prepared
packed math omits recurring conversions and cannot choose the public layout.
The sum of independently timed pack/unpack medians is 10.4%-69.2% of packed
public median time; this indicates conversion scale, not an additive time
breakdown. On C=256,S=100,O=256, packed12 public takes 252.91 us against
540.47 us for direct5x16; panel64 does not rescue this case (546.97 us).
Evidence: [P]/layout_comparison.csv, controlled_comparisons.csv and raw samples.

Panel64 versus the same 5x16 output-major traversal wins on 24 shapes, loses
on 2, and ties on 9. Panel256 wins on 18, loses on 1, and ties on 16.
Panel64 versus panel256 gives 13 wins, 1 loss and 21 ties. Capacity/reuse is a
plausible motivation, but no cache-miss experiment establishes the mechanism.
For C=512 the panel input alone is 128 KiB or 512 KiB; private L2 is 256 KiB.
Evidence: [P]/controlled_comparisons.csv, workloads.csv and [B]/src/p2.cpp.

The numerical-fastest list spans eight variants; no variant is in every
shape's tie set. Eighteen shapes have a singleton tie set and seventeen have
multiple tied choices. The already locked replay policy selects 27 direct
shapes (including 16 panel64) and 8 packed12 shapes. Its rule chooses the
lowest variant ID in each benchmark tie set, so it differs from the raw-fastest
list and should not be described as a unique optimum. Evidence:
[P]/selection.json; [A]/validation_100.json (policy hash fe72859d...0572b).
This original mixed policy is correctness-tested. Its placement-independent
performance choices are not established by the subsequent follow-up; no global
optimum or universal best tile follows.

Correctness and memory evidence

All 90,544 development comparisons passed at |error|<=1e-4+1e-4*|reference|.
The maximum absolute error is 1.9640717e-5; maximum normalized error is
0.1257476 of tolerance. For 5x16 and 6x16, FP64 maximum absolute error is
1.7939668e-5; captured OpenCV maximum is 1.9073486e-5. Target OpenCV equals
stored OpenCV exactly on all 500 development cases. Sources: [A]/validation.json
and [P]/numerical_errors.csv. Synthetic records cover bias/no bias, changed
inputs, unaligned buffers and ownership; the tests also reject overlap and
invalid sizes as specified in [B]/tools/validate.py and src/guard_pages.cpp.

Optimized guard pages and Clang ASan/UBSan each passed 64,116 calls over 411
shapes, including packed boundaries, read-only input and inaccessible original
weights/bias. The optimized and sanitized executables are different identified
builds; the sanitizer result is not mislabeled as a GCC optimized-binary run.
Zero-storage tests passed 17,000 comparisons on 500 captures with zero packed
bytes and zero conversion calls. The address/induction/bounds proof remains
separate from these executed witnesses. Evidence: [A]/guard_pages.log,
sanitizers.log, stages.json, artifact_identities.json and layout_proof.json.

All 5,000 selected-policy layer replays passed across 100 images at each
resolution. Maximum replay errors are 2.0197618e-5 against FP64 and
2.2888184e-5 against OpenCV; maximum normalized error is 0.1840624. This is
isolated-layer replay from full-reference captures, not candidate substitution
into the detector and not detection-quality validation. Evidence:
[A]/validation_100.json and [B]/tools/validate_100.py.

Timing, variability and peak comparisons

All 32,340 unique timing rows were independently recomputed; medians agree
with archived performance.csv. Each cell has seven batch means in each of
three processes. Report median(process medians), process minimum/maximum and
range/median. A contender separates only when gap>max(2%, both process ranges).
This descriptive rule is not a significance test. Calibration targets 20 ms;
1,311 measured batches were shorter afterward (minimum 15.87 ms). No samples
were deleted or replaced. Evidence: [P]/performance_recomputed.csv and [D]/analysis_summary.json.

5x16 has median/max process ranges 2.13%/68.73%; 6x16 2.48%/59.80%; panel64
4.03%/72.18%. OpenCV is steadier at 1.51%/4.48%. Large variation is concentrated
in some cases; its cause is unresolved. Shared-core activity, cache/TLB/address
placement and system variation were not separately measured. No continuous
sibling occupancy record proves a quiet measurement window. Retain ties;
another ECE measurement would be needed to resolve unstable cases.

Public variant          Useful GFLOP/s range    FLOP/user-core-cycle range
OpenCV source           2.40..77.66             0.71..23.01
Plain C++               1.71..3.18              0.51..0.95
5x16                   13.71..71.04             4.07..21.09
6x16                   13.86..63.98             4.11..18.95
5x16 panel64           13.11..77.52             3.91..23.12
Packed12 public         2.44..53.43             0.72..15.87
Evidence: [P]/performance.csv and performance_recomputed.csv. These ranges
span different shapes and must not be paired as same-shape speedup bounds.

All timing rows supplied hardware user cycles with running/enabled ratio 1.
The calling-thread counter includes Python/public-call work and excludes
kernel mode. It is distinct from elapsed ns and from a pure tile loop.
OpenCV and panel64 reach at most 71.91% and 72.25% of the 32 FLOP/core-cycle
arithmetic ceiling over the measured public boundary. Their 77+ GFLOP/s
elapsed rates can exceed the 76.8 GFLOP/s nominal 2.4 GHz reference without
violating the 32-cycle ceiling. Effective sustained AVX frequency:
_____ <to do>. CPU MHz snapshots are not measurements of timed AVX frequency.

Actual baseline path and remaining limits

For s320-i001-n006 (C=32,S=6400,O=32), the perf call stacks show Net::forward ->
ConvolutionLayerImpl::forward -> runFastConv -> opt_AVX2::convBlock_F32, including
inlined FMA, and a separate packInputData path. Input/output copy work is also
visible, consistent with the setInput+forward Python boundary. This identifies
an AVX2 convolution path for the traced shape, not an assumed GEMM path or all
35 shapes. Evidence: [A]/baseline_trace/baseline.json; perf-report.txt lines
24-61; perf-script.txt, e.g. lines 28918-28924; and the hashed DNN library.
Attribution of every other shape: _____ <to do>.

Individual branch-dependence experiments, causal cache measurements, continuous
frequency/SMT monitoring, integrated candidate detector inference/detection
quality and shared packed layouts across operators remain _____ <to do>.
The completed archive preserves this successful attempt; earlier failed logs
remain on ECE and were not part of the copied completed archive. The archived
sources and measurements are unchanged; report-before-analysis.tar.gz preserves
the previous local report and evidence ledger in [D].

Timing follow-up update on 29 October 2026

The separate unstable-followup-20261029T073245Z-1651678 archive is verified.
All 24,640 rows exceeded 50 ms, but 555/640 public cells still have >10% ranges
and all 16 selected 5x16/6x16 comparisons are ties. CPU/thread diagnostics make
large off-CPU stalls an inadequate primary explanation. In all 16 cases input
alignment changes by 16 bytes in process 5, and direct 5x16 time and user-cycle
changes agree with cache-line crossing geometry. Other buffers co-vary; this
is an association, not a controlled input-only causal result. No sample is
dropped. Keep original 35-shape measurements separate; do not splice the new
ties into an aggregate winner count.

See report/timing_followup_findings.txt, results/processed/followup/ and
results/analysis/unstable-followup-20261029T073245Z-1651678/forensic_summary.json
for exact identities, diagnostic records and limits. The original correctness,
assembly and locked-policy replay evidence is unchanged. A stable alignment-aware
performance choice and isolated alignment causality remain _____ <to do>.

Controlled alignment probe update on 29 October 2026

The verified alignment-probe-20261029T161024Z-1842396 confirms an input-placement
effect on C=192,S=1600,O=64: same context and backing allocations, independent
input/output offset controls. At fixed output offset zero, input +16 bytes
increases elapsed medians by 41.7% (5x16), 39.1% (6x16) and 48.2% (panel64).
All 18 within-process input contrasts slow in elapsed time and user cycles;
output-only contrasts remain unseparated by the descriptive rule. All 252
samples are duration-qualified; fixed-condition process ranges are 1.33%-5.76%.
This moves input placement beyond correlation for this one shape. It does not
prove all other shapes or isolate the specific split-load/cache/TLB mechanism.
Earlier archives, original counts and follow-up ties are not replaced.

See report/alignment_probe_findings.txt, results/processed/alignment_probe/ and
results/analysis/alignment-probe-20261029T161024Z-1842396/analysis_summary.json for exact identities
and limits. Probe preparation copies remain outside timing and are not a
recurring-copy-free public-operation performance claim.

<a id="longer-timing-follow-up"></a>

## Longer timing follow-up

**Scope:** Historical five-process, 16-case follow-up; keep its ties separate from the full matrix.

Timing follow-up findings on 29 October 2026

Conclusion

The longer batches and quiet-core checks did not resolve cross-process timing
variation. The new records identify uncontrolled memory placement as a strong
explanatory factor. In every selected case, process 5 changed the input's
alignment by 16 bytes, and the 5x16 time/cycle change agrees with whether its
32-byte vector loads cross 64-byte cache-line boundaries. This is an observed
association, not an isolated proof that input alignment alone caused the change.
Output, weights/bias and unobserved internal placement can also co-vary.

The official five-process 5x16/6x16 decision is a tie on all 16 cases. No sample
is discarded and process 5 is not treated as a bad outlier. It measured a
supported, different allocation state. Do not silently combine these results
with the original three-process protocol or revise the tie rule after seeing
this pattern. Correctness and the earlier ECE assembly findings are unchanged.

Evidence identity

Follow-up: unstable-followup-20261029T073245Z-1651678
Parent: suite-target-20261029T024716Z
Archive SHA256:
c473ed0375baf329daca12c6b78dc9405864fea0cd02c2b6d7b368f07495e9db
Unchanged native-library SHA256:
c580207a3ca581b5cf202fa23e94864662aeb9f28dece14fd04d008ee1b68662

Path keys from the project root:
F = results/collected/unstable-followup-20261029T073245Z-1651678/results/raw/unstable-followup-20261029T073245Z-1651678
D = results/analysis/unstable-followup-20261029T073245Z-1651678
P = results/processed/followup
A = results/collected/suite-target-20261029T024716Z/results/raw/suite-target-20261029T024716Z
B = results/collected/suite-target-20261029T024716Z

The archive SHA256, native/build/tensor/helper identities, all five worker
fingerprints, row uniqueness, durations, raw medians and paired decisions were
independently checked in tools/analyze_timing_followup.py. Sources:
F/run_config.json, complete.json, driver_sources, repeat-*/environment.json,
repeat-*/samples.jsonl; D/forensic_summary.json. No native library was loaded or
executed on Mac. Archived sources/results are unchanged.

What the follow-up measured

The fixed selection was the 16 original shapes where any public variant had
more than 10% process range/median. All 44 operations ran with the original
binary, source OpenCV and captured values. The amended protocol used five
processes, seven batches, 75 ms calibration, >=50 ms accepted durations,
additional warmups, counterbalanced order and <=10% core/sibling activity in
three-second gates. Inputs were not given controlled alignment. These changes
were recorded before execution. Evidence: F/run_config.json and driver_sources.

All 24,640 rows are complete, unique, duration-qualified and cycle-valid; zero
short attempts occurred. Actual duration min/median/max is 61.08/81.46/142.33 ms.
555 of 640 PUBLIC case/operation cells (86.7%) still have more than a 10%
process range. All 16 official 5x16/6x16 decisions are ties under the unchanged
max(2%, both relative process ranges) rule. Evidence: P/performance_recomputed.csv,
comparison_5x16_6x16.csv and D/forensic_summary.json. The remaining 19 original
shapes were not rerun, so there is no new 35-shape ranking or mixed-protocol
winner count. The original 12/2/21 count remains an original-run observation.

Scheduling and frequency evidence

All recorded batches have thread-CPU/elapsed >=0.9859 (median 0.9985), so none
triggered the diagnostic for losing >=2% wall time. Individual context switches
still occurred; this is not proof of zero interruptions. There were no major
page faults and only 44 batches with minor faults. Hardware cycle running ratios
were 1 throughout. These records make large off-CPU gaps an inadequate primary
explanation for the observed 15%-44% changes. Sources: F/repeat-*/samples.jsonl;
P/process_medians.csv; D/forensic_summary.json.

The observer captured 3,240 approximately one-second windows on CPUs 4/24.
CPU 24 activity median is zero, 95th percentile is 1%, and only three windows
exceed 10% (maximum 16.83%). CPU 4 is mostly fully busy, as expected for the
worker. One-second averages can miss short bursts, and batch rows lack absolute
wall timestamps for an exact activity join. Cache/uncore sharing with other
cores is not measured. Thus interference is constrained, not excluded.
Evidence: F/core_activity.jsonl, host.json and quiet-window logs.

Time changes persist in hardware user cycles per call. For s320-i001-n121,
process 5 takes 1.439 times the median of processes 1-4 in elapsed time and
1.440 times in user cycles/call. The corresponding cycle/thread-CPU-time ratios
are similar. A clock-speed-only or elapsed-scheduling-only explanation does not
account for this. These ratios include Python/public-call work and are not a
measurement of pure-loop AVX frequency. Source: P/process_medians.csv and
alignment_association.csv. Sustained AVX frequency remains _____ <to do>.

The allocation pattern

For each of the 16 cases, input address mod64 is identical in processes 1-4,
then increases by 16 mod64 in process 5. The public output and other buffer
placements also change. Internal context addresses were not exposed by the
unchanged ABI. Sources: F/repeat-*/<case>-allocation.json and P/allocation_offsets.csv.

All selected input-channel strides are multiples of 64 bytes. The reviewed
5x16/6x16 loops load 32 bytes at spatial offsets 0 and 32, advancing tiles by
64 bytes. With input base mod64 equal to 0 or 32, neither load crosses a
64-byte line. With base mod64 equal to 16 or 48, one of the two crosses a line
in each full 16-position group. This is an address-geometry calculation; the
measured cost of that mechanism alone has not been isolated. CPU information
records cache_alignment=64. Evidence: F/host.json; B/build/libp2.disassembly.txt
at 0x20e8 and 0x3948; P/alignment_association.csv.

Examples, 5x16 (processes 1-4 shown as their median; process 5 is one placement):
Case                 Input mod64   First-four us  Fifth us   Time ratio  Cycle ratio
s320-i001-n121         0 -> 16        1313.95        1891.37     1.439       1.440
s320-i001-n132        48 -> 0          832.60         651.24     0.782       0.781
s640-i001-n114        16 -> 32        3251.99        2240.16     0.689       0.684

Input-aligned-to-32 states are faster in this comparison in all 16 cases, both
in time and user cycles/call. For 5x16, only two cases exceed 10% range within
the first four observed placement-matched processes, while 15 exceed it across
all five. This exploratory 4-versus-1 contrast describes an association. It does
not authorize dropping process 5, treating four samples as a fresh declared
study, or estimating a confidence interval for the one-observation state.
The full official five-process ties remain in effect. Source: P/alignment_association.csv.

The effect is implementation-dependent in this sample. Across the 16 cases,
5x16 has median/max process ranges 25.30%/47.21%; 6x16 22.62%/42.76%; panel64
25.06%/47.12%. OpenCV source is 2.04%/7.00%, packed12 public 5.23%/9.51%, and
plain C++ 4.09%/9.38%. None of these latter three exceeds 10% on the selected
cases. This argues against a uniform system-wide slowdown as the whole story;
it does not show packing is universally fastest. Sources: P/performance_recomputed.csv
and D/forensic_summary.json.

Interpretation and next experiment

The public contract permits float-aligned buffers, and vmovups correctly handles
them. Alignment sensitivity is a performance issue, not evidence of a buffer
overflow or incorrect arithmetic. Frozen tensor hashes fix values, not their
allocation address. Longer timing windows cannot average away a persistent
allocation condition that differs across processes.

The causal confirmation still needed is a short within-process factorial
probe: hold binary, data values, weight/context ownership and backing allocations
fixed; deliberately shift input and output views independently by 0/16 bytes;
rotate those four conditions for the same kernels. Copy setup occurs outside
timing and must be labeled a sensitivity diagnostic, not a free recurring public
conversion. Input-only causality and internal-buffer contribution remain
_____ <to do>. An alignment-aware performance policy is not yet established.

Do not silently add alignment copies outside the public operation and claim a
speedup for unchanged unaligned callers. A deployment either guarantees a
stated alignment or includes the recurring conversion cost. The original
locked policy remains correctness-tested, but its timing rankings are conditional
on placement and protocol; they are not a stable universal or deployment policy.

The assembly review remains valid: 10/12 vector FMAs, ascending-k reduction,
13/15 YMM, no reduction calls or vector spills, 21/24 true loop instructions.
Original numerical/guard/sanitizer/replay passes remain intact. Evidence:
B/build/libp2.disassembly.txt, results/processed/native_assembly_review.csv and
A/validation.json, guard_pages.log, sanitizers.log, validation_100.json.

Controlled alignment probe update on 29 October 2026

The verified alignment-probe-20261029T161024Z-1842396 confirms an input-placement
effect on C=192,S=1600,O=64: same context and backing allocations, independent
input/output offset controls. At fixed output offset zero, input +16 bytes
increases elapsed medians by 41.7% (5x16), 39.1% (6x16) and 48.2% (panel64).
All 18 within-process input contrasts slow in elapsed time and user cycles;
output-only contrasts remain unseparated by the descriptive rule. All 252
samples are duration-qualified; fixed-condition process ranges are 1.33%-5.76%.
This moves input placement beyond correlation for this one shape. It does not
prove all other shapes or isolate the specific split-load/cache/TLB mechanism.
Earlier archives, original counts and follow-up ties are not replaced.

See report/alignment_probe_findings.txt, results/processed/alignment_probe/ and
results/analysis/alignment-probe-20261029T161024Z-1842396/analysis_summary.json for exact identities
and limits. Probe preparation copies remain outside timing and are not a
recurring-copy-free public-operation performance claim.

<a id="one-shape-placement-probe"></a>

## One-shape placement probe

**Scope:** Historical controlled probe on C192/S1600/O64. Subsequent full-matrix coverage is described in its own section.

Controlled alignment probe findings on 29 October 2026

Conclusion

Input alignment explains a large, reproducible part of the timing variability
for the tested layer (C=192, S=1600, O=64; s320-i001-n121). Changing only the input
pointer from 0 to 16 bytes modulo 64 slows all three tested kernels in all
three processes, at both fixed output placements. The same backing allocations,
weight context, binary and tensor values are retained within each process.
This moves the input-placement explanation beyond the earlier correlation.
It does not isolate the exact hardware mechanism or establish every other
shape's alignment sensitivity.

Results with output offset fixed at zero

Kernel             Input offset 0   Input offset 16   Elapsed increase
5x16                  1.287 ms          1.824 ms          41.7%
6x16                  1.238 ms          1.723 ms          39.1%
5x16 panel64          0.779 ms          1.154 ms          48.2%

Each cell is median(process medians), with seven batches in each of three
processes. Contrasts in this table are ratios of those displayed condition
medians. At fixed output offset 16, input shifts cause increases of 45.1%,
37.9% and 43.3%, respectively. Hardware user-cycle increases corroborate the
effect; for output offset zero they are 43.3%, 38.7% and 46.2%.

The within-process input contrasts also agree: all 18 comparisons (three
kernels x two fixed output placements x three processes) slow in both elapsed
time and hardware user cycles. The elapsed increases span 40.4%-45.7% for 5x16,
36.4%-41.9% for 6x16, and 41.2%-48.2% for panel64. No process is dropped.
Evidence: P/condition_performance.csv, factor_contrasts.csv and
within_process_input_effects.csv; G/repeat-*/samples.jsonl.

Output placement has a much smaller observed effect here. Holding input fixed
and changing output offset gives reported-median differences from -1.5% to
+3.5%. All six output-only contrasts are unseparated by the original descriptive
max(2%, both process ranges) criterion; all six input-only contrasts separate
with offset16 slower. This is not a formal significance test or evidence that
output alignment has zero cost.

Fixed-condition process ranges are 1.33%-5.76% across the 12 cells, versus the
much larger mixed-placement range in the preceding follow-up. Different process
counts/protocols prevent treating that range reduction as a controlled numeric
variance-reduction estimate. The decisive evidence is the within-process
factorial manipulation, not dropping the fifth process from the earlier run.

Identity and verification

Archive: results/alignment-probe-20261029T161024Z-1842396.tar.gz
SHA256: 1bf434316bc9d65d890c7bb37084d83e124600cd409efaab413271b1d774858e
Unchanged native library SHA256:
c580207a3ca581b5cf202fa23e94864662aeb9f28dece14fd04d008ee1b68662

Path keys relative to the project root:
G = results/collected/alignment-probe-20261029T161024Z-1842396/results/raw/alignment-probe-20261029T161024Z-1842396
D = results/analysis/alignment-probe-20261029T161024Z-1842396
P = results/processed/alignment_probe

The archive checksum, preserved helper/build identities, frozen case hashes,
single-context handles, backing allocations, address deltas, complete grid,
durations and raw medians were independently checked by
 tools/analyze_alignment_probe.py. G/performance.csv agrees with recomputation.
252 unique samples passed the >=50 ms duration rule, with no short attempts;
actual durations were 73.95..102.64 ms. All recorded cycle ratios were one,
thread CPU/elapsed was at least 99.75%, and no major faults occurred. All
condition outputs were checked against captured OpenCV. Packed bytes are zero.
Source: G/complete.json, protocol.json, driver_sources, repeat-*/environment.json,
repeat-*/complete.json and samples.jsonl; D/analysis_summary.json.
No native library was loaded or run on Mac. Earlier archives/policies are intact.

What is established, and what remains modeled

The native direct loops use vmovups to load two 32-byte spatial vectors at
relative offsets 0 and 32. Here the channel stride is 1600*4=6400 bytes, a
multiple of 64. At input base offset zero, both loads stay within 64-byte lines;
at offset16, one crosses a line in each full tile/reduction-channel update.
This address geometry is exact and matches the observed performance effect.
Source: collected original build/libp2.disassembly.txt, direct_5_16 at 0x20e8,
direct_6_16 at 0x3948, and G/repeat-*/environment.json.

This probe demonstrates an input-pointer-placement effect, but cannot assign
all extra cycles specifically to split loads, cache-bank effects, page-boundary
accesses, TLB effects or another memory subsystem mechanism. Those attribution
fields remain _____ <to do> until suitable hardware counters or further controls
are collected. The assembly still has the intended FMA reduction and no vector
spills/calls in either loop. Alignment changes performance, not correctness.

Relationship to the earlier study

For this same shape the earlier uncontrolled follow-up changed input mod64 from
0 to16 in its fifth process and raised 5x16 time/user cycles by 43.9%/44.0% versus
the first-four median. The controlled input-only result reproduces a comparable
41.7%-45.1% elapsed penalty, supporting alignment as a major explanation there.
All 16 earlier cases showed a matching placement/time/cycle association. Only
this one shape has now been subjected to the independent input/output control;
the other 15 remain association evidence rather than completed causal probes.

Do not merge original 35-shape data, 16-case follow-up and this one-case probe
into a new winner count. This does not establish a universal 5x16/6x16 winner.
A full placement-aware layout/tile policy remains _____ <to do>.

Practical consequence

Future measurements should state and control input/output alignment, or report
separate legal alignment conditions. Existing callers may supply float-aligned
buffers; vmovups correctly supports them. The result does not justify assuming
all public inputs are aligned. If alignment requires a recurring copy, its cost
belongs in the public operation. The probe's frozen-value copies happen outside
timing by design: it is a sensitivity experiment, not a free-conversion speedup.
For other layer shapes, channel-plane stride can also affect alignment; aligning
the tensor base alone does not necessarily align every channel plane.

<a id="recovered-smoke"></a>

## Recovered smoke and copy costs

**Scope:** Historical one-shape smoke/recovery review. References to a pending full study describe this earlier stage.

Verified alignment smoke and copy-cost review - 29 October 2026

Decision

The runner, unchanged native binary, regression checks and recurring-copy timing
boundary pass the smoke review. No further kernel rewrite is supported by this
result. Before the 35-shape full matrix, select a quieter permitted physical
core/SMT pair: CPU4/24 had observed sibling activity during measurements and
residual fixed-placement variation remains material. Do not describe alignment
control as a complete timing-variability fix. A 30-second same-socket preflight
is provided in recovery/scan_quiet_cores.py; it prints a full-run command only
when a pair passes all ten <=10%-busy windows. It does not reserve that core.
The full study keeps all qualified samples and the conservative tie rule.

Artifacts and integrity

Archive: results/alignment-resume-smoke-20261029T171518Z-1868886.tar.gz
SHA256: f66ca02f57e487d900df3e3f7865ab4d270e424a12f87bf639c17f959297bb14
Unchanged native library SHA256:
c580207a3ca581b5cf202fa23e94864662aeb9f28dece14fd04d008ee1b68662

Keys relative to the project root:
A = results/collected/alignment-resume-smoke-20261029T171518Z-1868886/results/raw/alignment-resume-smoke-20261029T171518Z-1868886
D = results/analysis/alignment-resume-smoke-20261029T171518Z-1868886-offline

The stdlib-only tools/analyze_alignment_rerun.py verified the archive checksum,
safe member inventory, prepared configuration and driver identities, native
and baseline identity records, CPU4 affinity, complete accepted/retry grids,
all output checks, allocation controls and independently recomputed medians,
ranges, comparisons and published counts. D/review.json records the review.
The original collected suite supplies the preserved native binary; the smoke
archive records its hash and target verification, rather than embedding it.
No native library was loaded or executed on Mac.

Recovery retained the first two completed processes and produced only process3
on the same CPU with the unchanged worker. The 38 source-attempt file hashes,
including reused checks/repeats, match their preserved copies. The prior busy
gate failure is retained in A/prior-failure.json and its quiet/activity logs.
Source: A/recovery.json, source_attempt_hashes.json and D/review.json.

Coverage

C=192, S=1600, O=64 (s320-i001-n121); 47 operations x two input offsets x seven
batches x three fresh processes = 1,974 accepted rows. Three short attempts
were preserved and retried; accepted durations start at 56.956 ms. All 552
before/after output checks passed. Reused regression evidence confirms 90,544
numerical checks on 500 development captures; optimized guards and separate
ASan/UBSan each passed 64,116 calls/411 shapes; zero-packing passed 17,000 checks.
Source: A/stages.json, validation.json, layout_proof.json, guard_pages.log,
sanitizers.log, repeat-*/output_checks.jsonl and D/review.json.

5x16 versus 6x16 first

Input offset     5x16 ms / process range     6x16 ms / process range    Decision
0               1.1864 / 9.58%              1.1540 / 7.79%             tie
16              1.7440 / 5.27%              1.6293 / 5.71%             6x16

At offset0 the 2.73% lower 6x16 median does not clear observed process variation.
At offset16 the 6.58% latency reduction (7.04% ratio gap) clears the 5.71% tie
threshold. These results are specific to this shape/placement and do not alter
the original 35-shape counts or the separate 16-case follow-up ties.
Source: D/controlled_comparisons.csv and process_medians.csv.

Input+16 increases raw 5x16/6x16/panel64 medians by 47.0%/41.2%/47.4% versus
offset0 in this smoke. The prior independent 252-sample probe gave comparable
effects, but the two protocols are not pooled. The original binary/assembly
review remains applicable; no instruction change was made for this smoke.
Source: D/input_placement_contrasts.csv; report/alignment_probe_findings.txt.

Complete recurring-copy comparisons

Times below are medians of three process medians, each from seven qualified
batches. Percentages are ratios of condition medians, not confidence intervals.

Kernel           Offset0: raw -> copy+kernel       Offset16: raw -> copy+kernel
5x16             1.1864 -> 1.2730 ms (+7.30%, tie) 1.7440 -> 1.2397 ms (-28.92%)
6x16             1.1540 -> 1.2212 ms (+5.82%, tie) 1.6293 -> 1.2255 ms (-24.78%)
5x16 panel64     0.7226 -> 0.7933 ms (+9.79%, tie) 1.0654 -> 0.8160 ms (-23.41%)

Each timed copy-path call includes np.copyto into preallocated aligned NCHW
scratch, the existing native kernel call and Python wrapper overhead. At
offset16 all three copy paths separate under the descriptive rule and improve
both time and user cycles in all nine within-process comparisons. At offset0
all three are formally tied under that rule, despite higher medians and higher
time/cycles in all nine within-process comparisons. Already aligned sources
therefore show no observed copying benefit on this shape.

Extra logical scratch is 1,228,800 bytes (1.171875 MiB); actual backing is
1,228,928 bytes including alignment slack. Setup allocates it outside timing;
each recurring copy is included. This is an external NumPy-copy wrapper, not
a newly implemented native API. The net difference between whole paths is not
an isolated memcpy latency: it also reflects different input addresses/cache
state and wrapper overhead. Do not derive standalone copy bandwidth from it.
Source: D/copy_costs.csv, within_process_copy_contrasts.csv and
controlled_comparisons.csv; A/driver_sources/tools/rerun_alignment.py and
repeat-*/s320-i001-n121-allocation.json.

Other comparisons on this one shape

Panel64 beats output-major5x16 and the best packed public operation at both
placements. Panel64/panel256 remain tied because panel256 ranges are large.
Packed12 beats packed4 at both placements. Prepared packed timing excludes
conversion and cannot choose the public path. No all-shape recommendation or
new policy/replay is established. Source: D/controlled_comparisons.csv and
tested_placement_tie_sets.csv.

Residual variability and shared-core evidence

19 of 86 public cells exceed 10% process range (15 at input0, four at input16).
The largest is aligned direct3x8 at 33.54%; panel256 ranges are 32.31%/25.50%.
Panel64 ranges are 14.51%/10.57%. These values retain all three processes.
Source: D/public_cells_over_10pct.csv and performance_recomputed.csv.

All 1,974 accepted samples have valid, fully scheduled hardware user cycles.
Thread CPU/elapsed is at least 99.643%; no >=2% descheduling flags or major
faults occurred. This constrains off-CPU explanations; it does not rule out
competition from the SMT sibling while this thread remains scheduled.
Input/output/scratch buffers have identical mod4096 values across processes:
2560/2688/2816 respectively. Fresh changes in these external low address bits
cannot explain the residual process variation in this run.

Sibling CPU24 exceeds 10% busy in 8/80, 6/79 and 1/78 one-second observer
windows across processes1/2/3, with maxima36.36%/18.18%/11.00%. Quiet gates only
check a preceding window; they do not reserve the sibling during later work.
Large cycle changes persist: aligned panel256 has a 34.55% process cycle range.
These are not simply identical cycle counts converted through different clock
rates; effective frequency remains unmeasured. Shared core/cache/memory
interference is plausible, but raw samples lack absolute
batch timestamps, so these coarse observations cannot attribute individual
batches or prove the complete cause. Exact attribution remains _____ <to do>.
Source: D/core_activity_summary.csv, process_diagnostics.csv,
forensic_summary.json; A/prior-core_activity.jsonl, core_activity.jsonl,
prior-quiet_windows.jsonl and repeat-*/samples.jsonl.

Next run

Choose a quieter allowed physical core pair on the original socket, then run
the full matrix with that one fixed logical CPU for every new process. This
is a separate study; do not pool it with CPU4 smoke measurements. Review all
fixed-condition ranges and retain ties after collection. Do not trim process1
or noisy cells from this smoke. Full-run estimates remain 1.5-2.5 hours, with a
57.575-minute timing floor; waiting/setup/calibration/checks add time.

Generalized copy/dispatch policy, other shapes, all legal placements, exact
hardware cause and validation of any newly chosen policy remain _____ <to do>.

<a id="full-alignment-matrix"></a>

## Full alignment matrix

**Scope:** Completed 35-shape study; original and placement-specific winner counts remain separate.

Full placement-controlled study: verified findings, 29 October 2026

Outcome and scope

The 35-shape full matrix completed and independently verified: 47 operations,
input offsets0/16 modulo64, output offset 0, seven batches and three processes.
All 69090 accepted rows and 19320 before/after output checks passed. One short
attempt was retained/retried. No restart is needed after the SSH disconnect.
The native library and source OpenCV baseline are unchanged. No new native
kernel, unconditional-copy policy or universal tile winner follows from this
study. Results support choices conditional on shape and tested placement.

Path keys, relative to project root:
R = results/alignment-rerun-full-20261029T174515Z-1883027.tar.gz
A = results/collected/alignment-rerun-full-20261029T174515Z-1883027/results/raw/alignment-rerun-full-20261029T174515Z-1883027
D = results/analysis/alignment-rerun-full-20261029T174515Z-1883027-offline
B = results/collected/suite-target-20261029T024716Z

Archive SHA256:
8f14fcf8a4d9936512f6b2fb63baf72a485358184b25e99899571798e7d6650f
Unchanged native library SHA256:
c580207a3ca581b5cf202fa23e94864662aeb9f28dece14fd04d008ee1b68662

D/review.json verifies the checksum, safe archive members, driver/config and
worker identities, actual source-baseline identities, complete accepted/retry
grids, reference checks, resource/counter records and raw medians. Published
results agree with independent recomputation. The original collected binary
was rehashed, as were local frozen tensors and compiled-source identities;
see D/diagnostics.py and forensic_summary.json. The amendment itself records
the target's binary/input verification rather than embedding every such byte.
No kernel was loaded, compiled, tested, sanitized or benchmarked on Mac.

All times below are medians of three process medians, each from seven qualified
batches. Separation requires ratio gap>max(2%, both relative process ranges).
These are descriptive decisions, not confidence intervals/significance tests.
No slow accepted sample or process was discarded. No old study was pooled into
these counts. Raw public comparisons exclude the three added copy wrappers
unless those paths are explicitly named.

5x16 versus 6x16 first: prediction, assembly and measurements

Property                         5x16                  6x16
Independent accumulator chains   10                    12
Live YMM budget / actual usage   13 /13                15 /15
Useful FLOPs per k               160                   192
Input loads / broadcasts / FMAs  2 /5 /10              2 /6 /12
True loop instructions          21                    24
Vector stack accesses / calls   0 /0                  0 /0
Optimistic FLOP/core-cycle       32                    32

The sixth channel amortizes the same two input loads/fixed loop work over 20%
more outputs while consuming two more registers. Both already provide enough
chains for the stated five-cycle/two-FMA model. Actual ECE disassembly preserves
ascending-k, unroll1, explicit FMA and no vector spills/calls. Six channels do
not gain a higher arithmetic ceiling. Source: B/build/libp2.disassembly.txt at
0x20e8..0x214a and 0x3948..0x39ba; results/processed/native_assembly_review.csv;
docs/tile_reasoning.txt. These models exclude cache, tails, setup and stores.

Input offset       5x16 wins      6x16 wins       ties
0                  1             13              21
16                 0             19              16

The aligned5x16 win is C 80/S 400/O 80 (s320-i001-n199):66.57us versus 71.45us,
with 5.32% maximum range versus 7.34% ratio gap. O 80 divides by 5 and leaves two
6-channel cleanup outputs, consistent with a tail advantage, without isolating
its causal cost. At input 16 the same case is86.82us versus 89.90us and tied.
The earlier O 80/S 100 win does not separate in this run. At O 1 both labels use
the common1x8 fallback and do not compare the5x16/6x16 bodies. Source:
D/controlled_comparisons.csv and stride_alignment_model.csv; B/src/p2.cpp.

The original CPU4 study's12/2/21 result and separate 16-case all-ties follow-up
are preserved as earlier results. They are not replaced by or added to this
new CPU18 study. The full test-set intersection of raw candidate tie sets is
empty at each input placement. Thus neither6x16 nor another fixed tested raw
variant belongs to every shape's tie set. Source: D/tested_placement_tie_sets.csv
and forensic_summary.json; report/native_findings.txt and timing_followup_findings.txt.

Alignment and mathematical address geometry

For raw5x16/6x16/panel64, input 0 separates from input 16 on 28/29/28 of35 shapes;
all remaining comparisons tie and none favor16. Median per-shape input 16/input 0
time ratios are1.359/1.301/1.396. These are unweighted descriptive shape medians,
not an end-to-end network speedup. Source: D/input_placement_contrasts.csv.

There are29 shapes with 4*S divisible by 64. For a full 16-position update, the
two 32-byte loads are modeled to have0% line splits at input 0 and 50% at input 16.
For the six S 100 shapes,4*S=400, or16mod64: channel starts cycle through four
phases. Their C values are multiples of4, so modeled split fractions are25%
at BOTH base placements. All six shapes retain placement ties for 5x16,6x16
and panel64. Aligning the base alone therefore need not align every channel.
These exact address counts agree with the measured pattern, but no hardware
split-load event was collected. Do not call this a measured split-load latency
or rule out cache/TLB/physical-page effects. Source: D/stride_alignment_model.csv;
B/build/libp2.disassembly.txt and src/p2.cpp.

The earlier independent input/output2x2 probe established the input cause on
C 192/S 1600/O 64 with both output placements. This full study extends independent
input controls across 35 shapes, while holding output0 only. It does not cover
all legal float-aligned external placements or fix internal context addresses.
Source: report/alignment_probe_findings.txt; A/run_config.json and
repeat-*/<case>-allocation.json; D/review.json.

Other raw tiles, packing and traversal (first/second/ties)

Comparison                             Input0          Input16
6x16 /4x24                             14/10/11        14/15/6
Best direct /best packed                29/6/0          20/9/6
Packed12 /packed4                       34/0/1          34/0/1
Panel64 /output-major5x16                24/0/11         27/1/7
Panel256 /output-major5x16               20/0/15         21/0/14
Panel64 /panel256                       11/1/23         14/1/20
Fused5x16 /separate multiply+add          33/0/2          31/0/4
Fused4x24 /separate multiply+add          32/0/3          33/0/2

All six aligned-input packed wins are S 100 shapes. At input 16 three additional
shapes favor packed public execution. Raw packed12 and OpenCV retain input 0/16
placement ties on all 35 shapes. This describes the public setInput/forward or
pack/compute/unpack boundary; it does not prove internal kernels have no
alignment sensitivity. Prepared packed math excludes recurring conversion.
The sum of separate input-pack/output-unpack medians is9.82%-65.52% of packed12
public latency at input 0 and 9.82%-66.94% at input 16, a cost-scale comparison
rather than additive attribution. Source: D/controlled_comparisons.csv,
performance_recomputed.csv and input_placement_contrasts.csv.

Panel64 is the lowest observed raw candidate on 20 aligned and 17 offset shapes,
but many panel64/panel256 comparisons remain tied. Working-set capacity/reuse
motivates traversal; no cache-miss experiment proves its mechanism. The original
assembly pressure/non-FMA models remain unchanged: overfull3x32/5x24 use memory
operands rather than vector spills; their25.6/24 ceilings are modeled, not
measured steady-loop rates. Sources: D/tested_placement_tie_sets.csv;
results/processed/native_assembly_review.csv; B/build/libp2.disassembly.txt.

Complete recurring alignment-copy costs

Input offset   Copy+kernel       copy wins    raw wins    ties
0              5x16              0            18          17
0              6x16              0            20          15
0              panel64           0            15          20
16             5x16              26           4           5
16             6x16              26           6           3
16             panel64           21           4           10

Every copy-path timed call includes np.copyto into preallocated,64-byte-aligned
NCHW scratch, the unchanged native kernel and Python wrapper overhead. Copy/raw
median ratios across 35 shapes are1.061/1.062/1.080 at input 0, and 0.794/0.834/0.802
at input 16 for 5x16/6x16/panel64. These are shape medians, not aggregate speedups.
Extra logical scratch spans25600..4915200 bytes, plus128 backing bytes for
alignment slack. The full pipeline is timed; its difference is not isolated
memcpy latency and must not be converted into a claimed memcpy bandwidth.
Source: D/copy_counts.csv; controlled_comparisons.csv includes per-case bytes;
A/driver_sources/tools/rerun_alignment.py and repeat-*/<case>-allocation.json.

Copying is not universally profitable even at input 16. At O 1, C 16/S 8400 and
C 16/S 33600, the raw path uses1x8 fallback; copying adds full-input traffic and
raises latency to about 2.12..2.22 times raw. At s320-i001-n006, output-major
copy paths also lose. Six S 100 shapes do not gain the modeled split fraction
from base realignment, and several copy comparisons lose/tie. Use the complete
per-case costs rather than dispatching solely because the pointer is offset.
Source: D/controlled_comparisons.csv and stride_alignment_model.csv.

Correctness, counters, variability and peaks

Fresh native regression:90544 numerical checks on 500 captures/324 synthetic
shapes passed, with worst absolute error1.9640717e-5 and normalized error0.125748
of tolerance. Optimized guards and separate Clang ASan/UBSan each passed 64116
calls/411 shapes. The zero-packing witness passed 17000 comparisons. New before/
after checks passed 19320 outputs, including the complete external copy paths.
The original 216 tile checks and 5000 locked-policy replay cases remain original
evidence, not new checks of a changed selection. Sources: A/stages.json,
validation.json, layout_proof.json, guard_pages.log, sanitizers.log and
repeat-*/output_checks.jsonl; B/results/raw/suite-target-20261029T024716Z.

All 69090 accepted samples have valid hardware user cycles, ratio 1. One accepted
sample has thread CPU/elapsed82.02% (s640-i001-n229/direct4x8, input 16, repeat 2,
batch 4); all others exceed99.25%. There are no major faults. That sample and the
39.725ms short/retried attempt are preserved. The flagged sample alone does not
establish the cause of a process-median range. Source: D/forensic_summary.json;
A/repeat-*/samples.jsonl.

305/3010 public cells (10.13%) exceed10% process range:166/1505 at input 0 and
139/1505 at input 16. Median public ranges are3.27%/3.31%; maxima 35.19%/56.81%.
The largest cells and all qualified samples remain in the analysis. Source:
D/variability_summary.csv and public_cells_over_10pct.csv. Different CPUs,
cohorts and process protocols prevent treating differences versus earlier
studies as a controlled numerical estimate of variance reduction.

Startup scan selected CPU18/SMT38 with at most1% busy across all ten windows.
The full parent gates passed 3/3; worker gates passed 105 times, with one extra
failed preceding window retained. During the run, sibling38 exceeded10% busy
in21/8270 one-second observer windows, maximum50.5%. Mean sibling activity was
low; these coarse records cannot attribute each batch or explain all residual
ranges. Unlike the earlier smoke, external buffer page offsets vary across
all three processes for every shape. Context allocation is unexposed. Treat
shared-resource and address-placement explanations as hypotheses rather than
silently removing slow processes. Source: results/quiet-core-scan-20261029T174515Z-1883027.json;
A/core_activity.jsonl and quiet_windows.jsonl; repeat-*/quiet_windows.jsonl;
D/process_diagnostics.csv and forensic_summary.json.

At input 0/input 16, maximum useful FLOP/user-core-cycle is23.37/23.39 for OpenCV,
24.56/18.78 for 5x16,22.81/18.24 for 6x16,25.49/21.21 for panel64, and 15.29/15.31
for packed12. The25.49 maximum is79.64% of the optimistic32 arithmetic ceiling;
these are complete public calls, not isolated reduction throughput. Elapsed
GFLOP/s and nominal2.4GHz reference remain separate from measured user cycles.
Sustained effective AVX frequency remains _____ <to do>. Source:
D/public_peak_comparison.csv; B/build/libp2.disassembly.txt.

Accepted timed batches total94.00 minutes. Launch-name timestamp to the last
observer record spans142.07 minutes (~2h22m), excluding final summarization/
archive transfer; this is an observed wall-time proxy, not an exact total.
Source: D/forensic_summary.json and A/core_activity.jsonl.

Supported conclusion and remaining work

The complete matrix and regression study are finished; no additional blanket
rerun is indicated by integrity/correctness checks. Alignment explains a major
shape-dependent performance effect, but residual variability remains. 6x16 is
often preferable to 5x16 under these placements, yet not a global optimum.
Packing, panels and copying must be judged at the complete public boundary.

No new policy was selected/replayed. The original locked 27-direct/8-packed
policy remains a reproducible correctness choice. A proposed new native copy/
dispatch implementation, all legal placements/internal context states, exact
hardware causality and a replay of any changed selection remain _____ <to do>.
The existing 5000-case replay must not be reassigned to a new policy. The report
uses these limits; original archives and historical counts remain intact.

Timing-quality clarification after raw-batch audit

Integrity/correctness completion is not a guarantee of stable performance. The
305 high-range cells include127 with <10% batch range inside every process but
>10% range across process medians. Examples and targeted-check implications are
in report/timing_data_quality_audit.txt and D/outlier-audit/summary.json. All33
separated5x16/6x16 decisions keep their direction in all three processes, but
the rule is descriptive and unstable-cell point timings are not precise kernel
constants. No official sample or comparison was changed or trimmed. Targeted
validation is justified before precise claims from unresolved cells.

<a id="timing-quality"></a>

## Timing repeatability audit

**Scope:** Audit following the full matrix. Its proposed diagnostic was subsequently executed and reviewed in the next section.

Timing data quality clarification - 29 October 2026

The numerical outputs and archived timing arithmetic have passed their checks.
That does not establish that every timing condition is reproducible enough for
precise performance ranking. The earlier unqualified "no rerun needed" was too
broad: no restart was needed after the disconnect, but timing stability remains
partially unresolved. A targeted follow-up is justified for conclusions that
depend on the unstable cells. Do not silently delete samples or repeat the
entire matrix without testing a specific remaining confound.

Evidence keys relative to the project root:
D = results/analysis/alignment-rerun-full-20261029T174515Z-1883027-offline
Q = D/outlier-audit
A = results/collected/alignment-rerun-full-20261029T174515Z-1883027/results/raw/alignment-rerun-full-20261029T174515Z-1883027
Archive SHA256:
8f14fcf8a4d9936512f6b2fb63baf72a485358184b25e99899571798e7d6650f

Three separate questions

1. Output correctness: all 90,544 numerical regression checks and 19,320 new
   before/after output checks passed; guards and separate sanitizers passed.
   These checks concern the convolution outputs and memory accesses, not stable
   performance. Source: D/review.json; A/validation.json, guard_pages.log,
   sanitizers.log and repeat-*/output_checks.jsonl.
2. Recorded-data/aggregation fidelity: the archive checksum, complete row grid,
   dimensions/FLOPs, elapsed/iterations arithmetic, identities, medians and
   published summaries agree with independent recomputation. No corruption,
   unit error or aggregation error has been found. Maximum raw-sample useful
   FLOP/user-cycle is 25.624, below the modeled 32 arithmetic ceiling; this is a
   sanity check, not proof of unbiased timing. Source: D/review.json;
   Q/summary.json; tools/analyze_alignment_rerun.py.
3. Repeatability:305/3010 public cells exceed 10% process range, with maxima
   35.19% at input 0 and 56.81% at input 16. Typical median process ranges are
   about 3.3%, but the affected cells cannot be treated as equally precise.
   Source: D/variability_summary.csv; Q/cell_repeatability.csv.

Concrete examples from the unchanged raw records

Case / kernel / input             Process 1      Process 2      Process 3
s640-i001-n229 /direct4x8 /+16          102.638us     146.757us      88.450us
s320-i001-n121 /direct3x8 /0              2.413ms       1.911ms       1.741ms
s640-i001-n096 /panel64 /0                1.343ms       1.362ms       1.790ms

The first example has a 56.81% range across process medians. Process 2 contains
both fast and slow batches, including the only >=2%-descheduling flag. Removing
only that flagged sample in a DIAGNOSTIC sensitivity calculation reduces the
range to30.63%, which remains large. This is not a new official estimate; no
row or published result was changed. The one interruption does not explain all
of the timing variation. Source: Q/summary.json and worst_cells_raw_batches.csv.

The second example has a 35.19% process range, but each process has a fairly
tight band of seven values (no descheduling flags). Its user-cycle medians
also change: about 7.49M,6.00M,5.53M cycles/call. The third example reverses the
direction: process 3 is slower. Thus there is no supported justification for
dropping a particular process globally or subtracting one global correction.
Source: Q/worst_cells_processes.csv and worst_cells_raw_batches.csv.

How much is isolated-spike behavior?

Across 63,210 public-operation samples,160 exceed their own condition/process
median by more than 20%;16 exceed it by more than 50%; none exceed twice that
median. These are exploratory descriptors, not exclusion rules. At least127
of the 305 high-range cells have all three within-process batch ranges below
10%, despite >10% between-process ranges. Whole-process/address/environment
shifts are therefore a material issue, not just a few individual bad points.
Source: Q/summary.json and cell_repeatability.csv.

Each fixed case/kernel/placement has only THREE independently launched
processes, with seven batches each. The 69,090 total samples do not represent
69,090 independent repeats for each comparison. The range-based tie rule is
descriptive and is not a confidence interval or significance test.

Which conclusions survive the direction check?

All 33 separated5x16/6x16 comparisons keep the same winner direction in all
three process medians. The 64 separated best-raw-direct/best-packed comparisons
do too. Among 140 separated raw/copy comparisons, two aligned-input raw wins
reverse in one process (s640-i001-n086,5x16 and 6x16); do not lean on those narrow
cases. Offset-input copy wins do not have this reversal. This consistency check
supports the broad descriptive pattern but does not certify exact speeds or
universal reproducibility. Source: Q/per_process_decision_consistency.csv.

Peaks across different shapes are a separate issue

The performance plot joins distinct C/S/O workloads, rather than repeated
measurements of one workload. A sharp change between shape indices need not
be a timing outlier. The copy-cost plot's O=1 peaks, for example, are complete
extra input-copy costs on top of a cheap 1x8 fallback. Their ratios are about
2.12..2.22 at offset 16 and up to2.81 at offset 0; those are not evidence of
corrupted arithmetic and must not be trimmed just because they are large.
Source: D/controlled_comparisons.csv, stride_alignment_model.csv;
report/full_alignment_findings.txt.

What is still unknown

Fixed64-byte base alignment did not fix page offsets or expose internal weight/
scratch placements across processes. Sibling/core/cache/memory competition and
address placement are plausible contributors; neither is isolated by these
records. Most high-range cells have no descheduling flag, and the first process
has no sibling38 observer window above 10% busy. It is unsupported to attribute
all outliers to preemption, SMT or frequency alone. There are no absolute batch
timestamps for joining each sample to the coarse activity log.
Source: Q/worst_cells_processes.csv; D/process_diagnostics.csv;
A/core_activity.jsonl and repeat-*/samples.jsonl.

Before making precise claims from the unstable cells, use a small predefined
set of affected cases plus stable controls, keeping the binary/baseline and
comparison boundary. Distinguish fixed-context repetitions from fresh-context/
process repetitions; record buffer/context placement, batch timestamps and
matching activity/counters. Report all attempts under an explicit follow-up
protocol. Exact root cause and precise rankings of unresolved cells remain
_____ <to do>. No new ECE execution was performed for this offline audit.

Visual: figures/full_outlier_raw_batches.png.

<a id="process-shift-diagnostic"></a>

## Returned three-case diagnostic

**Scope:** Three-case diagnostic review, 30 October 2026, preceding the whole-backing intervention below. Its recommended whole-backing experiment has subsequently been executed and reviewed; other limits retain their stated scope.

Three-case process-shift diagnostic review — 30 October 2026

Conclusion

The known input+16-byte placement penalty is reproduced. The tested aligned
4KiB page-offset changes and fresh contexts do not explain the remaining large
process-level shifts on C192/S1600/O64 and C512/S400/O256. Recorded off-CPU loss
and sibling activity also do not account for those persistent shifts. Broader
backing-allocation/address state and unobserved shared-resource interference
remain hypotheses; this diagnostic does not identify a unique residual cause.
The old C16/S33600/O1 instability did not recur, but its historical cause is
not established by that non-recurrence. No official estimate or decision changes.

Evidence and attempts

Returned run: process-shift-diag-20261030T165617Z-3338434-36c71178
Started 30 October 2026, 09:56 PDT, on CPU18/SMT38.
Archive SHA256:
2bb1b4912390ffe76e9c2a795f9ccea6df25e82336b5b4468d6cfb7f5ae858e5
Native library SHA256 (unchanged):
c580207a3ca581b5cf202fa23e94864662aeb9f28dece14fd04d008ee1b68662

Canonical paths, relative to project root:
D = archives/experiments/06_process_diagnostic/process-shift-diag-20261030T165617Z-3338434-36c71178
A = D/collected/results/raw/process-shift-diag-20261030T165617Z-3338434-36c71178
R = D/analysis/offline-review-20261030
S = R/synthesis

All returned incoming files and the existing diagnostic archive step were
inventoried without recursing through compatibility symlinks. One unique native
attempt, one matching launch log and its PID file were returned. It completed
all three worker processes. No failed/partial diagnostic archive was returned;
this does not assert that no other attempt exists on ECE. The canonical archive
copy is the same attempt, not an additional independent repetition. Original
incoming bytes and checksum sidecar remain untouched.

Checksum, safe archive member paths, original prepared driver manifest/config,
loaded native/baseline/source/helper identities, all twelve selected tensor
hashes, complete row order/grid, timing arithmetic and output checks passed.
All five independent recomputation files match their archived counterparts
BYTE FOR BYTE. The ECE before/after protected-file dictionaries are identical
for all ten recorded files. Local protected-file hashes are checked separately.
Sources: S/verification.json, R/recomputed/, A/protected_files_*.json and
official_results_check.json; the launch log is retained in D/bundles/.

Measured coverage

5,523 accepted batches:1,841 per process; no short/retried measured batches.
1,578 output checks passed. Minimum measured duration62.502ms; median82.152ms;
maximum105.796ms. Accepted timed work totaled7.552min. All hardware user-cycle
counter running ratios are1; no major faults and no >=2%-descheduling flags.
These are three independent processes, not5,523 independent process repeats.

Each case uses one retained context plus three newly constructed native
contexts/OpenCV networks, all coexisting and initialized before measurement.
Fixed/fresh comparisons share identical external buffers at page offset0/0.
The page phase uses one fixed context and backings, independently sweeping
input/output offsets0,64,2048,4032 while retaining64-byte alignment. Input16/
output0 is separate. OpenCV controls input placement only; its returned output
addresses are observed in reference checks, not controlled per timed call.
Input restoration and construction remain outside the unchanged public-call
timing boundary. This is not a free recurring-copy performance claim.

1. What placement does explain

Input16/output0 versus input0/output0, within the same context/backings:

Case                  Kernel                    Time increase, three processes
C192/S1600/O64         3x8                       49.6% ..78.0%
                      5x16                      44.3% ..50.5%
                      6x16                      40.0% ..44.2%
                      panel64                   43.6% ..49.3%
C512/S400/O256         5x16                      28.5% ..31.4%
                      6x16                      24.7% ..29.1%
                      panel64                   46.8% ..49.8%
C16/S33600/O1          three native labels       26.7% ..30.3%

User cycles corroborate every native input16 slowdown. OpenCV remains almost
unchanged in user cycles. This reproduces an input-placement effect; it does
not isolate split loads, cache/TLB events or a physical-page mechanism.
Source: S/placement_context_summary.csv, R/recomputed/within_process_contrasts.csv.

Aligned page offsets have much smaller effects: the largest max/min spread
among a native path's sixteen aligned conditions within one process is about
2.3% on C192,3.6% on C512 and5.0% on O1. Small O1 page effects repeat across
processes; for example, 5x16-label input64 versus input0 at fixed output64 is
3.6%-4.1% faster in all three process medians. Such small effects are reportable
placement sensitivity, but do not explain the old56.8% O1 process range or the
remaining C192/C512 shifts. Do not dismiss every placement effect as zero.

Across ninety native fresh/fixed comparisons (three epochs x three processes x
ten native case/path entries), time ratios span0.9770..1.0159. Fresh contexts
do not reproduce a large shift at fixed external addresses. Context handles
identify different live objects; they do not expose owned weight/bias addresses.
An internal allocation property shared by those contexts remains unobserved.

2. Process-level shifts that remain

These are seven-batch medians at fixed external page offsets0/0, except the O1
input16 reference. Range means(max-min)/median of the three process medians.

Case / path                    Process1     Process2     Process3     Range
C192 /3x8                      2.0677ms     1.6416ms     2.0255ms     21.04%
C192 /panel64                  0.7385ms     0.6583ms     0.7328ms     10.95%
C512 /panel64                  1.8560ms     1.7177ms     1.6766ms     10.44%
C16 /4x8 label,input16          86.114us     86.424us     86.488us      0.43%

C192/3x8 exceeds10% process range at ALL sixteen aligned placement conditions;
C192/panel64 does at14/16, and C512/panel64 at7/16. Fixed-placement ranges are
18.85%-21.04% for C192/3x8,9.74%-11.86% for C192/panel64, and8.61%-11.16% for
C512/panel64. The process bands persist across context slots/epochs and both
phase orders. Changing the tested within-page offsets is therefore insufficient.

The user-cycle medians move with the timings: C192/3x8 at0/0 is6.842M,5.512M,
6.818M cycles/call; C512/panel64 is6.186M,5.656M,5.623M. A clock-speed-only
account cannot explain shifts of that size in both work time and counted cycles.
The cycle/thread-time diagnostic is not an isolated steady-loop AVX frequency.

Controls: OpenCV's process range across the aligned conditions stays at or below
1.44% on every case. C512's output-major5x16/6x16 stay at or below1.90%; O1's
three native labels stay at or below2.34%. O1's4x8 label input16 reference has
only0.43% process range. The earlier extreme O1 process shift is not reproduced.
All three O1 native labels use the common1x8 fallback; their small differences
cannot rank the5x16 and6x16 bodies.

Sources: R/recomputed/across_process_conditions.csv, per_process_conditions.csv;
S/placement_context_summary.csv and matched_comparison_ratios.csv.

3. What interference evidence supports

Thread CPU/elapsed is at least0.99509 over all batches; no >=2%-loss flags.
Individual context switches still occurred. No major faults occurred.
The off-core observer recorded6,171 approximately100ms windows. Sibling38 was
above10% busy in just one window (18.18% busy), in process3. That window overlaps
C192/5x16, aligned input2048/output0, batch1. Its latency is13.7% above its own
seven-batch condition median and user cycles4.0% above. This is a co-occurring
transient disturbance, not an intervention establishing its cause; it remains
in all summaries. It is not the C192/3x8 shift or C512/panel64 process band.

Thus large off-CPU gaps or measured sustained SMT activity do not account for
the persistent shifts. One hundred millisecond tick-based windows can miss
bursts, and other-core cache/memory competition is unmeasured. Interference is
not proven absent, but these records do not justify blaming it for all shifts
or asserting that a cleaner window alone will fix the remaining cases.
Sources: S/process_diagnostics.csv, sibling_burst_overlap.json; A/core_activity.jsonl;
R/recomputed/batch_activity_join.csv. No sample was excluded.

External/source buffers are in heap mappings recorded entirely on NUMA node0
in all cases/processes. Their addresses above the4KiB offset differ. Physical
page identities and owned-context pointers are unobserved. This leaves broader
backing-allocation state plausible, but neither proves a cache-color mechanism
nor shows that the context handle's page offset is the weight-buffer placement.
Source: S/observed_buffer_mappings.csv; A/repeat-*/<case>-maps.txt.json.

4. Comparisons to rerun, and the boundary of that recommendation

Highest priority is C192/panel64 versus OpenCV at aligned input/output0. The
panel64/OpenCV time ratios by process are1.0947,0.9814,1.0957: even the observed
ordering changes. No assertion of a stable advantage should depend on this
case. Include6x16 as the native reference and3x8 as the sensitive diagnostic
path on C192. Its exact3x8 rate and speedup ratios still need validation.

On C512, target panel64 versus6x16 and OpenCV for precise latency/speedup claims.
Panel64's residual10%-11% spread survives this quiet run. The diagnostic still
finds panel64 faster than output-major6x16 and slower than OpenCV in every
process; those broad directions alone do not require another full matrix.

Do not simply repeat the same page sweep expecting an answer. The missing
allocation intervention is whole external backing buffers: retain the context
and page offsets, compare a prefaulted pool of different input and output
backings independently, counterbalance old/new backings, and repeat fresh
processes on the same CPU. Keep all backing/context identities and matched
activity/counters. This tests higher virtual/physical backing state that the
within-page sweep held fixed inside each process. Exact physical/internal
attribution remains a limit unless directly observed. A cleaner-window repeat
is useful if activity is implicated; the present residual shifts already occur
with very low measured sibling activity.

Keep the C192 aligned5x16/6x16 tie unless a precise winner is needed; the two
paths still vary about5%-8.5% across processes. C5125x16/6x16 and O1 fallback/
OpenCV comparisons do not need another repeat merely to remove historical
points. O1's old cause remains unknown despite its present stability.

If adopting a policy, extend ONLY the affected C192/C512 comparisons to the
actual contenders: panel64 versus panel256 and packed12 public calls where
those choices matter, and raw versus complete alignment-copy paths for any
proposed copy decision. The diagnostic did not time those missing paths, so
do not combine its new panel64 times with their old times. Measure recurring
copy and scratch costs on that exact implementation. Preserve the old ties
and policies until a separately identified change is justified. Lock/hash any
new dispatch/copy policy, validate it, then repeat the100-image layer replay.

Machine-readable scope and rationale: S/comparisons_to_rerun.csv.

Official data and current documents

The original binary, baseline, archives, processed tables, winner/tie counts,
selection policy, completion.json and measurement_status.json are unchanged.
No new ECE run, kernel change or policy replay was launched by this review.
Only a new preserved diagnostic collection, offline analysis, this findings
file and project/archive status documentation were written. The LaTeX report,
slides and resource exports are not refreshed by this evidence review; their
reconciliation remains a separate task tracked in status.md.


<a id="whole-backing-diagnostic"></a>

## Whole-backing diagnostic

**Scope:** Returned C192/C512 intervention, independently verified and analyzed on 30 October 2026 (America/Los_Angeles). This is new diagnostic evidence, kept separate from official estimates, original ties and the validated policy.

### Result and attempt coverage

Changing the whole external input backing produces a repeatable approximately 6–9% user-cycle effect for C512/S400/O256 panel64, with context and page offsets fixed. Output-backing effects are much smaller. C192's earlier large process shifts do not recur in this pool; their historical cause is not established. The exact cache/translation/physical-page mechanism remains unobserved.

One unique complete attempt was returned:
`whole-backing-diag-20261030T174744Z-3360071-6ca2ca7d`.
It started **30 October, 10:47 PDT**, on CPU18/SMT38. There are three fresh processes, **2,142 accepted batches, 792 passing output checks and no short retries**. The collection contains no additional failed/partial attempt or orphan launch. This describes every returned attempt, not every possible unreturned remote launch. Nested archive and raw copies represent the same attempt.

- Collection SHA256: `675d9e5c267d6cecf151feacc7cbe0cc475ae9e67e2585b32675a18d70c26958`.
- Attempt SHA256: `8ad9a0aed0f2bd8927faf8c3a5d41be7ce958b6bce22a9bdfc1d081628c8d660`.
- Verified all 78 collection members against its inventory, and all 72 attempt files against the nested archive. Archive paths are safe and files have no conflicting/duplicate entries.
- Returned diagnostic sources match all 14 exact prepared bundle files, including its manifest. Original input/source/helper hashes and preserved native binary/source-OpenCV DNN bytes match. Every worker reports the required loaded baseline identities.
- The offline analyzer verifies complete order/grid/retry identities, disjoint fixed-offset pools, fixed contexts, output checks, unchanged input payloads, durations, cycles and arithmetic. All **eight recomputed CSVs match byte for byte**. The summary differs only by setting its documented final-controller-check flag true during offline review.
- The launch log identifies this attempt, its matching archive digest, `DONE` and exit status0. All 11 recorded remote protected files are unchanged before/after, and the final binary/baseline identity check passed.

Evidence root, relative to the project:
`archives/experiments/07_whole_backing/whole-backing-collection-20261030T192035Z-cc750a0c/`.
Its `verification.json` and `collection_member_hashes.json` establish package/attempt integrity. The collection, sidecar and complete raw contents are preserved there; the user's incoming return remains untouched.

### What was controlled

Each case/process retains one native context and one OpenCV network, with four disjoint input mappings and four disjoint output mappings, all live and prefaulted. Native paths test the full4×4 pairing; OpenCV tests input only. All caller-controlled starting addresses are0 modulo4096 and0 modulo64. Values, shape, context and public timing boundary stay fixed while one buffer changes.

All eight buffers were allocated with separate anonymous private mmap calls. Linux coalesced their adjacent ranges into one virtual-memory region per case; distinct disjoint buffer ranges are still verified. The recorded regions are entirely on NUMA node0 and report4KiB kernel pages. These are mapping-level observations, not physical-frame identities or an isolated huge-page/cache/TLB experiment. The unchanged host THP setting was `[always] madvise never`.

The earlier diagnostic used NumPy backing storage and a different context/pool footprint. Cross-study absolute times are not a controlled heap-versus-mmap comparison. Pool indices are local to each process, not identities shared between processes.

### Allocation effects

The table uses `(maximum cell median − minimum cell median) / median cell median` within one process. Each native cell median is from seven batches; the16 cells vary all input/output pairings. These descriptive spreads are not confidence intervals or a new winner rule.

| Case/path | Elapsed spread, processes1 /2 /3 | User-cycle spread, processes1 /2 /3 |
|---|---|---|
| C192 direct3×8 | 1.04% /1.84% /2.24% | 0.084% /0.167% /0.117% |
| C192 direct6×16 | 1.57% /1.03% /1.47% | 0.66% /0.26% /0.24% |
| C192 panel64 | 1.31% /2.11% /1.58% | 1.16% /0.20% /0.24% |
| C512 direct6×16 | 2.53% /0.95% /1.21% | 0.63% /0.29% /0.40% |
| C512 panel64 | **6.51% /9.70% /9.91%** | **6.16% /8.92% /8.84%** |

For C512 panel64, median-over-output input comparisons show:

| Process | Fast input | Slow input | Slow/fast elapsed increase | Slow/fast user-cycle increase |
|---|---|---|---|---|
| 1 | 2 | 0 | 5.81% | 6.02% |
| 2 | 2 | 0 | 8.71% | 9.13% |
| 3 | 0 | 2 | 8.69% | 8.94% |

Fast/slow endpoints were selected descriptively from each process's observed marginal cycle medians. They are not a predeclared policy or statistical test. Nevertheless, all **28 matched output/round pairs per process** have the same elapsed AND user-cycle direction. Independent output changes at fixed input affect cycle medians by at most about **0.40%**. The input effect remains when holding each of the four outputs fixed.

Input2 changes from fast to slow across processes. Therefore “choose pool2” or a rule based only on64-byte/page alignment is unsupported. The controlled result identifies sensitivity to external input address/backing state, not a unique virtual-address, physical-page, cache-set or translation-cache cause.

Reference returns bracket every round. Their elapsed times are not perfectly steady: individual anchors and batches fluctuate. Supplemental per-round division by the bracketing reference median leaves C512 panel64 with **6.13% /9.09% /8.78%** cycle spreads. The effect is not removed by this coarse drift adjustment; this normalization assumes no abrupt unobserved changes and does not replace raw estimates.

Source tables: `analysis/<attempt>/recomputed/` contains the matching original calculations. `analysis/<attempt>/synthesis/` independently recomputes cell medians and adds `case_summary.csv`, `conditional_spreads.csv`, `fast_slow_input_pairs.csv`, `round_normalized_cells.csv`, `reference_drift_summary.csv` and `backing_maps.csv`.

### Process shifts and baseline comparisons

At the reference pair0/0, C192 direct3×8 process range is **0.65%**, and C192 panel64 **1.16%**. Their earlier21.04%/10.95% bands do not recur. This is not proof that changing allocator type cured or explained those earlier observations.

C512 panel64 reference medians remain **1.7862 /1.7968 /1.6227 ms**, a **9.75%** process range; corresponding user cycles are **6.0173 /6.0249 /5.4505 million**, a **9.55%** range. Whole input backings can produce effects of similar scale inside one process, but the diagnostic does not prove that every historical shift had this sole cause.

For every tested process and input/output pairing, the observed panel64 median is slower than OpenCV and faster than direct6×16. Panel64/OpenCV ratios span **1.121–1.153 on C192** and **1.227–1.375 on C512**. OpenCV's internal output is uncontrolled, and the comparison retains the declared setInput+forward boundary. These are observed diagnostic medians, not a revision of original-study winner counts or a full35-shape policy result.

### Timing and correctness limits

The792 output checks all pass; maximum absolute error is1.38283e−5 and maximum normalized error is0.08131 of the allowed tolerance. All24 input-integrity records pass. Accepted batch durations are62.65–104.60ms (median81.15ms), totaling171.87 seconds of timed work. All user-cycle running ratios are1.

Thread CPU/elapsed is at least0.99568; no ≥2%-loss flag or major fault occurs. There are24 minor faults and234 context switches in the helper envelopes. All nine quiet gates pass. None of2,459 observer windows has sibling activity above10%. These records do not support large off-CPU gaps or recorded sustained sibling activity as the explanation, but do not rule out short bursts or unobserved shared-resource competition.

Individual batch elapsed ranges reach29.36% in a C192 direct3×8 cell, even though that cell's cycle behavior is much tighter. Complete records and stable medians do not make every single timing precise, and elapsed-only changes should not automatically be attributed to backing. No sample was removed. Actual timing-matched sustained AVX frequency remains unmeasured.

### Next steps and official-state boundary

1. Incorporate this controlled C512 result, the non-recurrence/limits on C192, the full matrix and timing audit into the primary report, calculation supplement and slides. Keep unresolved mechanisms explicit; a complete explanation of every historical band is not required to report the measured work honestly.
2. If precise C512 policy/latency claims are needed, extend only the affected matched comparisons across additional independent backing pools/processes. Include panel256/packed12 public calls or complete copy paths only when considering those policies. Their old times cannot be combined with this diagnostic's new panel64 times.
3. If the hardware cause is required, perform an explicit allocation/mapping or cache/translation-counter intervention. A matched heap/mmap comparison would require the same contexts, values, live-pool footprint and timing controls. Current NUMA/page-offset observations alone cannot identify the mechanism or explain the old C192 band.
4. Preserve the original policy and replay. Any changed policy requires its own lock/identity, numerical validation, full recurring-cost measurement and a new100-image isolated-layer replay. No automatic full-matrix rerun is justified by this return.

Official processed tables, winner/tie counts, selection, completion.json, measurement_status.json, native/baseline binaries, prior archives and returned original files are unchanged. This review adds preserved collection copies, offline analysis and documentation only. No target kernel or new ECE experiment was executed locally or remotely by the review. Primary LaTeX/slides/resources exports have not been revised; R1–R4 remain pending.

<a id="panel5-course-v2"></a>

## Panel5 course v2 optimization study

Reviewed 30 October 2026, America/Los_Angeles. Native attempt `panel5-course-v2-run-20261030T210705Z-3465710-4a4ad7c0` started at14:07:05 PDT. The experiment and returned-data verification are complete. **The80-90% optimization goal is not achieved.** No new production policy is selected or replayed, and no whole-detector gain follows.

### Versions and evidence

V1 was the first preparation package: six variants comprising a control, inlining, grouped/vector cleanup, KC64, KC128 and masked cleanup. V2 is the expanded study: those six experiments plus pointerU1/U2/U4 and packed5U1/U2, eleven variants total. It is self-contained and is the current study package. A separate v1 run is not needed to obtain those comparisons. V1 remains frozen as preparation provenance; no v1 native attempt is evidenced by this collection. These are versions of the experimental package, not replacements of the official library.

The return contains one unique completed attempt and its matching nested/raw copies, three distinct timing processes, one launch log with exit0, and no returned failed/partial attempt or orphan launch. This describes returned evidence, not unknown remote work. Verified collection SHA256 `b354b71ae75599ea927c349111e3b0049219f63b087209e1802832ca58a04108`, all111 inventory files, nested attempt SHA256 `eb8cde56781ad4294ecaacc400d2e59bcc53307d5d400060dfd0eb8e6ee90386`, all106 nested/raw file pairs, and exact26-file prepared source package. Candidate binary SHA256 is `cd43f4bad1717088210ff29294b8217d3922ceba89ee5b918a9ff09a21e0a728`.

GCC8.5 optimized and Clang20.1.8 ASan/UBSan builds each pass **66,176 calls across1,504 shapes**. All **1,540 numerical checks across35 captured shapes** pass, including bitwise agreement with the frozen ordered-FMA original, bias/no-bias and changed inputs. All **4,725 duration-qualified timing batches and1,755 timed-condition output checks** are complete, with no short retry. The candidate was not executed on the Mac.

Independent recomputation reproduces all five CSV files byte for byte. The recomputed summary changes only `final_controller_checks_verified` from false to true after checking controller completion, final identities and11 unchanged protected remote records. The archived false flag records analysis before controller finalization; it is not a failed experiment.

### Per-shape outcomes

The range below contains all six medians from three independent processes and two aligned input backings. Best means the candidate with the highest minimum of those six fractions, chosen descriptively after the run. These choices are not an adopted dispatch policy. Cycle reductions compare each selected candidate with the frozen original at the same shape/process/backing; input+16 remains separate.

| C / S / O | Descriptive best candidate | Fraction of32-FLOP/core-cycle peak | Fewer cycles than matched frozen original | Replicated80% /90% |
|---|---|---|---|---|
| 256 / 400 / 256 | kc128_panel64 | 73.68-75.40% | 8.11-10.88% | No / No |
| 192 / 1600 / 64 | kc64_panel64 | 67.41-67.58% | 28.70-29.51% | No / No |
| 512 / 400 / 256 | kc128_panel64 | 74.01-75.27% | 19.32-28.84% | No / No |
| 80 / 400 / 80 | packed5_u1_panel64 | 78.21-78.76% | 2.86-3.42% | No / No |
| 384 / 100 / 256 | masked_tails_panel64 | 50.75-55.15% | 58.78-61.12% | No / No |

No candidate in any of the five tested shapes reaches25.6 FLOP/core-cycle in all six medians; none reaches28.8. The closest is packed5U1 at C80/S400/O80,78.21-78.76%. On the primary C256/S400/O256 case, KC128 reaches73.68-75.40%, versus67.04-68.09% for the matched frozen original. The older79.64% aggregate and its0.45% cycle-gap calculation belong to a different historical run/placement setup; an improvement over this run's original must not be added to that older percentage.

The incremental comparisons identify large useful effects: grouped/vector cleanup reduces C192 cycles22.30-23.36% versus inline-only; masked cleanup reduces C384/S100 cycles59.07-61.44% versus grouped/vector cleanup. KC128 reduces C256 cycles8.39-10.29% and C512 cycles16.98-27.06% versus grouped/vector cleanup. Packed5U1 improves C80 cycles3.03-4.17% versus pointerU1. Changes are workload dependent: KC64 regresses C80 cycles8.16-8.85%; pointerU2 regresses that shape4.38-7.87% versus pointerU1; packed5U2 regresses C5120.94-3.12% versus pointerU2. No universal best combination is established.

### Timing and interpretation limits

Accepted batches account for387.67 seconds. All cycle running ratios are1, no major fault is recorded, and no batch has the declared2% thread-CPU-loss flag; minimum thread-CPU/elapsed is0.994607. All18 quiet gates pass. Four of5,379 sibling-observer windows exceed10% busy, with maximum54.55%; passing quiet gates does not establish uninterrupted absence of interference. All samples remain included.

C512's aligned frozen-original peak fractions range53.57-59.83%, while KC128 ranges74.01-75.27%; the intervention is promising within these observed controls, but it does not isolate a physical cache/TLB cause or establish universal repeatability. Elapsed and cycle comparisons remain distinct. The setup-cost table records whole-constructor times28.491-242.752 microseconds across shapes/processes, including both owned weight layouts, not an isolated packing timer. Extra packed storage remains charged separately; repeated-call results require fixed-weight amortization.

ECE produced an automated assembly inventory, whose manual-review-required flag remains true. No downloaded assembly is inspected on the Mac. Human review of actual native hot loops on ECE is still pending; do not claim confirmed candidate register/spill/issue behavior from source or aggregate counts.

### Preservation and next action

The original binary/baseline, frozen inputs, official timing estimates and validated selection remain unchanged. Machine-readable completion/measurement records receive an additive v2 entry, preserving all earlier fields and exact previous copies. The design inventory now marks candidate techniques as native tested/measured within this coverage. Primary LaTeX/slides reconciliation, rehearsal and submission remain pending.

No separate v1 experiment is needed. Before preparing another candidate, review native loops on ECE and use the measured workload-specific gains/regressions to choose the next focused change. Any adopted policy still requires its own identity, complete recurring-cost evidence, numerical validation and100-image isolated-layer replay.

Evidence: [collection verification](../archives/experiments/08_panel5_optimization/panel5-course-v2-collection-20261030T211731Z-8c54f9bd/collection_verification.json), [independently recomputed summary](../archives/experiments/08_panel5_optimization/panel5-course-v2-collection-20261030T211731Z-8c54f9bd/analysis/offline-review/summary.json), [case synthesis](../archives/experiments/08_panel5_optimization/panel5-course-v2-collection-20261030T211731Z-8c54f9bd/analysis/synthesis.json), [incremental comparisons](../archives/experiments/08_panel5_optimization/panel5-course-v2-collection-20261030T211731Z-8c54f9bd/analysis/offline-review/ablations.csv), [peak goals](../archives/experiments/08_panel5_optimization/panel5-course-v2-collection-20261030T211731Z-8c54f9bd/analysis/offline-review/peak_goals.csv), [setup costs](../archives/experiments/08_panel5_optimization/panel5-course-v2-collection-20261030T211731Z-8c54f9bd/analysis/offline-review/setup_costs.csv), [final preservation review](../archives/experiments/08_panel5_optimization/panel5-course-v2-collection-20261030T211731Z-8c54f9bd/verification.json).


<a id="panel5-ece-tuning"></a>

## ECE tuning follow-up: observed80% on two shapes

Analyzed and written30 October2026, America/Los_Angeles. This follow-up used the user-authenticated ECE006 connection. **Implemented, native tested, measured and independently verified**; no new production policy adopted or replayed. The frozen original, v1/v2 packages and earlier results remain intact. The successful code is [the focused candidate](../archives/project_support/diagnostics/panel5_order_v1/candidate.cpp), public variant10 `s_outer_pack80_kc256`. `panel5_order_v1` names the first focused order experiment after v3; it is separate from the earlier `panel5_opt_v1` preparation.

### Why the v2 changes were insufficient

ECE-side inspection of the actual GCC8.5 v2 binary found that its full5×16 loop already has ten independent vector-FMA chains,13YMM registers and no vector-stack references or calls inside the reduction. The main loop has21 instructions, including10FMAs, two vector input loads and five weight broadcasts. The U2/U4 loops contain20/40FMAs but retain ten chains; more unrolling did not reliably improve public-call timing. This evidence does not support a general vector-spill explanation.

The separate frozen-v2 counter diagnostic contains240 output-checked batches: one process, two aligned backings, three rounds. Large shapes incur many L1D read misses, while warmed last-level read misses are near zero. On C256, KC64 records about108,734 L1D read misses/call versus283,169 with KC128, yet reaches only22.306 versus23.445 useful FLOP/cycle. Fewer L1 misses alone are insufficient: smaller blocks add loop/setup work and partial-output reads/writes. The generic events do not establish a unique cache/TLB conflict, exact stall fraction or DRAM-bandwidth limit.

A C256×64 FP32 input panel occupies64KiB; the CPU has32KiB L1D and256KiB L2. Packed5's C256/O256 weights occupy261,120B, nearly the full L2 capacity before input/output data. These are footprint calculations, not residency guarantees. Changing layout, the unit of spatial reuse, and reduction bounds was therefore a targeted hypothesis.

### Implemented stages and native gates

The first tuned stage, `panel5-tuned-v3-run-20261030T213544Z-3489462-9e347df8`, compared29 variants: eleven source-equivalent v2 controls and eighteen new combinations. Changes include per-call compact/padded input panels, separate input/output strides, no-alias annotations for valid nonoverlapping inputs/outputs, compile-time first/bias versus partial accumulation, ten-channel masked cleanup, KC96 and further5×16/6×16 comparisons. Both optimized and ASan/UBSan builds pass354,032 calls across3,052 shapes each;4,060 numerical checks across35 captured shapes agree bitwise with the ordered-FMA original. All10,710 timing batches and4,320 output checks pass. Candidate SHA256 `d2822a063aab23ce1794202a1731d83e80a80f74cabcc3da6a934d0663f540bb`.

V3's descriptive best all-six ranges are C25678.18–79.04%, C19275.39–75.78%, C51278.12–79.08%, C8078.38–78.67% and C38469.47–70.83%. **V3 alone still misses80%.** Its optimized full5×16 loops use13YMM;6×16 uses15YMM; derived loop inventories find no vector-stack references in those loops. Merely expanding the candidate grid was insufficient.

The focused follow-up, `panel5-order-v1-run-20261030T220015Z-3506437-34c41e89`, compared12 variants after v3 fully stopped. It moves the16-position spatial tile outside the output-group loop and tests compact versus padded input strides and bounded reductions. The successful variant uses64-position panels copied into80-float channel strides, packed5 weights and KC256. Every panel copy and partial-output operation is inside the public call. Scratch is retained per context, with no per-call allocation. Each output still follows its ascending FP32-FMA chain. At C256, KC256 is one reduction block; C512 uses two.

Both GCC optimized and Clang ASan/UBSan builds pass **146,496 calls across3,052 shapes each**. All **1,680 numerical checks across35 captured shapes** pass, including bitwise-original agreement, bias/no-bias and changed input. **5,670 timing batches /2,160 timed-condition output checks** complete across three distinct processes. Candidate SHA256 `ad4e78157b05e8725f18cf7546e0296a531e10a36b8a3d9b5e42435c503ae8cd`. The study retains separately allocated frozen original, exact v2 best per shape, a predeclared fixed v3 variant20 and OpenCV controls. All candidate variants share one context; cross-library context/backing equivalence is not claimed.

### Observed performance and limits

The following ranges contain all six aligned medians (three processes × two input backings). Best is selected descriptively by the largest minimum of those six fractions; it is not an adopted dispatch policy. Cycle reductions use the **exact frozen v2 best remeasured in this follow-up**, at the same shape/process/input state, not a comparison of percentages from different studies.

| C / S / O | Focused candidate | Fraction of32-FLOP/core-cycle peak | Fewer cycles than matched frozen v2 best | All six80% /90% |
|---|---|---|---|---|
| 256 /400 /256 | packed80, spatial outer, KC256 | **85.46–85.84%** | **11.93–13.80%** | **Yes** / No |
| 192 /1600 /64 | packed80, spatial outer, KC256 | 78.68–79.36% | 13.95–14.76% | No / No |
| 512 /400 /256 | packed80, spatial outer, KC256 | **80.76–80.98%** | **7.47–8.70%** | **Yes** / No |
| 80 /400 /80 | direct input, packed5, spatial outer, KC128 | 79.71–79.87% | 0.54–1.85% | No / No |
| 384 /100 /256 | packed80, spatial outer, fullC | 71.07–71.92% | 22.90–30.92% | No / No |

The predeclared primary C256 case reaches27.347–27.470 useful FLOP/core-cycle. Relative to the matched frozen original it uses21.20–25.15% fewer cycles. To lift its lowest observed median from85.458% to90% requires **another5.05% cycle reduction**, calculated at fixed useful work; this is not an achieved or predicted gain. Input+16 samples are retained and analyzed separately from the aligned criterion. None of these five-shape comparisons replaces the35-shape official estimates, a100-image policy replay, or a complete detector integration.

The primary-shape ablations prevent overattribution. Pure spatial-order interchange (variant11 versus0) **increases cycles3.00–3.77%**. Padding64→80 (variant1 versus11) reduces cycles2.72–3.80%. Bounded KC256 versus fullC with the same padded spatial order (variant10 versus1) reduces cycles7.39–7.71%, despite both doing one block at C256. The ECE loop summaries show22 instructions in the unbounded fullC main loop versus21 in the bounded form, with tenFMAs and13YMM in both. Code generation and layout interact; this is not a simple claim that loop interchange alone fixed cache reuse.

A separate post-study counter diagnostic, `panel5-order-profile-20261030T221630Z-3517310`, measured150 output-checked batches (one process, three rotating rounds, two aligned backings) on the exact validated candidate. On C256, spatial-outer stride64→80 lowers median L1D read misses from482,752 to133,397/call. FullC→KC256 at stride80 leaves L1D misses similar (133,397→132,999), while instructions fall7.396M→7.069M, IPC rises3.574→3.701 and cycles fall2.070M→1.910M. Last-level read misses remain near zero. KC128 has about17,549 last-level read accesses/call versus8,353 for KC256 and runs slower. These counters support layout plus code/partial-output overhead as relevant costs; they do not isolate exact cache-set placement or causal stall fractions. This diagnostic is not pooled with the replicated timing study.

Accepted batches total466.81 seconds (69.66–108.37ms each), all timing-cycle running ratios are1, and no major fault occurs. No short retry or declared2%-CPU-loss flag is recorded; minimum thread-CPU/elapsed is0.995323. All18 quiet gates pass;13 of6,375 sibling-observer windows exceed10% busy (maximum30%). All samples remain included; pinning is not core reservation or proof of uninterrupted absence of interference. Constructor times28.481–260.496 microseconds are whole-context setup, excluded from repeated calls and not isolated pack timing. C256 owns261,120B extra packed weights and81,984B scratch; C512 owns522,240B and163,904B. Every variant retains both layouts and the same maximum scratch allocation. No one-shot or zero-storage-overhead benefit is implied.

### Verification, assembly boundary and next work

Independent offline recomputation reproduces all five CSVs byte for byte for **both** v3 and the focused study. Only the final-controller-check flag changes false→true after verifying completion, final binary identities and unchanged protected records. All31/29 prepared files match the respective native source snapshots. Full native attempt/raw equality was checked **on ECE**,113/111 file pairs respectively. Full collection and assembly bytes remain there. Returned filtered exports include all timing, validation, source, binary and derived-inspection records; their manifests hash and account for the four omitted raw-assembly/native-archive members per study. No target library was loaded on the Mac.

The frozen analyzers retain `assembly_manual_review_required=true`; that original reminder is not rewritten. The new ECE-side loop inspection supplies the derived instruction/register/stack observations above. No separate human interactive raw-assembly review or exact issue-port/stall attribution is claimed. No raw assembly was returned or inspected locally during this follow-up.

The original source/library, frozen inputs, baseline, prior archive/package bytes, official estimates and selected policy are preserved. Scoped completion/measurement records are additive; earlier fields remain as historical records. Sources/protocols remain frozen in their working experiment folders. The complete optimization inventory and status timeline are updated. Primary report.tex, calculations.tex, slides and notes still need scientific reconciliation; refreshing source packages is not submission readiness.

Further optimization should target the remaining copy/setup/tail/reduction traffic with matched ablations, especially the small S=100 case. Claiming a new production policy requires locked selection, full recurring-cost validation and a new100-image replay. No automatic repeat of v1, v2 or these completed studies is needed.

Evidence: [v3 verification](../archives/experiments/09_panel5_tuning/panel5-tuned-v3-summary-export-20261030T220212Z/verification.json), [focused-study verification](../archives/experiments/09_panel5_tuning/panel5-order-v1-summary-export-20261030T221728Z/verification.json), [independent focused results](../archives/experiments/09_panel5_tuning/panel5-order-v1-summary-export-20261030T221728Z/analysis/offline-review/summary.json), [per-shape synthesis](../archives/experiments/09_panel5_tuning/panel5-order-v1-summary-export-20261030T221728Z/analysis/best_cases.json), [post-study counters](../archives/experiments/09_panel5_tuning/panel5-order-profile-20261030T221630Z-3517310/counter_summary.json), [archive/provenance map](../archives/experiments/09_panel5_tuning/README.md).

<a id="panel5-shape-specialization"></a>

## Fixed-shape follow-up: four shapes above80%, primary88.10–88.52%

30 October2026, America/Los_Angeles. The [separate eight-variant source/protocol](../archives/project_support/diagnostics/panel5_specialize_v1/README.txt) is **implemented, native validated, measured and independently verified**. Run `panel5-specialize-v1-run-20261030T223941Z-3534495-aab5c176` started15:39:41 PDT and exits0, candidate SHA256 `5a5d3851fe99d477cd4c9f7f5105365e8d9d2a9c03a104bac095dd380dc70724`. The initial SSH authentication failure and checksum-working-directory correction are retained as preparation/operational history; neither is a failed native timing attempt. No policy is adopted.

### Per-shape results and exact controls

Ranges include ALL six aligned process/backing medians. Best means the highest minimum chosen descriptively after the study, not a production dispatch selection. Complete public-call costs include recurring packing, zero fill, partial output and any output conversion.

| C / S / O | Best new variant | Fraction of32-FLOP/core-cycle peak | Fewer cycles than exact matched frozen order best | All-six>80% / >=90% / >=95% |
|---|---|---|---|---|
| 256 /400 /256 | fixed_tail6 | 88.10–88.52% | 2.68–3.42% | Yes / No / No |
| 192 /1600 /64 | fixed_panel16 | 81.75–82.23% | 3.16–3.89% | Yes / No / No |
| 512 /400 /256 | fixed_tail6 | 82.35–82.84% | 2.19–2.67% | Yes / No / No |
| 80 /400 /80 | fixed_shape_u2 | 82.03–83.23% | 2.99–3.95% | Yes / No / No |
| 384 /100 /256 | fixed_tail6 | 76.01–76.92% | 5.53–6.82% | No / No / No |

Primary90/95% and all-five80% remain unmet. These comparisons remeasure exact frozen order-v1 ids10/10/10/7/1 in the same study; original, frozen v2 best and source OpenCV are also matched controls. Source-equivalent current control is a separate new build/context and is not asserted binary/performance-identical. Do not add gains to percentages from a different historical run. Context addresses differ across libraries, while all new variants share their owned weights/scratch and the same external buffers within each process.

### What changed and what the experiments establish

Only five exact C/S/O geometries specialize constants and strides; every other public shape retains the general ordered-FMA fallback. Variants isolate fixed constants, orderedU2/U4 in the newer layout, panel16/stride32, direct input, S100 padded output and a final6×16 group instead of5+1 channels. All valid outputs retain ascending FP32-FMA order. No reassociation, fast-math, lower precision or cached input/output is used.

The main loops remain register-resident in ECE-generated summaries: U1 classes have10FMAs/21 instructions/13YMM, U2 bulk20FMAs/38 instructions/13YMM, U4 bulk40FMAs/72 instructions/13YMM; final6×16 has12FMAs/24 instructions/15YMM. Those inspected classes show no vector-stack references/calls. The summaries also cover other cleanup/non-hot loops, and no unique stall attribution or separate human interactive assembly review is claimed. Frozen analyzers keep their manual-review-required reminders.

S100 padding computes112 positions, zeros invalid input lanes and copies100 valid output values/channel to NCHW every call. Extra lanes add no useful FLOPs. It does not win. Its conditional useful-FMA ceiling100/112=89.286% precedes all copy/setup/memory costs and bounds this algorithm only. Variant5 is source-equivalent to fixedU1 on other geometries, but their generated whole-function context differs; any difference there is not a padding benefit. The panel16/stride32 variant helps C192 but regresses primary and S100, showing that a smaller panel is not a universal improvement. Extra retained packed5 weights are `4*5*floor(O/5)*C` bytes; scratch is `4*(80*C+16+(S==100?112*O+16:0))`. All variants retain these allocations; whole constructor time is recorded separately and excluded from repeated calls.

### Correctness, timing and independent verification

Optimized GCC8.5 and separate Clang20 ASan/UBSan builds each pass**97,696 calls across3,053 shapes**. All**1,120 numerical checks across35 captured shapes** pass FP64/tolerance, bias/no-bias, changed input and bitwise-original comparisons. All**4,410 duration-qualified timing batches and1,620 timed-condition output checks** pass across three processes, two distinct aligned input backings and a separate+16 reference, seven rotated/reversed rounds and bracketing original anchors. No short retries or declared descheduling flags occur; minimum thread-CPU/elapsed0.994456. All records remain; quiet gates and pinning do not establish physical-core reservation or absence of all interference.

The ECE collector preserves the full native collection SHA256 `41b0e29fc27342a3aaf3b4a1afc216379e59489457b0af9b81933bc7b3780db1`, verifies114 native/raw pairs and retains assembly/full native archives there. Filtered return SHA256 `77f64b81c2ddb3d15d60620f0eb2ce7dfeb1ea0e05ab39cc29f0d609c9ad1f00` verifies115 returned hashes and accounts for four withheld members. All32 prepared source/manifest files match. Independent offline analysis reproduces all five CSV files byte for byte, with only the final-controller flag set true after final checks. No native library is loaded or assembly generated/inspected on Mac. The initial failed local preparation test log is retained; final22 local preparation checks and syntax-only C++ checks preceded all native work.

### Separate counters and remaining costs

The post-study diagnostic `panel5-specialize-profile-20261030T230002Z-3550770` preserves240 passing output-checked counter batches: one process, three rounds, two aligned backings, all eight variants/five cases. It is separate from replicated timing. On primary, fixedU1 versusU4 retires7.010M→6.031M instructions but cycles rise1.882M→1.892M, so fewer retired instructions alone do not deliver the target. Panel16/stride32 raises L1D read misses132,089→457,821/call versus fixedU1. Final6 records about1.861M cycles/6.984M instructions with similar132,161 L1D misses. Warmed last-level read misses remain near zero. These measurements support remaining layout/scheduling/traffic costs without exact cache-set, TLB or stall-fraction attribution.

From the new worst primary median88.104%,90% requires another calculated2.107% cycle reduction;95% requires7.259%. At95%,52,428,800 useful FLOPs allow1,724,632 public-call cycles, only86,232 above the perfect1,638,400-cycle FMA floor. The earlier25,600-cycle final6 model was conditional, not an observed runtime fraction or additive speedup. Copying409,600 input bytes and writing409,600 valid output bytes per primary call remain inside the boundary, along with setup, tails and all memory stalls. Their individual runtime fractions have not been isolated.95% feasibility remains unproven; unsuccessful trials do not establish impossibility.

The next separate seven-variant [interleaved6-channel/order/KC study](../archives/project_support/diagnostics/panel6_layout_v1/README.txt) fixes exact Step32 controls before launch (ids7/4/7/2/7) and retains exact older order/original/OpenCV comparisons. C384's modeled24KiB active input plus9KiB packed6 group exceeds32KiB L1 capacity; KC256 lowers that calculation to22KiB but adds partial-output traffic. This is a hypothesis requiring native measurement. Both previous controllers stopped before the next launch. Original source/library, frozen packages/inputs/archives, official estimates and production policy remain preserved. Scoped scientific metadata is additive; report/slides reconciliation and100-image policy replay remain separate.

Evidence: [study verification](../archives/experiments/10_shape_specialization/panel5-specialize-v1-summary-export-20261030T225803Z/verification.json), [independent best cases](../archives/experiments/10_shape_specialization/panel5-specialize-v1-summary-export-20261030T225803Z/analysis/panel5-specialize-v1-run-20261030T223941Z-3534495-aab5c176/best_cases.json), [counter verification](../archives/experiments/10_shape_specialization/panel5-specialize-profile-summary-export-20261030T230444Z/verification.json), [counter summary](../archives/experiments/10_shape_specialization/panel5-specialize-profile-summary-export-20261030T230444Z/counter_summary.json), [preserved access history](../archives/experiments/10_shape_specialization/access_resolved.json).

<a id="panel6-layout-followup"></a>

## Interleaved six-channel follow-up: primary88.84–88.95%, C51284.83–84.97%

30 October2026, America/Los_Angeles. **Implemented, native validated, measured and independently verified.** Run `panel6-layout-v1-run-20261030T230633Z-3555306-79d80aac`, binary SHA256 `ed46d3e686201c4441b9a2f21467b510f71fbf5d30e065cae3cec68407521ec6`, completes with controller exit0. The seven variants use interleaved6-channel weights, orderedU1/U2, paired output/spatial order and C384 full384 versus256+128 reduction blocks. Exact first-study per-shape best controls were fixed before this package; exact older order, original and OpenCV remain matched controls. No production policy is adopted.

| C / S / O | Best new-family variant | All-six aligned peak range | Cycle reduction versus exact matched first-study winner |
|---|---|---|---|
| 256 /400 /256 | m6_wp6_u2_souter | 88.84–88.95% | 0.99–1.31% |
| 192 /1600 /64 | m6_wp6_u2_kc256 | 81.24–81.42% | **Regression**0.82–1.10% |
| 512 /400 /256 | m6_wp6_u2_souter | 84.83–84.97% | 2.84–3.22% |
| 80 /400 /80 | m5_u1_oouter | 82.56–83.06% | 0.33–1.17% |
| 384 /100 /256 | m5_u1_souter_control | 74.53–75.70% | 0.32–1.53% |

Ranges contain all six medians, not fastest samples. The exact first-study S100 control remeasures lower than its historical76.01–76.92% range; the small within-study improvement above must not be added to that historical percentage. Preserve the first-study library wherever it wins. Primary90/95% and universal80% remain unmet; the primary worst median needs another calculated1.291% cycle reduction for90%,6.486% for95%. These are arithmetic gaps, not attainability predictions.

Both optimized GCC8.5 and separate Clang20 ASan/UBSan builds pass**85,484 calls/3,053 shapes** each. All**980 captured numerical checks/35 shapes** pass bitwise original, FP64, changed-input and bias/no-bias checks. All**4,095 accepted timing batches and1,485 output checks** pass under the same three-process/two-aligned-backing/+16/seven-round/anchor/duration protocol. No short retry or descheduling flag; minimum thread-CPU/elapsed0.994616. All records remain. Independent recomputation matches all five CSVs byte for byte and verifies the final controller/identity/preservation checks.

ECE-produced inspection summaries record M6U1 main classes12FMAs/24 instructions/15YMM and U2 classes24FMAs/44 instructions/15YMM, with no vector-stack references or calls in those classes. No separate human interactive assembly review or exact causal stall claim is made; analyzer manual-review reminders remain true. Smaller reduction blocks and output-outer traversal do not universally improve the call. The new context retains original/packed5/packed6 weights and common workspace; every input copy and partial output remains charged. Constructor/storage accounting is separate.

Full native collection SHA256 `32273717b2a52d67441e087deb54d00b932ab7227004a18f16caa573fb94cb37` and all raw assembly remain on ECE. The native/raw pair check verifies114 files; the filtered return SHA256 `0f88f6516ffb29fb997a85c55189f0f25f653735e0cc1044f09a4879e2c0a619` verifies115 returned hashes plus four retained members. All32 source/manifest files match. Scientific completion/measurement records are additive; original binaries, inputs, packages, archives, official estimates and selected policy remain unchanged. No target library or raw assembly is opened on Mac.

A new separate [stride and alternative-tile experiment](../archives/project_support/diagnostics/tile_followup_v1/README.txt) tests the measured stride sensitivity and4×24/10×8 resource schedules, retaining exact current libraries and all recurring work. It requires its own complete gates and replicated measurements. Failed trials do not establish95% impossibility; wider tiles, different input/cache-line coverage and compiler scheduling remain possibilities until tested.

Evidence: [verification](../archives/experiments/11_six_channel_layout/panel6-layout-v1-summary-export-20261030T231652Z/verification.json), [independent best cases](../archives/experiments/11_six_channel_layout/panel6-layout-v1-summary-export-20261030T231652Z/analysis/panel6-layout-v1-run-20261030T230633Z-3555306-79d80aac/best_cases.json), [derived ECE loop classes](../archives/experiments/11_six_channel_layout/derived_loop_classes.json), [frozen source/protocol](../archives/project_support/diagnostics/panel6_layout_v1/README.txt).

<a id="tile-followup"></a>

## Stride and alternative tiles: C19283.66–83.94%, S10076.99–77.22%

30 October2026, America/Los_Angeles. Run `tile-followup-v1-run-20261030T233400Z-3572050-51b4498d`, binary `951df6cd75e956dae3c03d50a695d4ecb163969bffdf47e7c73af7231b63dd4c`, is **native validated, measured and independently verified**, controller exit0. Exact first, six-channel and original-order controls, original and OpenCV remain matched in the new study. No policy is adopted.

New-family all-six ranges: primary `p16_stride48_tail6`87.89–88.24%; C192 same variant**83.66–83.94%**; C512 `m4x24_kc192`83.35–83.66%; C80 `p16_stride32_tail6`82.03–82.40%; S100 `p64_stride80_tail6`**76.99–77.22%**. Retain exact prior controls wherever they win. No new primary90/95% or all-five80% achievement. The controlled32→48 scratch-stride intervention improves C192; the4×24 and compact10×8 variants do not reach the requested targets. Cache-capacity/load-port arithmetic did not predict an achieved full-call speed.

Both optimized and separate ASan/UBSan builds pass**73,272 calls/3,053 shapes**; all**840 numerical checks/35 captured shapes**, **4,095 timing batches and1,485 output checks** pass. All five independently recomputed CSVs are byte-identical. No short retry/descheduling flag; minimum thread-CPU/elapsed0.995387. All samples and input+16 remain preserved separately. ECE inspection classes show4×24 at12FMAs/23 instructions/16YMM, and10×8U4 at40FMAs/88 instructions/12YMM, no vector-stack references/calls in those classes. These summaries do not prove stall-free issue or a unique cache mechanism. Manual-review-required reminders remain true.

The input-line model explicitly charges TWO64-byte lines per24-position row at stride80: KC192 input coverage24KiB plus~3KiB current packed4 weights, compared with KC25632KiB plus~4KiB. Compact10×8 shares input lines between channels; its theoretical full-tile load-port ceiling29.09 FLOP/cycle excludes tails, copying, setup and other stalls. Retained weights include original plus packed4/5/10; all recurring copies/partial outputs/cleanup are timed. Neither a capacity fit nor a conditional kernel ceiling establishes the public-call target or general impossibility.

Full native collection SHA256 `0ffc5694fe00d75497355661b066984adbc9dbc1a348de6a5c666984687d061a` and assembly stay on ECE. The ECE pair check verifies114 files; filtered return SHA256 `3e27a665248a249a9c11399977d8c9e674943b4867a541057ded2a483646cdee` verifies115 returned hashes plus four withheld assembly/archive members. All32 prepared files match; final controller/identity/preservation checks pass. Scientific records are additive, original estimates/policy unchanged. No target execution or assembly inspection on Mac.

The next separate block-copy study compares wholeC panel packing with per-KC prefix packing. It preserves the exact same number of input values copied each call and ascending FMA order, while altering which copied rows remain active during a reduction block. KC96/128/64 add partial-output passes; their full costs must be measured. Paired GCC loop-alignment variants separately test compiler layout.95% feasibility remains unproven; these failed tile trials do not establish impossibility.

Evidence: [verification](../archives/experiments/12_tile_followup/tile-followup-v1-summary-export-20261030T234524Z/verification.json), [independent results](../archives/experiments/12_tile_followup/tile-followup-v1-summary-export-20261030T234524Z/analysis/tile-followup-v1-run-20261030T233400Z-3572050-51b4498d/best_cases.json), [source/protocol](../archives/project_support/diagnostics/tile_followup_v1/README.txt), [new block-copy protocol](../archives/project_support/diagnostics/chunk_copy_v1/README.txt).

<a id="chunk-copy-followup"></a>

## Per-block copy and compiler loop alignment

30 October2026, America/Los_Angeles. **Implemented, native validated, measured and independently verified.** Run `chunk-copy-v1-run-20261030T234742Z-3577434-083890ea`, binary `804ebd217c4b4cd7b28d1f3251e6fa443baa26a05da80ada097fbc0738b49f01`, controller exit0. Eight variants compare M6U2 whole-C copy, KC128 whole versus prefix copy, KC96/64 prefix copy and GCC loop-alignment controls; M5 tail6 controls retain the preceding implementation. Current input values are copied once on EVERY call in both schedules. Local reduction indices plus weight-base rebasing retain ascending global FMA order; extra partial-output passes and all copy instructions are timed.

New-family all-six ranges: primary **88.87–89.03%** (`m6_kc256_whole`), C19280.35–81.69%, C51284.25–84.62%, C8080.45–80.76%, S10075.43–77.20%. The exact frozen layout primary control remeasures **88.93–89.10%** in this SAME study: the new primary winner changes cycles by −0.185% to +0.052% reduction versus that control, so the experiment establishes no reliable new primary improvement. Retain the better exact earlier libraries on every shape. Prefix packing/smaller KC does not close either gap; alignment changes do not establish a general gain. Historical peak ranges are never added to within-study reductions.

Each optimized/sanitizer guard passes **97,696 calls/3,053 shapes**; **1,120 numerical checks/35 shapes**, **4,725 timing batches and1,755 output checks** pass. Five independent CSVs match byte for byte. **One descheduling flag is retained**, minimum CPU/elapsed0.952343; no short retry. All samples remain. The first offline review failed after matching the numeric CSVs because its metadata assumed a control name removed in the new study. The failed extraction/analysis and failure explanation remain under `review_attempt1/`; the corrected generic reviewer reruns into a fresh extraction. No native record was edited.

[Verification](../archives/experiments/13_chunk_copy/chunk-copy-v1-summary-export-20261030T235943Z/verification.json) accounts for114 ECE native/raw pairs,115 returned hashes,32 source/manifest files and four retained assembly/archive members. Full collection SHA256 `0ae53ca5b079b7dd0c715b8ada20a302ec353d37dd6321b918aa82b55f04f643`; filtered return `a61842f76be4fb8cc28c6f80985f80a9bca7d65401817db5842171e63837b100`. All assembly work/target execution stayed on ECE. Scientific metadata is additive; original source, policy and official estimates remain unchanged. [Source/protocol](../archives/project_support/diagnostics/chunk_copy_v1/README.txt).

<a id="weight-held-followup"></a>

## Weight-held3×32: intended schedule, emitted work and corrected trial

30 October2026, America/Los_Angeles. A3×32 schedule models12 accumulators, three held weight broadcasts and one input vector, fitting16YMM. This differs from the original17-register input-held schedule. The unforced v1 compiler instead emits12 memory-operand FMAs plus three broadcasts per channel,15 load operations for192 useful FLOPs. Its conditional two-load-port full-tile ceiling is25.6 FLOP/cycle, excluding setup/tails/copies; this bound describes that emitted implementation only. Optimized and sanitizer guards each pass48,848 calls/3,053 shapes and all560 numerical checks pass bitwise original before timing. The controller was then gracefully interrupted during process1: **382 accepted partial samples and every record remain; zero complete processes, no partial median is goal evidence.** [Interrupted integrity review](../archives/experiments/14_weight_held/weight-held-v1-summary-export-20261031T000431Z/partial_integrity_review.json). Run `weight-held-v1-run-20261031T000118Z-3581939-cb449cbc`, binary `cea020bd3508840ea248a27d702a6ea80724ed03d7f232a1cd4b4a5df024c996`.

A separate v2 source/generator/header was created **entirely on ECE**, inserting an empty extended-asm register constraint after the current input load. It adds no literal instruction but may alter generated loads/moves/spills, all of which are charged. ECE summaries show forcedU1 main classes12FMAs/23 instructions/16YMM, zero memory-operand FMAs/vector-stack references/calls. U2 classes show24FMAs/43–46 instructions/16YMM and2–4 vector-stack references with1–2 memory FMAs. Thus source register arithmetic alone did not guarantee the intended reuse; actual compiler effects matter. Manual-review reminders remain true; no separate human raw-assembly review is claimed.

The corrected run `weight-held-v2-run-20261031T000749Z-3583875-0761be0a`, binary `f029e41523b0b772c2fe2cb5f5beaea62b12ee2f09870a51c049feb2d2eb141f`, **completes native validation, all three timing processes and independent verification**, exit0. Each guard48,848 calls/3,053 shapes;560 numerical checks/35 shapes;3,780 accepted batches/1,350 output checks; five independently recomputed CSVs byte-identical. No short retries/descheduling flags, minimum CPU/elapsed0.995898. Best new-family forcedU1 KC128 all-six ranges: primary **84.08–84.39%**, C19280.59–80.69%, C51284.18–84.37%, C8081.97–82.33%, S10073.17–73.58%. Earlier exact controls remain better overall. The corrected compiler schedule closes neither primary90/95% nor S10080%; unsuccessful trials are not an impossibility proof.

[Complete verification](../archives/experiments/14_weight_held/weight-held-v2-summary-export-20261031T001754Z/verification.json) accounts for115 ECE native/raw pairs,116 returned hashes,33 source/manifest files and four retained members. Complete collection SHA256 `3c9c2ced880fbada91b3d9aa83b2b3d892471299c71e46c1ff1b41fa9b5c4506`; filtered return `d1d4fe48db5e15c9960c5a80a418a1c1f74d214f769f821f5806891b9d1a7eb4`. The preparation header-comment failure and v1 native interruption remain separate evidence. Source bytes were copied locally by hash; v2 generators/compiler/target libraries/assembly inspection never ran on Mac. Original policy, official estimates and frozen evidence remain unchanged. [V2 protocol](../archives/project_support/diagnostics/weight_held_v2/README.txt).

<a id="compact-block-followup"></a>

## Compact panels and bounded prefetch: no remaining target closed

30 October2026, America/Los_Angeles. **Implemented, native validated, measured and independently verified.** Run `compact-block-v1-run-20261031T002003Z-3589972-4e019317`, binary `d572662f6322601dba1265f4c996bf2734c075571f810ecc4c7477ffb531172c`, completes with exit0. M6U2 KC128 panel32/stride32 compares whole-C copy, per-KC prefix copy, and the latter plus16-channel-ahead weight prefetch; compact M5U1 tail6 panel16/stride16 is the fourth variant. Exact first/layout/tile/chunk/weight-held controls, original and OpenCV remain fixed.192KiB versus256KiB estimated working sets are capacity arithmetic, not residency or causal proof.

| C / S / O | Best new-family all-six range (compact M5 tail6, id3) | Best including exact remeasured controls |
|---|---|---|
| 256 /400 /256 | 87.51–87.73% | `frozen_layout_best` 88.44–88.73% |
| 192 /1600 /64 | 83.11–83.57% | `frozen_tile_best` 83.14–83.86% |
| 512 /400 /256 | 84.89–85.52% | `m5_p16_compact_tail6` 84.89–85.52% |
| 80 /400 /80 | 81.66–81.93% | `frozen_layout_best` 82.47–84.13% |
| 384 /100 /256 | 76.43–76.69% | `m5_p16_compact_tail6` 76.43–76.69% |

The primary90/95% and all-five80% criteria remain unmet. This table uses only the current run; historical percentages are not pooled or compounded. Preserve earlier libraries where they win. Compact scratch helps the C512 maximin choice, while prefetch/prefix packing does not close either remaining gap. No single cache mechanism is identified.

Both optimized/sanitizer guards pass48,848 calls/3,053 shapes EACH;560 numerical checks/35 shapes,4,095 timing batches and1,485 output checks pass. No short retry/descheduling flag; minimum CPU/elapsed0.995436. Five independently recomputed CSVs match byte for byte. ECE-derived classes show unprefetched M6U2 main24FMAs/44 instructions/15YMM versus prefetched24FMAs/48 instructions/15YMM, one prefetcht0 and no vector-stack references/memory-FMAs/calls in those classes. The extra prefetch control/actual instruction work is charged; the source bound prevents out-of-owned-group address formation. Manual-review reminders remain true.

[Verification](../archives/experiments/15_compact_block/compact-block-v1-summary-export-20261031T003010Z/verification.json) accounts for114 ECE native/raw pairs,115 returned hashes,32 source/manifest files and four retained assembly/archive members. Full collection SHA256 `86142163f8d8f0ac53efee78a444a856492659feeced1d816e8700fb13d8c55d`; filtered return `f5ebc1f3fdbcf48ba2531b79c37447468bd2ea125520876171081517afb6a5a0`. All target/assembly work remains on ECE. Scientific metadata is additive; frozen evidence, official estimates and original policy remain unchanged. [Matched synthesis](../archives/experiments/15_compact_block/matched_synthesis.json), [source/protocol](../archives/project_support/diagnostics/compact_block_v1/README.txt).

The next separate tail study changes the SIMD orientation only for S100's final four positions, retaining12 output accumulators in a24-output-channel×4-position kernel, fixed packed8 weights and charged output rearrangement. Its29,760-cycle potential saving is conditional schedule arithmetic before compiler/cache/conversion costs. A register-forced version is generated only on ECE. M6 final6+4→5+5, panel16 and S100 mainKC192 are additional explicitly paired controls. Native gates and the complete replicated protocol are mandatory before claims;95% feasibility remains unproven.

<a id="tail-vector-followup"></a>

## Four-position output-channel SIMD tail: all five shapes above80% in one matched study

30 October2026, America/Los_Angeles. **Implemented, native validated, measured and independently verified.** Run `tail-vector-v1-run-20261031T003104Z-3597359-12f50498`, binary `deee423a1c6ffc4fd2d2be6a901a3a771dbaeef1e9ad168985d68a863ae65be2`, controller exit0. S100's final four valid positions change from masked spatial SIMD to24 output channels×4 positions, with16 final output channels. Packed8 adds393,216 fixed weight bytes at exact C384/S100/O256; output rearrangement and explicit temporary up to384 bytes are inside every call. No reduction reassociation or cached input/output. Other shapes test final6+4→5+5 and smaller panels; variant3 also tests S100 mainKC192 with its fullC tail exactly once at the first block.

| C / S / O | Best new-family variant and all-six range | Best including exact remeasured controls |
|---|---|---|
| 256 /400 /256 | `tail_control` 88.47–88.73% | `tail_control` 88.47–88.73% |
| 192 /1600 /64 | `tail24_register` 81.61–82.28% | `frozen_tile_best` 83.57–83.95% |
| 512 /400 /256 | `tail_control` 84.40–84.85% | `frozen_compact_best` 84.98–85.41% |
| 80 /400 /80 | `tail24_register_block` 80.10–80.76% | `frozen_layout_best` 82.81–83.57% |
| 384 /100 /256 | `tail24_unforced` 80.73–81.82% | `tail24_unforced` 80.73–81.82% |

**All-five strictly>80% is observed for these descriptive per-shape choices in this one matched run.** Primary90/95% remains unmet. This does not adopt a production dispatcher or establish a full35-shape/100-image replay. Exact earlier libraries retain their gains wherever better; ranges are not pooled with older studies.

S100 cycle reduction versus `frozen_first`: 7.34–9.49%. S100 cycle reduction versus `frozen_layout`: 6.75–8.69%. S100 cycle reduction versus `frozen_tile`: 5.21–6.72%. S100 cycle reduction versus `frozen_chunk`: 4.49–7.17%. S100 cycle reduction versus `frozen_compact`: 3.27–5.57%. The conditional29,760-cycle ideal-tail estimate was a motivation, not an additive measured component. ECE summaries show both unforced and forced24×4 main tail classes12FMAs/23 instructions/16YMM, zero memory-FMAs/vector-stack references/calls. Thus the compiler already emits the intended unforced schedule here; the empty register constraint does not supply the winning S100 gain. The KC192 variant's additional partial outputs remain charged, and it does not win this shape. These are emitted-code and full-call observations, not unique cache-stall attribution.

Both optimized/sanitizer guards pass48,848 calls/3,053 shapes EACH;560 numerical checks/35 shapes pass bitwise original,FP64,bias/no-bias/changed input. All4,095 accepted batches and1,485 output checks pass under the unchanged protocol. Five independently recomputed CSVs byte-identical; no short retry/descheduling flag, minimum CPU/elapsed0.995158. Manual-review reminders remain true. All source/register-constraint generation, assembly inspection and target execution occurred on ECE. Final source bytes were copied locally by hash only; no local generator/compiler/target execution for the register-constrained tail source.

[Verification](../archives/experiments/16_tail_vector/tail-vector-v1-summary-export-20261031T004101Z/verification.json) accounts for116 ECE native/raw pairs,117 returned hashes,34 source/manifest files and four retained members. Full ECE collection SHA256 `20d643bb23baabb3d60e5ccba66e327bad53b3eb32fad2150b990bc6fcc2da7b`; filtered return `a5edc871d7c02586c7efbbd672813f1bde00214ff87c830bbcfe644c369d041a`. [Matched synthesis](../archives/experiments/16_tail_vector/matched_synthesis.json), [source/protocol](../archives/project_support/diagnostics/tail_vector_v1/README.txt). Metadata is additive; all frozen controls/evidence and original policy/official estimates remain unchanged.

A separate paired primary cached/non-temporal output-store test now fixes exact tail controls0/2/0/3/1 before results, preserving first/layout/tile/compact controls. It includes an sfence inside every streaming public call and alignment fallback. Later output-consumer read costs remain outside this operator boundary; no pipeline benefit is assumed.95% feasibility remains unproven.

<a id="stream-output-followup"></a>

## Paired output-store study: no90%; later S100 threshold does not fully repeat

30 October2026, America/Los_Angeles. A first v1 passes optimized/sanitizer48,848 calls/3,053 shapes EACH and560 numerics, then rejects a harness control-count mismatch (compact4 versus hardcoded8) before timing. **Zero timing samples**, all native/source/package/failure records preserved; [failed integrity](../archives/experiments/17_stream_output/failed_v1_integrity_review.json). The separate v2 reads every control count from fixed configuration, and its full fake-worker test enforces each count. All native gates are rerun. No frozen v1 file or result is corrected in place.

V2 run `stream-output-v2-run-20261031T004511Z-3607797-97679e3e` **completes native validation, three-process timing and independent verification**, exit0. Candidate SHA256 `d74c34b4838aa9a068d2e71335c4e10c52d24c2eef36d9b6a33644e8d8ef65fd` is identical to failed v1: the correction changes harness expectations, not kernel code. Four primary-only variants form paired cached/streaming stores at panel16/64, same M6U2/final5+5. Streaming checks32-byte output alignment/falls back to cached, writes final10 channels cached and executes sfence **inside every streaming public call**. Benchmark output is64-byte aligned; no all-placement timing guarantee follows from legality of the32-byte branch. Later consumers may pay cold-output reads outside this boundary; no pipeline/adoption claim.

Primary `stream_p16` cycle reduction versus its exact same-panel cached variant: -1.64–-1.46% (negative is regression). Primary `stream_p64` cycle reduction versus its exact same-panel cached variant: 0.32–0.65% (negative is regression). Neither store choice reaches90/95%. ECE counts12 static vmovntps stores and one sfence in each streaming function, zero in cached functions; no raw assembly is returned. This intervention does not identify a unique L1 cause.

| C / S / O | Best including exact remeasured controls, all-six range |
|---|---|
| 256 /400 /256 | `frozen_layout_best` 88.76–89.06% |
| 192 /1600 /64 | `frozen_tile_best` 83.54–83.82% |
| 512 /400 /256 | `frozen_compact_best` 84.70–85.37% |
| 80 /400 /80 | `frozen_layout_best` 82.29–83.53% |
| 384 /100 /256 | `frozen_tail_best` 79.81–81.30% |

The exact S100 tail winner that reached80.73–81.82% in Step39 remeasures **79.81–81.30%** here: 2/6 medians do not exceed80%. **Step39's all-five80% is a scoped observed result, not fully repeated by this later control.** Preserve both studies and every sample; do not replace this cell with historical faster medians or claim a universal lower bound. Original source/control identities pass; no short retries/descheduling flags (minimum CPU/elapsed0.994975), so a specific shift mechanism remains unresolved.

Both fresh optimized/sanitizer guards pass48,848 calls/3,053 shapes EACH;560 numerical checks/35 shapes,4,095 accepted timing batches and1,485 output checks pass. All five independent CSVs byte-identical. [Verification](../archives/experiments/17_stream_output/stream-output-v2-summary-export-20261031T005510Z/verification.json) verifies114 native/raw ECE pairs,115 returned hashes,32 source/manifest files and four retained members. Full collection SHA256 `f2df48c6752ffaf980a0064c8c76959c779ad3a19f1879091d3b97e71a8e635b`; filtered return `627934c377f03188f005fb08468702bd709b222eefca1229689b33269edf967c`. All assembly/target execution stayed ECE-only; manual-review reminders retained. Scientific metadata additive, original policy/official estimates unchanged. [Matched synthesis](../archives/experiments/17_stream_output/matched_synthesis.json), [v2 protocol](../archives/project_support/diagnostics/stream_output_v2/README.txt).

A new full-operator16×6/24×4 channel-SIMD experiment applies the orientation that helped S100's tail to both exact primary and S100 geometries, charging input-panel copy and every output rearrangement. U2/forced S100 variants also use192+192 reduction blocks with charged partial-output gathers/stores. This is a distinct experiment, not a speed-filtered restart; prior results/failures remain. Source/register constraints are generated only on ECE. Primary90/95% remains unmet and95% feasibility unproven.

<a id="orientation-followup"></a>

## Full-operator output-channel SIMD: valid but slower than retained controls

30 October2026, America/Los_Angeles. **Implemented, native validated, measured and independently verified.** Run `orientation-v1-run-20261031T005856Z-3621692-31196369` completes with exit0. Four variants apply16 output channels×6 spatial positions or24×4 to exact primary/S100; U1/fullC/unforced versus orderedU2/forced, with S100 latter additionallyKC192. Every input copy, output temporary/rearrangement, partial NCHW gather/store and cleanup is inside the public call. Source register budgets15/16YMM and24/28KiB primary footprint estimates did not predict full-call speed. More weight rereads and conversion are real combined costs; their isolated runtime fractions have not been measured.

| C / S / O | Best new-family variant and all-six range | Best with exact remeasured controls |
|---|---|---|
| 256 /400 /256 | `o24x4_u1` 59.97–60.45% | `frozen_layout_best` 88.82–88.93% |
| 192 /1600 /64 | `o24x4_u2_forced` 77.64–78.07% | `frozen_compact_best` 83.35–83.69% |
| 512 /400 /256 | `o16x6_u2_forced` 81.13–81.48% | `frozen_compact_best` 85.37–85.71% |
| 80 /400 /80 | `o16x6_u2_forced` 79.61–79.89% | `frozen_layout_best` 82.18–83.46% |
| 384 /100 /256 | `o16x6_u1` 61.21–62.67% | `frozen_tail_best` 80.79–82.29% |

All five retained choices exceed80% in this matched run; primary90/95% remains unmet. The unchanged S100 tail control returns80.79–82.29%, while its prior Step40 range was79.81–81.30%. Preserve this variation, not just faster observations; there is no universal80% lower bound or unique shift explanation. This does not adopt/replay a production policy.

Each optimized/sanitizer guard passes48,848 calls/3,053 shapes; all560 numerical checks/35 shapes,4,095 accepted batches and1,485 output checks pass. Five independent CSVs byte-identical. ECE main classes:16×6U1 12FMAs/23 instructions/15YMM clean; U2 24/44/15 clean;24×4U1 12/23/16 clean; U2 24/43/16 with two vector-stack references and one memory-FMA. No separate human assembly review or isolated stall cause claimed; manual-review reminders remain. All header/register generation, syntax/native builds and target execution stayed on ECE; local source copy was hash-only.

No short retry; 0 descheduling flags retained; minimum CPU/elapsed0.994786. [Verification](../archives/experiments/18_orientation/orientation-v1-summary-export-20261031T011018Z/verification.json) accounts for117 ECE native/raw pairs,118 returned hashes,35 source/manifest files and four retained members. Full collection SHA256 `55ae1fb9adfe03d703a9becbbcc5390c370686f1644403029177a26ba633a3c2`; filtered return `4f30d62db532a811190e29a3e8fb4cec372d1dfbb81531778cc746f6c3bb0739`. [Matched synthesis](../archives/experiments/18_orientation/matched_synthesis.json), [protocol](../archives/project_support/diagnostics/orientation_v1/README.txt). Scoped metadata additive; original policy/official estimates and frozen evidence unchanged.

The next distinct experiment packs each reduction block contiguously across output groups, comparing it with the old group-major representation at the same KC128/panel64/stride80. It also tests panel32/stride48 andKC64. S100 uses output pitch112 while computing only100 positions, with charged final conversion and the validated fullC four-position tail. Virtual active address span is a design hypothesis, not proof of physical cache mapping/residency or a speed prediction.95% feasibility remains unproven.

<a id="reduction-major-followup"></a>

## Reduction-major fixed weights and valid-only S100 output pitch

30 October2026, America/Los_Angeles. **Implemented, native validated, measured and independently verified.** Run `reduction-major-v1-run-20261031T011504Z-3637053-6b3987d2` completes with exit0. Four variants compare KB128-major and old group-major weights at identical KC128/panel64/stride80, then KB128-major/panel32/stride48 andKB64-major/panel64/stride80. Primary's active full6 weight rows occupy125,952 contiguous bytes in the new format instead of separated C slices; this virtual address-span intervention is not proof of physical cache/TLB causality. Both new fixed matrices are retained/accounted even when a variant does not use them.

S100 computes only100 valid positions into aligned output pitch112, then copies100 floats/channel back on EVERY call. All main partial output, the fullC24×4 tail (once at kb0), temporary traffic and public conversion are timed. This **has no100/112 compute ceiling**: the unused pitch cells are not computed. The earlier89.286% bound applies only to Step32's different112-computed-position algorithm. Fixed preparation/storage and maximum384-byte explicit tail temporary are separately disclosed.

`s640-i001-n074`: KB128-major reduces cycles5.40–5.83% versus the exact same-KC/panel/stride group-major variant across all six medians. `s320-i001-n086`: KB128-major reduces cycles4.85–5.39% versus the exact same-KC/panel/stride group-major variant across all six medians. This measured representation/code-address intervention still does not beat the retained fullC primary winner. It does not isolate a physical-set or miss-latency mechanism.

| C / S / O | Best new-family variant and all-six range | Best with exact remeasured controls |
|---|---|---|
| 256 /400 /256 | `kb128_major_p32` 85.06–85.57% | `frozen_tail_best` 88.84–88.93% |
| 192 /1600 /64 | `kb64_major_p64` 78.00–78.39% | `frozen_compact_best` 83.39–83.73% |
| 512 /400 /256 | `kb128_group_p64` 81.09–81.47% | `frozen_compact_best` 85.63–86.11% |
| 80 /400 /80 | `kb128_major_p64` 79.65–80.01% | `frozen_layout_best` 82.65–83.79% |
| 384 /100 /256 | `kb128_major_p64` 78.50–79.23% | `frozen_tail_best` 81.49–82.01% |

All-five>80% is observed for the retained per-shape choices here; primary90/95% remains unmet. Step40's exact S100 tail79.81–81.30% remains a repeatability limit, alongside Step39/41/42 observations above80%. No study is pooled/replaced, and no production dispatcher or100-image replay is adopted.

Each optimized/sanitizer guard48,848 calls/3,053 shapes;560 numerical checks/35 captures;4,095 accepted batches/1,485 output checks all pass. Five independent CSVs byte-identical. 0 short retries/0 descheduling flags retained; minimum CPU/elapsed0.995222. [Verification](../archives/experiments/19_reduction_major/reduction-major-v1-summary-export-20261031T012549Z/verification.json) accounts for118 native/raw ECE pairs,119 returned hashes,36 source/manifest files and four retained members. Full collection SHA256 `c24571726cecb1a3e68a4a6268bf18f9d8aefa74ccad80a20b733781dd523697`; filtered return `23f7fe7e0cd5b03ed75091767ed54f99bc4a8efebc4e7a4bfb355f48f042a8ce`. All target/assembly work stayed ECE-only; manual-review reminders retained. [Matched synthesis](../archives/experiments/19_reduction_major/matched_synthesis.json), [protocol](../archives/project_support/diagnostics/reduction_major_v1/README.txt).

A preparation receipt KeyError occurred after all source/syntax/model checks; the original driver/failure and checked source/logs are preserved. A separate ECE finalizer wrote only missing metadata and froze the unchanged checked source. No target timing had started at that failure. Scoped scientific fields are additive; official estimates/original policy unchanged.

The next experiment holds the retained six-channel primary algorithm fixed and compares ordered U1/U2/U4/U8 under the original GCC8.5 policy. It preserves each output's C order and all recurring costs, with U2 as an in-library control. No compiler substitution is performed.95% feasibility remains unproven.

<a id="best-unroll-followup"></a>

## Ordered unroll in the retained six-channel primary

30 October2026, America/Los_Angeles. **Implemented, native validated, measured and independently verified.** Run `unroll-best-v1-run-20261031T013437Z-3651993-541f9d20`, candidate SHA256 `720bdeeaf852614d6aecdb2158c1b7ad9254a85e50203af694a224b86577af9a`, controller exit0. U1/U2/U4/U8 retain the same primary M6×16/fullC/panel64/stride80 and252+4 output handling. U2 is an in-library control; exact major/layout/tile/compact/tail controls remain fixed. Every output keeps ascending FP32 FMA order. S100 uses the canonical unforced fullC tail and all recurring copying/conversion remains timed. Original GCC8.5 flags/baselines stay unchanged.

Primary `m6_u1` cycle reduction versus in-library U2: -0.593–-0.271% (negative is regression). Primary `m6_u4` cycle reduction versus in-library U2: 0.423–0.637% (negative is regression). Primary `m6_u8` cycle reduction versus in-library U2: -3.106–-0.394% (negative is regression). These are matched six-median interventions, not isolated instruction-cache or stall attribution. ECE long-loop classes U4=48FMAs/85 instructions/16YMM, U8=96/165/16, no scalar/vector-stack references or memory-FMAs in those classes. Fewer loop-control instructions and a fitting register assignment do not alone establish whole-call performance. Manual-review reminders remain true; no separate human raw-assembly review is claimed.

Both optimized and separate Clang ASan/UBSan guards pass48,848 calls/3,053 shapes EACH. All560 numerical checks/35 captures,4,095 accepted timing batches and1,485 output checks pass. Five independently recomputed CSVs byte-identical. 0 short attempts/0 descheduling flags retained; minimum CPU/elapsed0.995322. [Verification](../archives/experiments/20_best_unroll/unroll-best-v1-summary-export-20261031T014829Z/verification.json) accounts for117 ECE native/raw pairs,118 returned hashes,35 source/manifest files and four retained assembly/archive members. Full ECE collection SHA256 `4d9f111ffa02d80c90316752005658a8027a024ef81e8fc531df2eed2f88fcdc`; filtered return `babb2a84b98e0dc613890fec0e9bc15412e3fa755a84b483f6256f0bc32ea585`.

<a id="unroll-layout-followup"></a>

## Ordered U4 panel and scratch-stride interaction

30 October 2026, America/Los_Angeles. **Implemented, native validated, measured and independently verified.** Run `unroll-layout-v1-run-20261031T015039Z-3662931-69436dba`, candidate SHA256 `498a2fea491a18c473ac22127b3d6f6e7a6ec6371b8b5dfabc82fbcefe779cd1`, controller exit 0. Only the primary panel/stride changes: (64,80), (32,48), (64,64), (64,96). All retain M6×16, U4, fullC/KC256, ascending FMA order and 252+4 output handling. The in-library (64,80) control and exact frozen U4/layout/tile/compact/tail controls are predeclared. Other measured shapes retain their fixed algorithms. The shared scratch allocation supports stride 96; logical placement/context equality across libraries is not claimed.

`u4_p32_s48` primary cycle reduction versus in-library `u4_p64_s80`: -0.753–-0.581% (negative is regression). `u4_p64_s64` primary cycle reduction versus in-library `u4_p64_s80`: -6.427–-4.356% (negative is regression). `u4_p64_s96` primary cycle reduction versus in-library `u4_p64_s80`: -8.636–-6.789% (negative is regression). The frozen preparation-only bottleneck_model.json inherited the previous [1,2,4,8] list; the actual primary uses U4 in all four variants. This is [corrected outside the frozen package](../archives/experiments/21_unroll_layout/preparation_metadata_correction.json), along with a four-other-shapes wording typo. Config/source hashes and native checks establish what executed; no frozen source was edited. These paired comparisons across six aligned medians establish whole-call effects, without isolating a physical cache/TLB mechanism. Valid input copying, output and cleanup remain inside every public call; fixed weight preparation and maximum-stride workspace are recorded separately. No output caching or free conversion is used.

Both optimized and separate Clang ASan/UBSan guards pass 48,848 calls across 3,053 shapes EACH. All 560 numerical checks across 35 captures pass before timing, including bias/no-bias, changed input, FP64 comparison and bitwise original comparison. The three-process/two-aligned-backing protocol retains the separate input+16 reference, seven rotated/reversed rounds and original anchors. All 4,095 accepted batches and 1,485 output checks pass. Five independently recomputed CSVs are byte-identical. Retained: 0 short attempts, 0 descheduling flags; minimum CPU/elapsed 0.995754. [Verification](../archives/experiments/21_unroll_layout/unroll-layout-v1-summary-export-20261031T020037Z/verification.json) verifies 118 returned hashes, 35 source/manifest files and 117 ECE native/raw pairs, plus four members retained on ECE. Full native collection SHA256 `e14971ebce3b448239d4cb5dfb38f7401991a546b59137e08c19786f14770bed`; filtered export `9099d4e2949c2e7e8059b658a57527d417b94c9c524fedc3bebb300a9ce36805`. Assembly generation/disassembly/inspection and target execution stayed on ECE; manual-review reminders remain unchanged.

<a id="u4-balance-followup"></a>

## Ordered U4 balanced cleanup and guarded prefetch

30 October 2026, America/Los_Angeles. **Implemented, native validated, measured and independently verified.** Run `u4-balance-v1-run-20261031T020238Z-3670969-cc318a61`, candidate SHA256 `27e6e2e57d3845fe14e549bdc81618363ac757539ec68475e3db5331b8aa60b4`, controller exit 0. A primary-only 2×2 factorial retains M6×16/U4/fullC/KC256/panel64/stride80 and compares 252+4 with 246+5+5 output cleanup, each without/with guarded weight prefetch 16 local reduction channels ahead. Every output retains ascending FMA order. The in-library base and exact frozen current U4-family/layout/tile/compact/tail controls are fixed before timing. Other four measured shapes and maximum-stride96 scratch are unchanged. Context/address equality across libraries is not claimed. A conditional ideal cleanup saving of 6,400 cycles is a calculation under declared recurrence/issue assumptions, not a measured fraction or additive prediction.

`u4_balance` primary cycle reduction versus in-library `u4_base`: -0.633–-0.216% (negative is regression). `u4_prefetch` primary cycle reduction versus in-library `u4_base`: -0.151–0.108% (negative is regression). `u4_balance_prefetch` primary cycle reduction versus in-library `u4_base`: -0.506–-0.235% (negative is regression). `u4_balance_prefetch_versus_u4_prefetch` cycle reduction: -0.460–-0.226%. `u4_balance_prefetch_versus_u4_balance` cycle reduction: -0.155–0.126%. These paired comparisons across six aligned medians establish whole-call effects, without isolating a physical cache/TLB mechanism. Valid input copying, output and cleanup remain inside every public call; fixed weight preparation and maximum-stride workspace are recorded separately. No output caching or free conversion is used.

Both optimized and separate Clang ASan/UBSan guards pass 48,848 calls across 3,053 shapes EACH. All 560 numerical checks across 35 captures pass before timing, including bias/no-bias, changed input, FP64 comparison and bitwise original comparison. The three-process/two-aligned-backing protocol retains the separate input+16 reference, seven rotated/reversed rounds and original anchors. All 4,095 accepted batches and 1,485 output checks pass. Five independently recomputed CSVs are byte-identical. Retained: 0 short attempts, 0 descheduling flags; minimum CPU/elapsed 0.994584. [Verification](../archives/experiments/22_u4_balance/u4-balance-v1-summary-export-20261031T021242Z/verification.json) verifies 118 returned hashes, 35 source/manifest files and 117 ECE native/raw pairs, plus four members retained on ECE. Full native collection SHA256 `dd2a0e7c29d86e0ffb3bdd301be4c0da3256f0f4879f06c27feeb6e5037682bd`; filtered export `cec8f0c7fbc4fb806cd9df1f55b7f0013cc9973660414081c38d391232f1726e`. Assembly generation/disassembly/inspection and target execution stayed on ECE; manual-review reminders remain unchanged.

<a id="optimization95-followup-outcome"></a>

## Current 90/95% outcome and remaining costs

**primary ≥90% unmet; primary ≥95% unmet; all five strictly >80% achieved in this matched study.** Primary reaches **88.93–89.07%** in the final matched run. Select each descriptive per-shape choice by its minimum of six aligned process/backing medians from this run alone. Exact frozen controls retain earlier gains where better. This is an experimental selection; original production policy and official estimates remain unchanged.

| C / S / O | Selected descriptive variant | Six aligned median peak range |
|---|---|---|
| 256 / 400 / 256 | `u4_prefetch` | 88.93–89.07% |
| 192 / 1600 / 64 | `frozen_compact_best` | 83.64–84.05% |
| 512 / 400 / 256 | `frozen_compact_best` | 85.47–85.79% |
| 80 / 400 / 80 | `frozen_layout_best` | 83.09–83.67% |
| 384 / 100 / 256 | `u4_prefetch` | 80.37–81.96% |

The exact frozen current U4-family primary control remeasures 88.81–89.38%. The selected primary's paired cycle reduction against it is -0.455–0.200% across the six aligned medians. This whole-call comparison includes library/code/context-layout effects; a cross-run change in peak percentage is not isolated attribution.

S100 reached 80.73–81.82% in Step 39, remeasured 79.81–81.30% in Step 40, then returned above 80% in subsequent controls. The earlier below-80% cell remains evidence of a repeatability limit and is not pooled away. The full original 35-shape alignment matrix remains complete; universal timing-repeatability claims require separate evidence.

The best retained primary observation is **89.38–89.57%** from the earlier, separately verified U4 layout-control run `unroll-layout-v1-run-20261031T015039Z-3662931-69436dba` ([complete one-run checkpoint](../archives/experiments/21_unroll_layout/twelve_study_summary.json)). Its source and exact controls remain frozen. It needs a calculated further 0.693% cycle reduction for 90% and 5.919% for 95%. The latest table above remains a distinct matched run; no favorable cells are combined across runs and its prefetched variant is not declared a global improvement over the earlier observation.

Calculated from the worst primary median (1,842,383.5 cycles): the 90% budget is 1,820,444.4 cycles and requires another 1.191% cycle reduction; the 95% budget is 1,724,631.6 cycles and requires 6.391%. The compute-only 32-FLOP/cycle floor is 1,638,400 cycles, leaving just 86,231.6 cycles above that floor at 95%. These are necessary arithmetic budgets, not predictions or an impossibility proof.

Every primary call still copies 409,600 valid input bytes and writes 409,600 valid output bytes. Coefficient loads/broadcasts, tile setup and cleanup, loop work and data-delivery stalls also remain. Individual cycle fractions are unisolated: logical bytes cannot be added as separate stall times. Reduction-major weights improve same-KC controls but lose to the retained fullC primary; full-operator channel SIMD is slower with all rearrangement costs charged; fenced output streaming does not close the target. U4 improves the retained U2 primary by 0.42–0.64% in Step 43, while U8 regresses. A separate early counter diagnostic lowers retired instructions 7.010M→6.031M while cycles slightly rise, so fewer instructions and a fitting register count do not alone prove faster execution.

95% feasibility remains unproven. Unsuccessful implementations do not prove impossibility. Explicit staged-load/software-pipeline schedules, targeted data-delivery profiling and other layouts under the same compiler policy remain untested possibilities, without predicted gains. No compiler substitution, reassociation, precision change, denominator change, cached output or uncharged recurring conversion was used. Further trials require separate frozen sources and the same native safety/numerical/replicated protocol.

Across 13 complete studies: 65 variant entries, 793,780 guard calls in EACH optimized/sanitizer build class, 9,100 captured numerical checks, 53,865 accepted timing batches and 19,575 output checks. These are engineering coverage totals, not pooled performance statistics. The separate 240-batch counter profile, 382 accepted samples from interrupted weight-held v1, zero-sample failed store v1, all preparation failures and the retained descheduling flag remain separate records.

[Final matched synthesis](../archives/experiments/22_u4_balance/matched_synthesis.json), [calculated gaps](../archives/experiments/22_u4_balance/calculated_gaps.json), [13-study inventory](../archives/project_support/docs/optimization_20261030_summary.json), [preservation/resource audit](../archives/experiments/22_u4_balance/final_preservation.json). The [eleven-study checkpoint](../archives/experiments/20_best_unroll/eleven_study_summary.json) and [twelve-study checkpoint](../archives/experiments/21_unroll_layout/twelve_study_summary.json) remain separate. All frozen source/package/input/archive bytes and sidecars, original handoff, official estimates and prior scientific fields are preserved. No full-35-shape performance-policy selection, new 100-image replay, policy adoption, report reconciliation or submission is claimed; resources remain submission_ready=false.

<a id="systematic-bottleneck-profile"></a>

## Systematic exact-winner profiling and activation scope

30 October 2026, America/Los_Angeles. **Source analyzed; exact frozen kernel natively profiled and independently verified.** The timed public operation is FP32 1×1 Conv+bias with identity activation. There is no SiLU/sigmoid/exp activation in this kernel; SiLU fusion is a separate expanded-boundary proposal. [Public contract](../code/reference/include/p2.h), [fusion inventory](../archives/project_support/docs/design.md#complete-optimization-inventory). Optimizing an external activation would not establish a higher percentage for the current Conv+bias boundary.

The exact retained U4 winner, SHA256 `498a2fea491a18c473ac22127b3d6f6e7a6ec6371b8b5dfabc82fbcefe779cd1`, variant0, is unchanged. Both profiling passes rerun optimized and separate Clang ASan/UBSan guards (48,848 calls/3,053 shapes EACH per pass) and 560 numerical checks/35 captures before profiling. Two passes yield **96 non-multiplexed counter batches** and four sampled datasets totaling **484,221 locations**. CPU18/sibling38 quiet gates and two aligned input backings retained. This is a diagnostic harness, not replacement benchmark timing.

| ECE observation | Measured diagnostic result | Interpretation / limit |
|---|---|---|
| Main reduction loop bodies | 91.56–92.33% of cycle samples | Dominant code region, containing required FMAs and load/broadcast work. |
| Input-copy loop bodies | 4.96–5.77% of cycle samples | Nontrivial recurring cost; not a guaranteed removable fraction. |
| Cleanup reduction loop bodies | 1.46–1.52% of cycle samples | Smaller target; earlier rebalancing regression remains valid. |
| No-execution stalls with a pending memory load | 6.02% of cycles, median | Overlaps other counters; not an independent time bucket. |
| No-execution stalls with an L2 miss pending | 4.80% of cycles, median | Includes a subset of memory-pending behavior, not additive. |
| Store-buffer allocation stalls | 4.02% of cycles, median | Can overlap computation; not exclusive CPU time. |
| Frontend undelivered-slot estimate | 0.236% of issue slots, median | Little evidence here for another instruction-fetch/unroll intervention. |
| Data-TLB page-walk duration | 0.0040% of cycles, median | Page walks small in this packed-input diagnostic; STLB hits are separate. |

Cycle samples landing on FMAs do not make the FMAs wasted work: those operations implement the requested convolution, and sampled instruction pointers can skid while earlier loads cause a wait. Counter events overlap, and results collected in different groups/processes must not be combined into an additive phase-cost model. The two FMA-capable execution ports have median occupancy around0.886/0.887 events per cycle, but those ports also execute other operations; this is not a measured FMA-only utilization counter. L3 misses are low in this warm working set; this profile does not justify a DRAM-bandwidth optimization.

The profile uses a C++ diagnostic driver and its own context placements; timing-worker placements differ. Phase percentages and counter ratios locate candidates for intervention, without predicting a benchmark gain or a unique physical cache/TLB mechanism. Precise-load sample proportions are not converted to absolute per-call miss counts. All raw perf.data, perf script output, target code and native assembly inspection remain on ECE; only derived opcode/loop/phase counts and event records returned.

[Independent verification](../archives/experiments/23_primary_bottleneck_profile/primary-bottleneck-profiles-summary-export-20261031T024938Z/verification.json) checks373 returned hashes, frozen profiler sources, every numerical check, all96 counter batches, four recovered sample datasets and405 ECE native/raw archive pairs (172+223+10). All42 retained members are accounted for in the corrected return. [Profile scope and source](../archives/project_support/diagnostics/primary_bottleneck_profile_v1/README.txt). Intel's [Broadwell Server event definitions](https://perfmon-events.intel.com/platforms/broadwellx/core-events/core/) describe the model79/E5v4 counters; kernel perf event definitions were selected on ECE.

**Measurement repairs retained:** five four-programmable-event groups could not be scheduled; version2 recollected only those events in two-event groups, with no system-setting change. Perf4.18 rendered blank symbol-only text when the `ip` field was omitted; the native sample files were valid and were re-rendered/classified on ECE without re-execution or original-file modification. The first filtered exporter omitted JSONL logs; independent verification stopped, that export/extraction remains, and a new corrected export includes the missing records. [Group follow-up](../archives/experiments/23_primary_bottleneck_profile/counter_group_followup.json), [sample recovery](../archives/experiments/23_primary_bottleneck_profile/sample_rendering_recovery.json), [first-return limitation](../archives/experiments/23_primary_bottleneck_profile/first_filtered_export_limit.json).

<a id="profile-driven-direct-screen"></a>

## Profile-driven input-copy bypass: rejected after a controlled test

30 October 2026, America/Los_Angeles. **Implemented, native validated, measured and independently verified; primary-only performance scope.** Run `primary-direct-v1-run-20261031T024547Z-3701144-d49bd822`, candidate SHA256 `831bc7ee872bc7f050e8e93f733d4e4f2e0e34143301924265b43ae6ef8d7dd5`. Keep M6×16/U4/fullC/packed6 coefficients/252+4 output handling; change input from stride80 scratch copying to direct original NCHW stride400. Both useful work and ascending FMA order remain unchanged.

The direct version reaches86.65–86.88% and takes **3.035–3.250% more cycles** than its same-library packed control across all six aligned process/backing medians. Packed control reaches89.42–89.65%; exact frozen retained U4 control remeasures88.93–89.31%. The small control difference includes code/context-layout effects and is not a gain attributable to eliminating input packing. Removing the copy changes compute data delivery enough to lose overall; sampled copy time cannot simply be subtracted from runtime. A precise cache/translation explanation has not yet been isolated.

Each optimized/sanitizer guard passes24,424 calls/3,053 shapes; all280 numerical checks/35 captures pass BEFORE timing. Three independent processes, two aligned backings plus separate input+16, seven rotated/reversed rounds, original anchors,75ms calibration and>=50ms accepted batches remain unchanged. All693 accepted timing batches/243 output checks pass; five independently recomputed CSVs byte-identical. [Verification](../archives/experiments/24_profile_driven_direct/primary-direct-v1-summary-export-20261031T024937Z/verification.json), [primary-only matched synthesis](../archives/experiments/24_profile_driven_direct/matched_primary_synthesis.json).

This screen does not measure the other four shapes and establishes no new all-five performance claim or production policy. Frozen gains and official estimates remain. The next evidence-driven intervention retains packing/stride80 and changes only the copy implementation: four-row load grouping with an ECE-generated register-only compiler barrier. Its noinline helper/call/layout costs remain charged; any effect belongs to the complete implementation, not uniquely to a physical mechanism. That experiment is now measured separately below.

<a id="profile-driven-packbatch-screen"></a>

## Same-layout copy implementation: small measured primary gain

30 October 2026, America/Los_Angeles. **Implemented, native validated, measured and independently verified; primary-only timing scope.** Run `primary-packbatch-v1-run-20261031T025410Z-3706603-fb948571`, candidate SHA256 `593cbc2e5e22dd4a1a0fcf368b5435a0a017d74d819838cf2efb568c0f022e80`. Retain M6×16/U4/fullC/252+4, packed6 weights and input stride80 after the direct-input regression. Both variants copy409,600 valid input bytes on every call. The new implementation groups four rows in64-byte chunks, with eight input vectors before their dependent stores, an ECE-generated register-only compiler constraint and a noinline copy helper. All calls/moves and copying remain inside public-call timing; fixed storage is unchanged.

| Primary variant in this matched screen | Six aligned median peak range |
|---|---|
| Same-library per-row copy control | 89.20–89.37% |
| Four-row copy implementation | **89.41–89.56%** |
| Exact frozen preceding packed control | 88.18–88.79% |

The four-row implementation reduces complete public-call cycles **0.082–0.324% versus its paired same-library control in all six aligned medians**. This is a small observed implementation gain; no population-confidence, isolated memory-level-parallelism effect or new policy is claimed. Function/call/layout effects are included, and the distinct frozen control has its own context placement. The earlier primary-screen control89.42–89.65% and full-five-frame best89.38–89.57% remain separate evidence; no favorable cells are pooled.90% and95% remain unmet. The new candidate's worst median needs a calculated further0.659% cycle reduction for90% and5.887% for95%; these are budgets, not predictions.

ECE-derived inspection reports both16/64-position copy helpers use8 YMM registers and zero vector-stack references; source barriers produce an initial group of eight vector loads, while the64-position helper interleaves later chunk loads/stores. These are static derived counts, not a separate human review of every hot instruction. [ECE summary](../archives/experiments/25_profile_driven_packbatch/ECE_copy_loop_summary.json) matches the disassembly hash retained in native evidence. Raw instructions/operands were not exported or inspected on the Mac.

Each optimized/sanitizer guard passes24,424 calls across3,053 shapes. All280 numerical checks/35 captures pass before timing, including bias/no-bias, changed input, FP64 and bitwise original checks. Three independent processes/two aligned backings plus input+16, seven rotated/reversed rounds, original anchors,75ms calibration and>=50ms accepted batches are retained. All693 accepted batches/243 output checks pass; five independently recomputed CSVs are byte-identical.0 short attempts/0 descheduling flags retained; minimum CPU/elapsed0.996626. [Verification](../archives/experiments/25_profile_driven_packbatch/primary-packbatch-v1-summary-export-20261031T025752Z/verification.json) accounts for108 returned hashes,37 source/manifest files,107 ECE raw/native pairs and four retained members. Full native collection SHA256 `3d88acacc1803824ae1022b01d75ca81fbc3752e56fa856584912ead29cb043f`; filtered export `c909912934ffcb2516b87a96adc3f822cc6ab03e87f21339c7f42ea823206acf`.

<a id="systematic-bottleneck-outcome"></a>

## Systematic follow-up outcome and next decision

The nonlinear activation is outside the current measured operation. The evidence-led sequence is: profile the exact winner; locate copy/data-delivery cost; reject direct input after its3.035–3.250% regression; retain the packed layout; measure a copy implementation improvement of0.082–0.324%. The two primary-only screens establish no new all-five performance table, no90/95% achievement and no adoption. The13-study full-five table, earlier below80% S100 cell, all frozen gains/inputs/packages/archives/official estimates and original policy remain preserved.

Before another kernel change, reprofile the improved implementation with the same input/context placement protocol. Pick one remaining cost and state a falsifiable intervention; do not resume broad tile/unroll/prefetch sweeps without supporting evidence. If load-delivery stalls remain material, test an explicit schedule under the16-register limit while retaining each output's FMA order. A favorable primary screen must receive broader matched-shape confirmation before an all-five claim; adoption still requires full35-shape performance validation and a new100-image isolated-layer replay.95% feasibility remains unproven, and failed implementations do not establish impossibility.

[Decision ledger](../archives/project_support/docs/systematic_optimization_20261030.json), [continuation](../archives/project_support/docs/optimization_20261030_followup.txt), [preservation/resource audit](../archives/experiments/25_profile_driven_packbatch/final_preservation.json). Scoped scientific metadata preserve all earlier fields; report/slides reconciliation remains pending, submission_ready=false.

<a id="matched-copy-stall-profile"></a>

## Matched stall counters: copy gain does not establish stall reduction

30 October2026, America/Los_Angeles. **Native validated, measured and independently reviewed.** Exact frozen candidate593cbc2e… variants0/1 share one context/output and two aligned benchmark input mappings per process. Three independent processes, three rotated/reversed rounds, seven groups of cycles/instructions plus one programmable event;252 accepted>=50ms records, zero short/descheduling flags. Fresh optimized and separate sanitizer guards each24,424 calls/3,053 shapes,280 bitwise-original numerical checks/35 captures precede profiling. [Independent review](../archives/experiments/26_matched_stall_profile/independent_profile_review.json), [42 process/backing/event pairs](../archives/experiments/26_matched_stall_profile/matched_stall_pairs.csv).

| Indicator | Per-row copy | Four-row copy | Paired event-count change per call, six medians |
|---|---:|---:|---|
| Load-pending stall cycles / cycles |5.876%|6.090%|2.66–4.39% more |
| L2-pending stall cycles / cycles |4.749%|4.995%|3.28–5.83% more |
| Store-buffer stall cycles / cycles |4.006%|4.170%|3.53–4.45% more |
| Undelivered issue slots / four issue slots |0.482%|0.439%|Mixed across six pairs |
| L2 RFO misses | — | — |5.32–6.34% fewer |
| L2 demand-read misses | — | — |3.88–4.82% fewer |

Ratios are medians of six per-process/backing ratios; event-count changes pair same placements. Separate event batches are diagnostic, not replacement seven-round benchmark timings. Stalls overlap and are not exclusive/additive time fractions. The earlier0.082–0.324% whole-call gain remains observed, but a claim that it reduced pending-memory or SB stalls is rejected by this matched profile. The export helper generic one-process wording is superseded by this independent verification of three distinct PIDs; original export bytes remain preserved.

Memory/store indicators support one targeted output-store experiment: full-line streaming stores for the main M6 output, same input copy/FMA schedule, unchanged252+4 cleanup, with SFENCE inside every call and cached fallback for insufficient output alignment. Frontend remains monitored, but its<0.5% slot indicator does not currently justify another unroll sweep. Intel documents SB as excluding synchronization draining, so a lower SB count could merely move cost into the fence; only improved fenced whole-call cycles would advance the candidate. [Intel Broadwell event definitions](https://perfmon-events.intel.com/platforms/broadwellx/core-events/core/). This is an interpretation guiding a falsifiable test, not an attribution of all pending-memory stalls to output ownership.

<a id="stall-targeted-output-store"></a>

## Stall-directed streaming output: small whole-call gain, consistent90% still pending

30 October2026, America/Los_Angeles. **Implemented, native validated, measured and independently verified.** Primary-only attempt `stall-store-v1-run-20261031T034414Z-3747871-8aff6a3f`, candidate `bd709f01c095dcdbab8bb42685f02139d1d419d0cbaeb23acdcfda839ef772fd`, variant1. Both variants retain four-row input copy, M6×16/U4/fullC/panel64/stride80/252+4. Streaming main output requires64B alignment with cached fallback; the four-channel cleanup remains cached, and SFENCE is inside each public call. Every variant copies409,600 valid input bytes/call; arithmetic order and fixed storage remain unchanged. Downstream cold-output-read cost remains outside the operator boundary.

| Remeasured implementation | Six aligned peak range |
|---|---:|
| Same-library cached output |89.405–89.551%|
| Streaming output including fence |**89.877–90.026%**|
| Exact frozen previous candidate593cbc2e… variant1 |89.003–89.200%|

Streaming output reduces cycles0.364–0.648% versus the paired cached version across all six aligned process/backing medians; versus exact frozen current control0.788–1.057%, with distinct binary/context effects included. Two of six streaming medians reach90%; four remain below. Thus consistent90% and95% remain unmet. From its worst median a calculated further0.1364% cycle reduction reaches90%, and5.3924% reaches95%; these budgets are not predictions or impossibility bounds. No new all-five timing claim or policy adoption.

Fresh native optimized and separate Clang ASan/UBSan guards each pass24,432 calls/3,053 shapes, including shifted primary outputs for cached fallback. All280 numerical checks/35 captures pass before timing; outputs explicitly64B aligned to exercise streaming, bias/no-bias and changed inputs bitwise match original. All693 timing batches/243 output checks pass under the recorded three-process/two-aligned-backing/+16/7-round/anchors/min50ms protocol. Five independent CSVs byte-identical. [Verification](../archives/experiments/27_stall_targeted_store/stall-store-v1-summary-export-20261031T034749Z/verification.json), [six-median synthesis](../archives/experiments/27_stall_targeted_store/matched_primary_synthesis.json), [paired controls](../archives/experiments/27_stall_targeted_store/paired_store_result.json).

ECE-produced inspection confirms12 static non-temporal vector stores and one fence in p5_unroll_1, zero in the cached entry. Main U4 reduction has48 vector FMAs,16 physical YMM names, no vector-stack references or memory-operand FMAs. This is static code evidence, not a cycle attribution. Native raw/archive107-file equality is verified on ECE;108 returned hashes and37 source files independently verified. Native archive SHA256 `ca322571ba3de34064c03c7f2c3def5d8718c60764e02bd327284d67a5bdfb9e`, filtered export `3564a824aa3b384daf0b716e9b83fdb99a48983649d40b0bd45876e35dd2e7c3`. Raw assembly remains ECE-only. A separate three-process same-context counter profile follows to test whether the observed gain accompanies reduced pending-memory/SB events; no such mechanism is assumed from timing alone.

<a id="matched-store-stall-profile"></a>

## Matched counter evidence: pending-memory and store-buffer events fall

30 October2026, America/Los_Angeles. **Native validated/profiled and independently verified.** Run `matched-stall-profile-v2-run-20261031T034757Z-3750883`, same exact cached/streaming librarybd709f01…, both sharing context/output and two aligned benchmark backings per process. Fresh guard/sanitizer gates each24,432 calls/3,053 shapes,280 bitwise-original checks/35 captures, then252 accepted diagnostic records across three distinct processes and three rotated/reversed rounds. Zero short/descheduling flags; all12 quiet windows pass, all groups>=99% running. [Independent review](../archives/experiments/28_store_stall_profile/independent_profile_review.json), [42 paired event medians](../archives/experiments/28_store_stall_profile/matched_stall_pairs.csv).

| Counter | Cached events/call, median of six | Streaming events/call, median of six | Reduction across six paired medians |
|---|---:|---:|---:|
| Load-pending stall cycles |109,655|99,932|**8.19–11.73%**|
| Store-buffer stall cycles |77,245|74,905|**2.38–3.35%**|
| L2-pending stall cycles |89,923|83,360|6.48–7.92%|
| L2 ownership/RFO misses |8,741|2,433|**71.03–73.70%**|
| L2 demand-read misses |8,399|8,027|4.33–5.53%|
| Retired L1-load misses |9,541|9,177|3.44–4.10%|

Load-pending cycles/cycles fall5.990→5.497%, SB4.217→4.099%, L2-pending4.908→4.583%. Frontend undelivered issue slots remain0.421→0.417% of four slots; its event-count effect is mixed, from17.31% more to13.24% fewer. No consistent frontend reduction is claimed. Median-of-six displayed absolute counts need not reproduce endpoints of six paired reductions.

The separately verified0.364–0.648% fenced full-call cycle gain accompanies reduced ownership and pending-memory/SB events, supporting this implementation's advancement. These are overlapping indicators from separate diagnostic groups, not independent saved-time buckets or proof of one unique causal chain. SB excludes synchronization draining; the public-call timing includes the fence. All48 returned hashes/46 ECE raw/native pairs verified; native archiveSHA070ad01d9e317173dd82519e36a8a59e165868530d75f7c49ee05dd0c9b5f9e0 remains ECE, filtered returnSHA97481df0e0b035dde2d9c6d4ee0236ea312b64347707874efa54b63fac31d541. Original export helper's generic one-process label is explicitly superseded by the independent three-PID check; bytes retained.

Residual load-pending~5.5% cycles supports one next experiment: earlier input-vector delivery inside the existing U4 block while holding streaming stores/copy/FMA order fixed. The calculated logical register budget is16 vectors (12 accumulators, two current inputs, one future input and one broadcast), versus the actual current16 physical register names/no vector-stack references. This tight budget can introduce moves/spills; success is unproven. The prototype is a within-block lookahead, not a complete cross-iteration modulo pipeline. No larger unroll or broad tile sweep is justified by the small frontend indicator.

<a id="load-lookahead-v1"></a>

## Within-U4 load lookahead: first prototype rejected

30 October2026 PDT. **Native validated, measured and independently verified.** Run `primary-load-ahead-v1-run-20261031T035122Z-3753363-b200f299`, libraryf139ef983e97823c1013d0ce8271f078ca61404c1ff65ad5f8ad1bef245d4a02. Both variants retain streaming+fence/four-row copy/M6/U4/fullC/252+4. Variant1 moves a future first input vector before the last three output-channel pairs within each U4 block, with ECE-generated empty register dependencies. Logical register budget16, ascending FMA order unchanged, no speculative cross-block reads.

The lookahead version reaches89.195–89.406% and takes0.741–0.887% **more** full-call cycles than paired stream_control89.875–90.068% across all six aligned medians. Reject this implementation. Exact frozen streaming librarybd709f01…variant1 remeasures89.747–90.254%; the same-library control's comparison to it is mixed (-0.273 to+0.198% cycle reduction), so the control is not a new retained winner. These ranges are not pooled with the prior screen. Consistent90/95 remain unmet.

ECE-produced inspection shows the control's main U4 loop48 FMAs/85 instructions/16YMM/no vector-stack references/no memory FMAs. The lookahead loop uses16YMM with no vector-stack references, but introduces6 memory-operand FMAs; aligned/cached-fallback code versions have83/86 instructions. Same logical source loads do not guarantee same physical load work. This compiler outcome is a plausible extra cost, not unique hardware attribution. All generated moves/reloads remain charged.

Fresh optimized/sanitizer gates each24,432 calls/3,053 shapes and280 bitwise-original checks/35 captures precede timing;693 batches/243 checks pass, five independent CSVs identical. [Verification](../archives/experiments/29_load_ahead/primary-load-ahead-v1-summary-export-20261031T035438Z/verification.json), [paired result](../archives/experiments/29_load_ahead/paired_lookahead_result.json), [synthesis](../archives/experiments/29_load_ahead/matched_primary_synthesis.json). All107 ECE raw/archive pairs/108 return hashes/37 source files verified. Native archiveSHA83f7ff452427d067bff4febe7f468efe8fd50737fbbd70ab782cc041a20232db, filtered returnSHA54cd48c0aa57cdb167a31bbb5ab20d2db7ba61e2169ad88a295ad28307100a59. Initial local preparation NumPy errors retained; bundledPython passes27 plus explicit ECE generation deferral. No local target/assembly execution or inspection.

One corrective prototype forces current inputs into registers using ECE-generated identity constraints, testing the intended same-load schedule. The actual load forms/moves/spills and outcome remain unproven until native inspection/timing; no success is inferred from register budgeting. Full-five confirmation will follow for the best retained exact candidate, with no additional kernel sweep.

<a id="stall-directed-cycle-budgets"></a>

## Calculated remaining cycle budgets and their limits

The verified streaming-output screen's worst aligned median is1,822,930.64 user core-cycles for52,428,800 useful FP32 FLOPs. With the preserved32-FLOP/core-cycle denominator,90% permits1,820,444.44 cycles (a further2,486.20 cycles/0.1364% reduction);95% permits1,724,631.58 (98,299.07 cycles/5.3924% reduction). The arithmetic ideal is1,638,400 cycles; the95% budget leaves86,231.58 cycles above that ideal for every remaining cost combined. This difference is a calculated budget, not a measured exclusive overhead category or a proven lower bound. [Reproducible calculations](../archives/experiments/27_stall_targeted_store/calculated_cycle_budgets.json).

Every call still reads/copies409,600 valid input bytes, writes its scratch data and409,600 output bytes, executes all ordered FMAs and pays streaming-store synchronization plus loop/cleanup/dispatch work. Fixed coefficient preparation is reported separately under the existing policy. Memory-pending/SB counters overlap; one cannot subtract their fractions or sampled copy percentages to predict95%. The reduced stalls and small whole-call gain are established; a schedule that hides the remaining costs enough to reach95% is unproven. Unsuccessful schedules do not establish general impossibility. Full-five confirmation must retain the exact earlier shape controls and any new below80% cells, without pooling favorable medians from different runs.

Detailed [ECE load-form classification](../archives/experiments/29_load_ahead/ECE_load_form_summary.json) verifies control8 explicit loads+1 register move/U4, versus V1 lookahead7 explicit loads+6 memory FMAs in the aligned version (8 explicit+2 register moves+6 memory FMAs in fallback). Corrective V2 removes memory FMAs but currently emits10 explicit loads+4 register moves/U4, versus control8+1. The earlier aggregate14 versus9 vmovaps count therefore includes two extra loads and three extra register moves, not five register moves. All actual emitted work is charged; static counts do not uniquely determine cycles.

<a id="load-lookahead-v2"></a>

## Corrective register constraint: mixed timing; unchanged streaming control crosses90% in this screen

30 October2026 PDT. **Native validated, measured and independently verified.** Run `primary-load-ahead-v2-run-20261031T035552Z-3756501-23ab15ec`, libraryafb63a4266fb8ca13b23320bf3ed6be598e33f598050a7ba445638de8176096e. V2 forces both current input vectors into registers before arithmetic and across the within-U4 lookahead dependency, retaining streaming+fence/four-row copy/M6/fullC/252+4 and ordered FMA.

Corrected lookahead reaches89.901–90.311%; its paired cycle change ranges from0.168% worse to0.247% better. This is not a consistent improvement; do not retain the lookahead optimization. Its ECE main loop has90 instructions,10 explicit vector loads+4 register moves,48 register FMAs,16YMM/no vector-stack refs. Control has85 instructions,8 loads+1 move. Removing memory FMAs alone does not ensure fewer loads or a faster public call. [ECE-derived counts](../archives/experiments/30_load_ahead_registers/ECE_load_form_summary.json) match the verified frozen disassembly hash; no raw assembly exported/inspected locally.

The unchanged streaming algorithm in this new library's variant0 reaches **90.0166–90.2168% across all six aligned process/backing medians**. Thus the90% criterion is achieved in this primary-only screen. This is not a gain attributable to lookahead. Exact prior streamingbd709f01…variant1 remeasures89.855–90.687%, and comparison with it is mixed; distinct code/context placement remains material. Earlier near90% screens and below90% cells are preserved, so stable90% across runs is not established.95% remains unmet, and this primary-only screen makes no all-five claim. [Synthesis](../archives/experiments/30_load_ahead_registers/matched_primary_synthesis.json), [paired result](../archives/experiments/30_load_ahead_registers/paired_lookahead_result.json).

Fresh optimized/sanitizer guards each24,432 calls/3,053 shapes and280 bitwise-original checks/35 captures precede timing. All693 batches/243 output checks pass;0 short/0 descheduling flags, minCPU/elapsed0.996929. Five independent CSVs byte-identical. [Verification](../archives/experiments/30_load_ahead_registers/primary-load-ahead-v2-summary-export-20261031T035910Z/verification.json) checks108 returned hashes/37 source files/107 ECE raw/archive pairs. Native archiveSHA6300c46bb360489f13261fb877e056d4de17129b870bba21fd83360c77902bad, filtered returnSHAfeb3fa707a6ccdc26f04c800aa59d6138742c8933f1eb2a6a6111e50cb3bc65f. Both negative/mixed prototypes remain preserved. No policy adoption or new universal hardware claim.

An exact-frozen-binary five-shape confirmation now reuses this library/optimized and sanitizer guards byte-for-byte, with fresh native gates. It includes the earlier exact streaming binary as an explicitly named control and preserves latest C192/C512 compact, C80 layout and S100u4_prefetch controls. No new kernel code is introduced. Only that completed, independently reviewed frame can establish its all-five result.

The output-store intervention changes252×400×4=403,200 valid main-output bytes, or6,300 full64B lines/call, with6,400 cleanup bytes cached. The matched counter medians differ by6,308.57 RFO misses/call. This close correspondence is consistent with changed main-output ownership traffic; it is an inference, not an address-level attribution or additive explanation of all saved cycles. [Calculation](../archives/experiments/28_store_stall_profile/output_ownership_consistency.json).

<a id="stall-five-shape-confirmation"></a>

## Exact-frozen confirmation: primary90% and all five80% achieved in this measured frame

30 October2026, America/Los_Angeles. **Native validated, measured and independently verified.** Run `stall-confirm-v1-run-20261031T040046Z-3759827-042c33b2`. Three independent processes, two aligned backings per shape plus separate input+16 reference, seven rotated/reversed rounds and original anchors. Each range below covers all six aligned process/backing medians from this one complete study; no favorable medians are pooled from other runs.

|C/S/O|Six aligned peak range|Descriptive retained implementation|
|---|---:|---|
|256/400/256|90.026–90.123%|Earlier exact streaming-output candidatebd709f01…variant1|
|192/1600/64|82.642–83.944%|Exact compact-block candidatevariant3|
|512/400/256|85.279–85.693%|Exact compact-block candidatevariant3|
|80/400/80|82.590–83.490%|Exact six-channel-layout candidatevariant3|
|384/100/256|80.641–81.781%|Unchanged S100 algorithm, afb63a42…stream_controlvariant0|

**Primary90% and all five>80% meet the recorded six-median criteria in this confirmation.95% remains unmet.** The primary winner is the earlier frozen NT-output librarybd709f01c095dcdbab8bb42685f02139d1d419d0cbaeb23acdcfda839ef772fd, variant1, explicitly measured as `frozen_store_previous`; it does not depend on either lookahead change. Legacy internal context-family key`tile` is a protocol slot alias, not a claim that it is the old tile-followup library. The other latest shape controls remain exact binaries; S100's selected code uses the existing four-position vector tail. Changes in absolute ranges across studies retain the known placement/repeatability limits. Earlier primary below90% and S10079.81–81.30% cells are preserved; this is not a universal repeatability or new policy claim.

The confirmation's candidate libraryafb63a42…, optimized/sanitizer libraries and both guard executables are byte-identical to the prior screen, with seven core source files identical. No new kernel was compiled or edited for this confirmation. Fresh native optimized and separate ClangASan/UBSan guards each pass24,432 calls/3,053 shapes; all280 numerical checks/35 captures are bitwise original and pass FP64 checks before timing. All3,465 accepted timing batches/1,215 output checks pass;0 short/0 descheduling flags, minCPU/elapsed0.996034. Five independently recomputed CSVs are byte-identical. [Verification](../archives/experiments/31_stall_five_shape_confirmation/stall-confirm-v1-summary-export-20261031T040807Z/verification.json), [synthesis](../archives/experiments/31_stall_five_shape_confirmation/matched_five_shape_synthesis.json), [frozen-binary/control review](../archives/experiments/31_stall_five_shape_confirmation/frozen_binary_confirmation_verification.json).

The cloned native analyzer retains a static primary-only sentence in summary.goal_policy; actual run_config specifies five shapes and the CSV case sets,3,465 batches and1,215 checks verify this scope. [Scope addendum](../archives/experiments/31_stall_five_shape_confirmation/scope_addendum.json) corrects descriptive text without altering any frozen source, returned CSV, raw record or archive. Native119-file raw/archive equality verified onECE;120 returned hashes/37 source files independently verified. Native archiveSHAbfcd3dde3a88f9c38629777bd93481e5f67964cbc347f9c8d945752f28429224; full collectionSHAf53d5dc862286b210b095f25b5e25dc189d404030c655383341137419909b4e2; filtered returnSHA3192930e7c75241d906ae98b47caf01f6647ff0c1bdf1104c4984098943ef312. Assembly/target execution stayECE-only; no raw instructions inspected locally.

95% would require1,724,631.58 cycles at the preserved32-FLOP/core-cycle denominator. The current primary medians span1,817,953.14–1,819,922.14 cycles: a calculated additional5.1333% reduction from the lowest median, or5.2360% from the worst to bring all six to95%. The budget is86,231.58 cycles above the arithmetic FMA ideal for every remaining cost combined. [Exact calculations](../archives/experiments/31_stall_five_shape_confirmation/calculated_cycle_budgets.json). Input409,600 valid bytes/call still copied; scratch/output traffic, coefficient delivery, ordered-FMA scheduling, cleanup/dispatch and per-call fence all remain charged. Overlapping stall counters cannot be subtracted as exclusive time, and the failed lookahead implementations do not prove95% impossible.

The supported optimization is streaming output: paired same-context counters show8.19–11.73% fewer pending-load events/call,2.38–3.35% fewer SB events and71.03–73.70% fewer RFO misses, alongside separately verified0.364–0.648% whole-call cycle gain. Frontend remains~0.42% issue slots with mixed effects. Next useful95% work is precise load-latency/address attribution onECE to separate input/coefficients/other data before another working-set or schedule change; that mechanism and any ensuing speedup are untested. No blind parameter sweep, uncharged conversion or changed FMA order.

All13 previous full-five study records and their prior displayed frame remain preserved; this frozen-binary confirmation is a separate14th complete frame, with its engineering counts separate from the13 compiled-kernel studies. No full35-shape performance campaign,100-image new-policy replay, policy adoption or submission occurred. Original official estimates and policy remain unchanged; formal LaTeX/slides reconciliation and rehearsal remain pending, submission_ready=false.

<a id="winner-load-attribution"></a>

## Precise-load profile of the exact 90% winner

30 October 2026, America/Los_Angeles. **Native checked, profiled and independently verified.** The exact frozen primary library `bd709f01…`, variant 1, was profiled without a kernel change. Three independent processes each used one shared context/output and two aligned input backings. ECE decoded sampled instruction locations, effective data addresses, reported latency and cache/TLB source into derived role records; raw traces and assembly remain on ECE. The context observer used the same class definition/compiler ABI, checked full owned/packed-weight bytes, and never called a target entry. Fresh optimized and separate ASan/UBSan guards each passed 24,432 calls, followed by 280 numerical checks on all 35 captures before profiling.

The successful run `winner-load-profile-v3-run-20261031T054413Z-3813051` contains 44,807 samples in 18 passes. The actual raw-event latency thresholds were checked as 4, 30 and 128, with periods 8192, 1024 and 128 respectively. At the >30 threshold, original-input copy loads account for **46.46–54.02% of kernel samples** and **59.86–66.75% of their latency weights**, across six placements. Their conditional median reported latency is 77–81.5 cycles and p90 is 110–115. At >128, **96.58–100% of kernel samples** belong to that original-input copy, primarily the 64-position helper. The low-threshold population instead mostly samples packed-weight/input loads with reported latency around 7–8 cycles. Long copy responses often report LFB/L3 and TLB hits; this does not establish a DRAM bottleneck.

These are randomly selected, threshold-conditioned load populations. Their fractions are not fractions of CPU time, exact miss rates, or exclusive uncovered stall cycles. Different thresholds/periods must not be subtracted. Sampling enabled/running fractions were not recorded; one hardware event was used per pass. An independent ECE raw-record audit finds **zero lost or throttled samples**, with all 44,807 records matching the derived counts. [Independent review](../archives/experiments/32_winner_load_attribution/independent_load_profile_review.json), [loss audit](../archives/experiments/32_winner_load_attribution/ECE_sampling_loss_audit.json).

Both earlier failed attempts remain: v1 exceeded the perf memory-lock limit; v2 rejected an intentional perf stop and revealed an alias/configuration issue. V3 uses a smaller ring, explicit raw terms and checks the effective threshold. The failed auxiliary loss-audit text decoder is also retained, with a separate corrected byte decoder. No failed output is silently reused as the successful profile.

<a id="copy-source-prefetch-followup"></a>

## Profile-directed source prefetch: fewer stalls, mixed whole-call timing

30 October 2026. **Implemented, native validated, measured and independently verified.** Experiment 33 adds bounded T0 prefetch of four original-input rows, 16 rows ahead, while retaining M6×16/U4/fullC/panel64/stride80/252+4, four-row copying and streaming output with a per-call fence. All **6,000 prefetch hints and 409,600 valid input-copy bytes per call** are charged. The guard excludes out-of-range future rows; ordered FMA and FP32 precision are unchanged. Variant 0 is the same-library no-prefetch control; variant 1 adds prefetch. Exact earlier primary and other-shape controls remain in the full five-shape comparison.

Run `copy-prefetch-v1-run-20261031T055437Z-3816933-d1e61e97`, library `f06d0752…`, passes 24,432-call optimized and sanitizer gates **each**, 280 captured numerical checks, then all 3,465 accepted timing batches / 1,215 output checks. There are no short/descheduling flags; all five independently recomputed CSVs match byte-for-byte. The original three-process, two-aligned-backing, separate +16 reference, seven-round, anchor and minimum-duration protocol is retained. An inherited primary-only descriptive sentence is corrected in a separate scope addendum; the actual five case sets and counts are verified without rewriting frozen data.

Prefetch reaches **89.895–90.139%** on primary. Its paired cycle change ranges from **0.065% slower to 0.178% faster** than the same-library no-prefetch control, and **0.244% slower to 0.022% faster** than the exact frozen 90% winner. This is mixed, so prefetch is **not retained as an improvement**. The descriptive per-shape maximin choices in this frame are:

| C/S/O | Six aligned peak range | Selection |
|---|---:|---|
| 256/400/256 | 89.899–90.241% | Exact earlier streaming winner, `bd709f01…` #1 |
| 192/1600/64 | 83.540–84.065% | Exact compact #3 |
| 512/400/256 | 85.454–85.746% | Exact compact #3 |
| 80/400/80 | 82.390–83.360% | Exact layout #3 |
| 384/100/256 | 82.013–82.148% | New-library unchanged no-prefetch algorithm, `f06d0752…` #0 |

All five exceed 80% in this one frame; primary does not meet 90% in every cell. Step 61's separate 90.026–90.123% observation remains achieved and frozen. The new below-90 control cell limits a cross-run stability claim; results are not pooled. [Native/independent verification](../archives/experiments/33_profile_driven_copy_prefetch/copy-prefetch-v1-summary-export-20261031T060418Z/verification.json), [five-shape synthesis](../archives/experiments/33_profile_driven_copy_prefetch/matched_five_shape_synthesis.json), [primary pairs](../archives/experiments/33_profile_driven_copy_prefetch/primary_prefetch_pair.json), [scope addendum](../archives/experiments/33_profile_driven_copy_prefetch/scope_addendum.json).

<a id="matched-copy-prefetch-costs"></a>

## Reprofiled prefetch: instruction and long-latency tradeoffs

Experiment 34 reuses both exact `f06d0752…` variants under separate, serialized, freshly gated counter and precise-load studies. The counter study has 252 records from three processes, two aligned inputs, three rounds and seven small counter groups. Compared with no prefetch, pending-load events per completed call fall **31.82–34.86%**, L1 load misses **47.37–48.86%**, and store-buffer events **5.37–7.35%**. However, RFO misses rise **12.86–15.32%** and instructions rise by **18,554–18,598 per call (0.314–0.315%)**. L2 demand-read misses and frontend effects are mixed; frontend remains approximately 0.41% of issue slots. These overlapping event counts cannot be added or directly translated into saved time. [Counter review](../archives/experiments/34_copy_prefetch_followup/matched-stall-profile-v3-summary-export-20261031T060826Z/independent_profile_review.json), [instruction comparison](../archives/experiments/34_copy_prefetch_followup/instruction_cost_comparison.json).

The paired precise-load study records 9,198 samples in 24 passes, with the same explicit >30/>128 thresholds and periods on each variant. At >30, original-copy sample density per completed call falls **65.64–73.10%**. At >128, it instead rises **51.44–66.72%**, and latency-weight density rises **91.95–116.26%**. Thus improving the moderate-latency population does not remove the longest-latency tail. Other role densities do not establish a consistent packed-weight/input eviction mechanism. These densities compare identically configured sampling populations; they are not exact load-miss rates or exclusive stall time. ECE independently confirms zero loss/throttling and all derived/raw sample counts. [Paired load review](../archives/experiments/34_copy_prefetch_followup/independent_paired_load_review.json), [loss audit](../archives/experiments/34_copy_prefetch_followup/ECE_sampling_loss_audit.json), [role-density tradeoff](../archives/experiments/34_copy_prefetch_followup/role_density_tradeoff.json).

ECE inspection reports the unchanged compute loops as 85 instructions / 48 FMAs, 16 YMM, no vector-stack references or memory-operand FMAs. Copy helpers use 8 YMM without stack references. Prefetch changes the spatial copy-loop compilation, including extra loop/address work; static instruction counts alone do not measure dynamic cost. A separate experiment explicitly unrolls those spatial chunks, keeping the same hint targets/order and arithmetic, to test whether that instruction cost can be reduced. No gain or 95% result is inferred before complete matched timing. [Derived copy inspection](../archives/experiments/33_profile_driven_copy_prefetch/ECE_copy_inspection.json).

<a id="copy-spatial-unroll-outcome"></a>

## Corrective spatial-copy unroll: verified full-cost outcome

30 October 2026, America/Los_Angeles. **Implemented, native checked, measured and independently verified.**
Run `copy-prefetch-v2-run-20261031T061439Z-3823187-d12f63c0`, candidate library SHA256 `b9a7616de8ce34c3f164e570e3bd0683192a5775da962c9d35e8e4d7ce6eba04`. Both variants keep the same
6,000 bounded PF16 hints, source/destination order, 409,600 valid copied input bytes, streaming output/fence
and ordered FP32 FMA. Variant1 explicitly emits the spatial chunks and hoists their common bounds condition;
variant0 retains the previous loop. Exact prior streaming primary, previous prefetch and latest other-shape
controls remain. GCC8.5/original flags and all recurring costs are preserved.

Unrolled primary reaches **89.815–90.080%**. Its paired full-call cycle changes are:

- Against same-library loop control: **0.129% slower to 0.030% faster**.
- Against exact prior prefetch: **0.455% slower to 0.180% faster**.
- Against exact retained streaming winner: **0.346% slower to 0.072% faster**.

**Decision: no consistent gain over all exact controls; do not retain the unroll change.** These are six paired process/backing medians, not a confidence interval or a cross-run pool.
ECE inspection finds 8YMM/no scalar or vector-stack references in each copy helper. Explicit Width64 code is
158 static instructions versus64 in the loop helper; static code size and source unrolling do not establish
dynamic instruction savings or cycle benefit. Compute remains 85 instructions/48FMAs,16YMM/no vector-stack
references or memory-operand FMAs. No new counter improvement is inferred for the unrolled implementation.

| C/S/O | Selected six aligned peak range | Descriptive maximin selection |
|---|---:|---|
| 256/400/256 | 89.921–90.077% | `prefetch_loop_control` |
| 192/1600/64 | 83.601–84.010% | `frozen_compact_best` |
| 512/400/256 | 84.783–85.339% | `frozen_compact_best` |
| 80/400/80 | 82.985–83.788% | `frozen_layout_best` |
| 384/100/256 | 80.357–82.112% | `frozen_store_previous` |

In this one frame: primary90 **unmet**, primary95 **unmet**,
all five>80 **met**. The separate Step61 primary90.026–90.123%
observation remains frozen and achieved in its scope; earlier and new below-target cells remain. There is no
universal repeatability, new-policy adoption, full35 performance campaign or100-image replay claim.

The exact retained primary `bd709f01…` remeasures89.838–90.273% here, including below90 cells. The loop
control's descriptive maximin selection is not a promotion of software prefetch or a replacement for the
earlier retained binary. Absolute placement/run variation remains part of the evidence.

Fresh optimized and separate ClangASan/UBSan guards each pass24,432 calls/3,053 shapes, then280 numerical
checks/35captures (bitwise original and FP64) before3,465accepted batches/1,215output checks. Three independent
processes/two aligned backings plus separate+16 reference, seven rotated/reversed rounds, original anchors,
75ms calibration and minimum50ms batches are unchanged. All five independently recomputed CSVs match;
0 short attempts and0 descheduling flags retained;
minimum threadCPU/elapsed0.996412. Every failure/sample is preserved.
Source/register-constraint generation, native execution and assembly inspection stayECE-only; only filtered
records/derived inspection counts are reviewed locally.

[Independent verification](../archives/experiments/35_copy_prefetch_spatial_unroll/copy-prefetch-v2-summary-export-20261031T062358Z/verification.json),
[primary pairs](../archives/experiments/35_copy_prefetch_spatial_unroll/primary_unroll_pair.json),
[five-shape synthesis](../archives/experiments/35_copy_prefetch_spatial_unroll/matched_five_shape_synthesis.json),
[ECE copy inspection](../archives/experiments/35_copy_prefetch_spatial_unroll/ECE_copy_inspection.json).

95% still permits only1,724,631.58cycles,86,231.58 above the arithmetic FMA ideal. From this selected frame,
the calculated necessary cycle cuts are5.1817% from the lowest
median and5.3460% from the worst. Input copying, packed-data/
coefficient delivery, FMA scheduling, setup/cleanup, output traffic and fence all compete for this budget.
The precise profile identifies long original-copy loads, while the controlled prefetch trial demonstrates
that fewer pending-load events can coexist with extra instructions/ownership traffic and a worse long tail.
No exclusive cost decomposition or demonstrated95% implementation exists. Other delivery/traversal or
overlap designs remain untested possibilities, requiring charged conversions, ordered FMA and the same
native protocol. These unsuccessful trials do not prove impossibility.
[Calculated budgets](../archives/experiments/35_copy_prefetch_spatial_unroll/calculated_cycle_budgets.json).

There are16 separately recorded complete full-five frames: the prior13 compiled studies, one frozen-binary
confirmation and two new copy studies. Engineering coverage is separate from performance comparisons;
counter/PEBS studies are not counted as full-five timing frames. Official estimates/original policy/frozen
archives remain unchanged. Formal LaTeX/slides reconciliation and rehearsal remain pending; submission_ready=false.

<a id="lean-copy-compute-overlap"></a>

## Lean panel/lifetime proofs and one native copy/compute overlap trial

**30 October 2026, America/Los_Angeles — model proved; C++ implemented, natively validated, measured and independently analyzed.** The overlapping schedule is correct within the tested coverage but **0.171–0.572% slower than the exact frozen winner** across all six aligned process/backing medians. Reject this schedule as an improvement and retain the original baseline. It does not reach 95%.

[PanelCopy.lean](../archives/project_support/proofs/panel_copy_overlap/PanelCopy.lean) contains **23 checked theorems**, using pinned Lean 4.19.0 and Std only. The ten printed theorem roots depend solely on standard `propext`, `Classical.choice` and `Quot.sound`; there are no proof placeholders, native-decide shortcuts or warnings. The [ECE proof receipt](../archives/experiments/36_lean_copy_compute_overlap/lean-overlap-proof-check-20261031T064107Z-3221d436/receipt.json) records source, toolchain and transcript hashes. The proofs establish exact panel values, source/allocation bounds, vector coverage and alignment, distinct flat scratch addresses, preservation of the current panel during every producer prefix, readiness before reuse, the final-panel no-copy guard, and ordered reduction equivalence for any deterministic FMA operation. These are model proofs. The [manual C++ correspondence](../archives/project_support/proofs/panel_copy_overlap/cpp_correspondence.json) and native gates are separate evidence; compiler/ISA correctness and performance are not proved.

The schedule preserves M6/U4/fullC/panel64/stride80, the 252+4 output split and each output's ascending FP32 FMA sequence. It primes panel 0, then copies four rows of the next panel into the other buffer after each main microkernel until 64 pieces are ready. Each full panel has 168 main calls and four unchanged channel-tail calls. The final 16-position panel performs no next-panel copy. Both same-library variants retain **163,904 scratch bytes versus 98,368 in the frozen baseline**, an extra 64 KiB. All 409,600 valid input-copy bytes, helper/branch/address work, cleanup, output traffic and per-call SFENCE remain timed. There is no recurring allocation or software prefetch. Software interleaving alone does not establish useful hardware overlap.

Run `lean-overlap-v2-run-20261031T064427Z-3832376-1f435846`, library SHA256 `f2129c1238bd7b08365cf551b633df4bf2abe08245643fd14f9cbca8c6a9e15e`, variant 1 reaches **89.061–89.728% of peak**:

- Versus the same-context full-panel-copy control: **1.087% slower to 0.099% faster**, a mixed result.
- Versus exact retained baseline `bd709f01…` variant 1: **0.171–0.572% slower**, a regression in every paired median.

ECE inspection reports 87 instructions / 48 FMAs / 16 YMM in the overlap U4 bodies, versus 85 instructions / 48 FMAs / 16 YMM in the control. Neither main-loop class has vector-stack references or memory-operand FMAs. Copy helpers use eight YMM without vector-stack references. These static counts do not identify the dynamic cause of the regression.

Fresh optimized and separate Clang ASan/UBSan guards each pass **24,432 calls across 3,053 shapes**. All **280 numerical checks on 35 captures** pass, including bitwise-original and FP64 comparisons, before **3,465 accepted batches and 1,215 output checks**. The same three-process/two-aligned-backing/+16-reference/seven-round/anchor protocol, 75 ms calibration and minimum 50 ms batches are retained. Five independently recomputed CSVs are byte-identical. There are zero short attempts and zero descheduling flags; minimum thread CPU/elapsed is 0.995742. All samples and failures remain preserved.

| C/S/O | Selected six aligned peak range | Descriptive selection in this frame |
|---|---:|---|
| 256/400/256 | 90.133–90.370% | `frozen_prefetch_previous` |
| 192/1600/64 | 83.279–83.911% | `frozen_compact_best` |
| 512/400/256 | 84.623–85.141% | `frozen_compact_best` |
| 80/400/80 | 82.705–83.522% | `frozen_layout_best` |
| 384/100/256 | 80.356–80.644% | `frozen_store_previous` |

The descriptive selected frame meets primary 90% and all five >80%, while 95% remains unmet. Its primary selection is a remeasured earlier prefetch control, not the overlap candidate. This observation does not replace the earlier mixed paired-prefetch result or promote that control into the retained policy. Step 61's separate 90.026–90.123% result and all earlier below-target cells remain; no cross-run stability is claimed. There are now 17 complete full-five frames, kept separate.

The first native attempt stops before timing on an inherited single-buffer workspace assertion (guard return 6). V2 corrects that assertion; candidate sources, generators and optimized candidate binaries are byte-identical across V1/V2. A draft hash check also rejects a changed Lean documentation comment; canonical checked bytes are restored before freezing. Default local Python lacks NumPy, so pure preparation checks are rerun successfully in the existing NumPy environment. All drafts and failure records remain. Lean checking, native execution and assembly inspection occurred on ECE; only filtered records and derived counts were reviewed locally.

[Independent verification](../archives/experiments/36_lean_copy_compute_overlap/lean-overlap-v2-summary-export-20261031T065257Z/verification.json), [primary pairs](../archives/experiments/36_lean_copy_compute_overlap/primary_overlap_pair.json), [five-shape synthesis](../archives/experiments/36_lean_copy_compute_overlap/matched_five_shape_synthesis.json), [ECE inspection](../archives/experiments/36_lean_copy_compute_overlap/ECE_copy_store_inspection.json), [outcome](../archives/experiments/36_lean_copy_compute_overlap/outcome.json).

The exact baseline, official policy/estimates and earlier frozen evidence remain unchanged. No adoption, full-35 performance campaign or new-policy 100-image replay is recorded. Formal LaTeX/slides reconciliation, rehearsal and submission remain pending. This trial does not establish 95% feasibility or prove other schedules impossible.

<a id="overlap-regression-profile"></a>

## Exact rejected-overlap profile: selected stall relief does not make the call faster

**31 October 2026, America/Los_Angeles — measured and independently verified before editing the next kernel.** Exact overlap f2129c12… variants0/1 share enlarged context/output/two aligned benchmark backings in each of three processes. Exact retained bd709f01… variant1 uses a separate context/library and independently verified coefficient bytes, ranges and ELF mapping. Both overlap scratch slots, original inputs, packed weights and copy/compute phases are classified explicitly.

Fresh optimized/Clang ASan/UBSan guards each pass24432 calls/3053 shapes, plus280 numerics/35 captures before each diagnostic. All378 counter batches verify effective raw event encodings and >=99% scheduling; seven separate small groups contain cycles/instructions/oneevent,75ms calibration/min50ms batches. No short/descheduling records. All36 PEBS passes and19001 samples verify actual event0xcd/umask1,config1 thresholds30/128,period1024/128,precision2,user-only attributes, acknowledged capture boundaries, and zero loss/throttling. ECE verifies native/raw archive equality; independent return-hash and aggregate checks pass. Raw instructions/traces remain ECE.

Overlap executes about141759 additional instructions/call, **2.40% more than its same-context control**, and has **14.43–15.89% more retired L1-load-miss events/call**. SB events fall80.52–81.03%, load-pending4.51–10.06%,L2-pending11.13–14.25%,RFO misses23.68–28.68%. Frontend undelivered events increase but remain a small issue-slot fraction; L2 demand-read misses are mixed. Above128cycles,99.24–100% of overlap kernel samples read original input during copying; their per-call density is5.77–6.61times control (5.25–7.64times exactwinner). Above30cycles original-copy density is mixed0.985–1.085times control; scratch sample density rises while packed-weight samples fall.

The regression is compatible with extra dynamic work and worse sampled delivery costs outweighing selected stall relief. **Exclusive phase time, a unique cache-set explanation and causal per-instruction cycle costs remain unresolved.** Counters overlap; PEBS fractions/latency weights and thresholded densities are not exclusive CPU time, exact miss rates or predicted speedups. Static instruction counts alone are not a causal explanation. [Full diagnosis and verification](../archives/experiments/37_overlap_regression_profile/README.md).

<a id="block-major-input-packing"></a>

## One block-major input-layout fix on the retained single-buffer algorithm

**31 October 2026 — implemented, model checked, natively tested/measured and independently recomputed.** [Preimplementation evidence/hypothesis](../archives/experiments/38_block_major_input_packing/preimplementation_hypothesis.json) was recorded after both profiles completed. This one change maps relative position s to `((s/16)*256+k)*16+s%16`, preserving outer64 and baseline source-load order/four-row grouping/eight loads before stores. Each C256x16 compute block is contiguous16KiB; the full64-position packed region is64KiB. Both variants retain baseline98368byteworkspace, versus163904 for overlap. Every409600validinputcopybytes is charged each call; no overlap, prefetch, per-call allocation or parameter sweep.

Retained M6/U4/fullC/packed6 weights,252+4 output,bias,ascendingFP32 FMA,64B streaming-output alignment guard,cached fallback and per-streaming-call SFENCE stay unchanged. Only destination layout and corresponding compute addressing differ between the new variants. Earlier panel16/compact studies also changed outerpanel,K blocking,tile/unroll/tail or stride choices; this is a separate isolation. Smaller span is not proof of residency or speed. ECE inspection gives87instructions/48FMAs/16YMM/no vector-stack or memory-FMA references in both new main U4 classes. Their generated context differs from the exact85-instruction frozenwinner, which remains a separate measured reference.

[Versioned Lean model](../archives/project_support/proofs/block_major_input_v1/PanelCopy.lean) checks18 theorems with pinnedLean4.19.0/Std and every theorem's dependencies printed. Only standard propext/Classical.choice/Quot.sound occur; no placeholders/native-decide shortcuts/warnings. Address inverse/bounds/injectivity/surjectivity,vector coverage/alignment,four-row/spatial/source/allocation bounds,complete-copy readiness,single-buffer lifetime and ordered reduction are proved for arbitrary deterministic FMA semantics. [Receipt](../archives/project_support/proofs/block_major_input_v1/proof_receipt.json) and [manual model/C++ correspondence](../archives/project_support/proofs/block_major_input_v1/cpp_correspondence.json) keep model correctness separate from native validation,compiler/ISA and performance. Original23-theorem overlap proof is unchanged. The warning-only draft and clean transcript are retained.

Run `block-major-input-v1-run-20261031T071830Z-3842696-c58af10f`, candidate SHA256 `533ab30d7c4b445e807a8ff0a6a9ed283512cc332b19fc326b574accc8c621c1` variant1 reaches **91.190–91.373%**. Signed cycle reductions below use ratios of matched medians; negative means slower. All six process/backing pairs are retained:

| Process/backing | Versus same-context control | Versus exact frozen winner |
|---|---:|---:|
| 1/0 | +1.183% | +1.345% |
| 1/1 | +1.105% | +1.345% |
| 2/0 | +1.127% | +1.376% |
| 2/1 | +1.355% | +1.458% |
| 3/0 | +1.371% | +1.401% |
| 3/1 | +1.278% | +1.355% |

The exact advancing533ab30d…#1 binary was reprofiled before mechanism claims: 378counterbatches and36PEBSpasses/13871samples independently verified,zero loss/throttling. Versus same-contextcontrol, load-pending events fall13.566–15.692%,L1-load-miss events20.583–22.381%,L2-demand-read misses17.338–21.226%,RFO misses57.636–60.226%. Frontend effects remain mixed. >30-cycle scratch sample-density reduction spans71.917–81.564%; packed6-weight >30-cycle sample density instead rises32.84–86.88%. Original-copy >30-cycle density is mixed; >128-cycle copy density falls46.62–63.58%. Both thresholds and every role remain in the full record. These measurements support delivery-cost improvement, while exclusive causal phase time and exact cache mechanism remain unresolved. One SB-group diagnostic cycle pairing is slower and retained; diagnostic cycles do not replace the six full-protocol timing pairs. [Verified reprofile](../archives/experiments/38_block_major_input_packing/candidate_reprofile/outcome.json).

**Decision: advance as an experimental candidate; exact90%baseline remains frozen, no production adoption.** Candidate primary90 is **met**, primary95 **unmet**. Native gates each pass24432calls/3053shapes optimized and separateClangASan/UBSan;280 numerical checks cover all35 captures,bias/no-bias,changedinput,FP64 and bitwise-original before timing. All3465acceptedbatches/1215outputchecks pass with three processes,two aligned backings,separateinput+16 reference,seven rotated/reversed rounds,original anchors,75ms calibration/min50ms. 0short and0descheduling flags remain; all samples/failures preserved. Allfive independent CSV recomputations are byte-identical.

| C/S/O | Descriptive selected peak range in this one frame | Selection |
|---|---:|---|
| 256/400/256 | 91.190–91.373% | `nt_block_major` |
| 192/1600/64 | 83.459–83.854% | `frozen_compact_best` |
| 512/400/256 | 84.910–85.394% | `frozen_compact_best` |
| 80/400/80 | 82.527–83.336% | `frozen_layout_best` |
| 384/100/256 | 80.594–80.930% | `nt_block_major` |

Candidate primary plus the four exact predeclared other-shape controls: allfive>80 **unmet**. [Fixed-control goal frame](../archives/experiments/38_block_major_input_packing/predeclared_goal_frame.json).

The predeclared S100f06d0752#0 control spans77.219–80.356%, so its slower cells prevent the fixed-control allfive goal. The descriptive S100 choice is a recompiled unchanged algorithm in the new library; it is not a primary-layout benefit on S100. No mechanism for that separate placement/context difference is established.

Selected-frame primary90 **met**,95 **unmet**,allfive>80 **met**. Predeclared exact primary/other-shape controls remain measured; descriptive selection does not adopt a policy. There are18 separate complete full-five frames; no cross-run pooling or universal repeatability claim. Original90%baseline/official estimates/frozen evidence remain unchanged. This one result does not prove95% impossible or detector-level speedup.

Preparation limitation: C++ draft was staged locally and inherited local tests reconstruct ordinary C++ source strings, a deviation from the literal all-source-generation-on-ECE request. Final fixed headers/register constraints,all compilation,target execution,assembly generation/disassembly/inspection stayed ECE. The initial stale row-major-only preparation assertion and all drafts/logs remain; the test-only correction does not change the kernel. Observed concurrent report/resource changes are recorded separately; this experiment preserves the current reconciled report/supplement and their PDFs/evidence rather than recompiling them. Later research is documented here; the formal documents retain their stated through-Step75 scope. Presentation/rehearsal/hand-in remain pending,submission_ready=false.

[Independent verification](../archives/experiments/38_block_major_input_packing/block-major-input-v1-summary-export-20261031T072707Z/verification.json),[six primary pairs](../archives/experiments/38_block_major_input_packing/primary_layout_pair.json),[outcome](../archives/experiments/38_block_major_input_packing/outcome.json),[five-shape synthesis](../archives/experiments/38_block_major_input_packing/matched_five_shape_synthesis.json).

<a id="working-baseline-91"></a>

## User-authorized91%working research baseline

31 October2026. The user promoted exact533ab30d…variant1 to the primary research baseline for subsequent ECE comparisons. This is the verified Step78 block-major algorithm and exactfrozenbinary, with no code/measurement rewrite. Originalbd709f01…#1 remains a frozen historical90%reference. [Active baseline](../code/configs/research_baseline.json),[promotion and checks](../archives/experiments/39_working_baseline_promotion/promotion.json). Full35 productionpolicy and officialestimates remain unchanged; new optimization must compare against both exactreferences under the existingprotocol.

<a id="block-major-driver"></a>

## Promoted91%baseline and one driver/code-generation follow-up

**31 October2026, America/Los_Angeles — baseline promoted by user request; one follow-up implemented, native validated/measured and independently recomputed.** Exact `533ab30d…`#1 remains the current primary research baseline. Its original91.190–91.373% observation and this run's **91.035–91.172%** remeasurement are separate frames. [Active reference](../code/configs/research_baseline.json),[promotion](../archives/experiments/39_working_baseline_promotion/promotion.json). Original90%`bd709f01…`#1 and all historical evidence remain frozen; full35 productionpolicy/official estimates are unchanged.

The change that reached91% was compact **within-panel input storage**: old `packed[k*80+s]` becomes `packed[((s/16)*256+k)*16+s%16]`. Outer64 is retained; the four spatial16 blocks are contiguous C256x16 regions of16KiB each. Copy source traversal/four-row grouping,409600 valid input bytes/call,baseline98368byteworkspace,M6/U4/fullC/packed6/252+4,bias/ascendingFP32FMA,streaming guard/cached fallback/fence stay unchanged. Scratch span/locality changed, not useful arithmetic or the number of copied input bytes. Step78 saved1.345–1.458%cycles against the exact historical90%binary. Delivery-counter/sample improvements support the hypothesis but do not prove residency or exclusive causal phase time.

The one follow-up keeps this compact representation and all math/copy generators byte-identical, replacing only the primary-specific helper's driver structure with the established `chunk_driver` specialization. All new C++sources,headers,registerconstraints,reproduction,compiler/target/assembly work occurred onECE. All28 preparation checks pass,41source entries hash-match. The original18-theorem Lean4.19.0 model is reused and rechecked with all dependencies audited; [new manual correspondence](../archives/project_support/diagnostics/block_major_driver_v1/cpp_correspondence.json) connects the unchanged mapping/readiness/ordered reduction to this driver. This is not C++/ISA or performance verification.

ECE inspection confirms the desired static change: **85 versus87instructions**,48FMAs,eight input-vectorloads,**one versus three register-to-register vector moves**,16YMM,no main-loop vector spills or memory-FMAs. [ECE-derived counts](../archives/experiments/40_block_major_driver/ECE_move_inspection.json). Fewer moves do not establish a faster full call.

Run `block-major-driver-v1-run-20261031T165240Z-4026544-3a3ab9e0`, candidateSHA256 `7d63496a176b55fc7f33c0182e071db291e43912244cba8657970fdb7186b428`#1 reaches **90.808–91.026%**. It saves **0.388–0.563%cycles versus its same-library compactcontrol**, but is **0.010–0.393%slower than the exact promoted91%baseline** in allsix pairs. Signed cycle reduction, negative means slower:

| Process/backing | Versus same-context compactcontrol | Versus exact91%working baseline |
|---|---:|---:|
| 1/0 | +0.563% | -0.325% |
| 1/1 | +0.418% | -0.393% |
| 2/0 | +0.508% | -0.010% |
| 2/1 | +0.521% | -0.266% |
| 3/0 | +0.525% | -0.215% |
| 3/1 | +0.388% | -0.268% |

**Decision: reject this driver follow-up; retain533ab30d#1 as working baseline.** Its gain against a recompiled/control context does not beat the exact retained implementation. Code placement/register allocation/context interactions remain unresolved; no exclusive move-cost or stall explanation is claimed, and this non-advancing candidate is not reprofiled. Historical90%reference is separately measured; candidate saves0.889–1.269% versus that reference in this frame. No older speedups are pooled or compounded.

Both optimized and separateClangASan/UBSan gates pass24432calls/3053shapes EACH. All280 numerics across35captures,bias/no-bias,changedinput,FP64 and bitwise-original pass BEFORE3465acceptedbatches/1215outputchecks. Same3processes,2alignedbackings,separateinput+16,7rotated/reversedrounds,originalanchors,75mscalibration/min50ms. 0short/0descheduling records retained; minimumthreadCPU/elapsed0.995569. Allfive independent CSVs reproduce byte-for-byte; returnedhashes and124ECE native/raw file pairs verify. All rawassembly/fullnative archives remainECE.

| C/S/O | Descriptive selected peak range in this one frame | Selection |
|---|---:|---|
| 256/400/256 | 91.035–91.172% | `frozen_working_baseline` |
| 192/1600/64 | 83.480–83.857% | `frozen_compact_best` |
| 512/400/256 | 84.834–85.095% | `frozen_compact_best` |
| 80/400/80 | 82.736–83.409% | `frozen_layout_best` |
| 384/100/256 | 80.528–81.130% | `compact_driver` |

Primary90 **met**,95 **unmet**. The [predeclared-control frame](../archives/experiments/40_block_major_driver/predeclared_goal_frame.json) fails allfive>80% because fixed S100f06d0752#0 reaches **76.965–79.017%**. The descriptive best-per-shape frame exceeds80% on allfive, selecting an unchanged S100algorithm in the new library; that is not a primary-driver benefit or a policy. All slowcells remain. There are19 separate full-five frames, no cross-run universal performance claim. Current reconciled LaTeX sources/PDFs and their evidence remain preserved; later research is documented here. Slides/rehearsal/human hand-in remain pending,submission_ready=false.

[Outcome](../archives/experiments/40_block_major_driver/outcome.json),[sixpairs](../archives/experiments/40_block_major_driver/primary_driver_pair.json),[independent verification](../archives/experiments/40_block_major_driver/block-major-driver-v1-summary-export-20261031T170128Z/verification.json),[frozen ECE sources](../archives/project_support/diagnostics/block_major_driver_v1/manifest.json).

<a id="compact-weight-prefetch"></a>

## Profile-driven packed-weight prefetch on the frozen91%compact baseline

**31 October2026, America/Los_Angeles — analyzed, one change implemented/native tested/measured, independently recomputed and rejected.** Exact533ab30d#1 remains frozen, including the active baseline configuration. The PF16 candidate reaches **90.597–90.859%**, **0.257–0.591%slower than same-context noPF** and **0.501–0.807%slower than exact533ab30d#1** across allsix primary pairs. The frozen baseline remeasures **91.222–91.404%** in this separate frame. **Reject PF16; keep the baseline unchanged.95%unmet.**

[Preimplementation profile analysis](../archives/experiments/41_compact_weight_prefetch/profile_weight_analysis.json) recomputes1397packed6weight samples above30cycles from the exact baseline's verified PEBS profile,33.6–39.2%of each pass's conditional kernel sample population,median42cycles. Delays occur throughC, not only at groupstarts. Samples/latency weights are conditional, not exclusiveCPUtime or exactmissrates; nonuniform bins do not establish a cache-set cause. [Declared hypothesis](../archives/experiments/41_compact_weight_prefetch/preimplementation_hypothesis.json) tests existing bounded T0 prefetch16channels ahead while retaining successful input packing. The96cycle lead calculation is16×6idealFMAcycles, not measured lead or predicted speedup. OlderM6U2/KC128/panel32/prefixcopy weight-PF evidence remains separate; no distance sweep was launched.

Both new variants use original compact `primary_layout`, not the rejected chunk-driver or overlap. The sole intervention enables `fixed_tile`'s owned-weight PF16 guard `k+16<ke`,withke256/U4. It schedules60hints/M6call×25spatialtiles×42groups=63000sourcehints/publiccall. All hints,guards,codegeneration/traffic effects,copies/cleanup/fence are charged. Same409600validinputcopybytes,98368byteworkspace,outer64/block-major input/four-rowcopy/M6/U4/fullC/packed6/252+4,bias/ascendingFP32FMA,streamingalignmentguard/cachedfallback/SFENCE. No input/output reuse or recurringallocation.

Allnew target C++/header/registerconstraint generation,reproduction,compiler/target/assembly work occurred onECE. All28preparationchecks and43source-entry hashes pass. ECE main-loop summaries show **91 versus87instructions**,oneprefetch,48FMAs,eight input-vectorloads,16YMM,no main-loop vector-stack or memory-FMA references. This added static work is observed but does not establish the exclusive cause of loss. [ECE inspection](../archives/experiments/41_compact_weight_prefetch/ECE_prefetch_inspection.json). The non-advancing candidate is not reprofiled and no stall reduction or physical cache cause is claimed.

[Seven new Lean4.19.0 hint lemmas](../archives/project_support/proofs/compact_weight_prefetch_v1/PrefetchBounds.lean) check target within ownedgroup/matrix,enabled60iterations/disabledtail,loop-counter equivalence,64Bline margin for float-aligned addresses and63000hintcount. Everydependency is audited,standardaxioms only,no placeholders or warnings. Existing18theorem packing/lifetime/ordered-reduction model is reused and rechecked. [Receipt/independent transcript verification](../archives/experiments/41_compact_weight_prefetch/proof_verification.json),[manual C++correspondence](../archives/project_support/proofs/compact_weight_prefetch_v1/cpp_correspondence.json). These are model properties,not compiler/ISA/cache/performance proofs.

Run `compact-weight-prefetch-v1-run-20261031T171432Z-4034173-ce44f829`,librarySHA256 `c086f26830722273359629aa58c95178df6303d3888c70b6a761c08e987ed7e3`#1. Signed cycle reductions (negative means slower):

| Process/backing | Versus same-context noPF | Versus exact frozen91%baseline |
|---|---:|---:|
| 1/0 | -0.312% | -0.807% |
| 1/1 | -0.319% | -0.806% |
| 2/0 | -0.313% | -0.501% |
| 2/1 | -0.257% | -0.699% |
| 3/0 | -0.591% | -0.694% |
| 3/1 | -0.504% | -0.690% |

Fresh optimized and separateClangASan/UBSan guards each pass24432calls/3053shapes. All280numerics on35captures,bias/no-bias,changedinput,FP64/bitwise-original pass BEFORE3465acceptedbatches/1215outputchecks. Unchanged3process/2alignedbackings/separateinput+16/7rotated-reversedrounds/originalanchors/75mscalibration/min50ms. 0short/0descheduling records retained; minimumthreadCPU/elapsed0.995886. Everyresult/failure/slowcell preserved. Allfive independently recomputedCSVs are byte-identical;128returnedhashes and127ECE native/rawpairs verify. Rawassembly/fullnativearchives remainECE.

| C/S/O | Descriptive selected peak range in this one frame | Selection |
|---|---:|---|
| 256/400/256 | 91.222–91.404% | `frozen_working_baseline` |
| 192/1600/64 | 83.401–83.763% | `frozen_compact_best` |
| 512/400/256 | 85.124–85.655% | `frozen_compact_best` |
| 80/400/80 | 82.425–83.637% | `frozen_layout_best` |
| 384/100/256 | 80.779–82.075% | `compact_no_prefetch` |

Primary90 **met**,95 **unmet**. [Predeclared fixed-control frame](../archives/experiments/41_compact_weight_prefetch/predeclared_goal_frame.json) fails allfive>80%: S100f06d0752#0 spans **77.134–81.753%**. Descriptive selected frame exceeds80%onallfive,using an unchanged S100algorithm in the new noPF variant; this is not a primary-prefetch benefit or a policy. Twenty separate full-five frames remain unpooled. Original90%reference,current91%config/source/binary,allhistoricalevidence,officialestimates and productionpolicy remain unchanged. Current reconciled report/supplement sources/PDFs are preserved; newresearch is recorded here. Presentation/rehearsal/hand-in remain pending,submission_ready=false. This one negative trial neither establishes95% nor proves it impossible.

[Outcome](../archives/experiments/41_compact_weight_prefetch/outcome.json),[all six pairs](../archives/experiments/41_compact_weight_prefetch/primary_weight_pf_pair.json),[independent verification](../archives/experiments/41_compact_weight_prefetch/compact-weight-prefetch-v1-summary-export-20261031T172328Z/verification.json),[source manifest](../archives/project_support/diagnostics/compact_weight_prefetch_v1/manifest.json).


<a id="systematic-region-profile"></a>

## Frozen 91% baseline: region cycles, A/A sensitivity and remaining gap

**31 October 2026, America/Los_Angeles — diagnostic implemented, native validated/measured, independently checked and analyzed.** User asked for a systematic benchmarking method, instruction/region CPU timing and Lean's usefulness. The [new workflow](../archives/project_support/docs/systematic_optimization_workflow.md) makes identity → sensitivity → region/counter evidence → one hypothesis → unchanged full-five protocol → exact-baseline decision → reprofile explicit. No new kernel or production policy is introduced. Exact `533ab30d…` variant 1, its source and baseline configuration remain frozen.

Run `systematic-region-profile-v3-run-20261031T174026Z-4042693` uses the unchanged GCC8.5 library and existing separate Clang ASan/UBSan build. Fresh guards each pass **24,432 calls / 3,053 shapes**; all **280 numerical checks / 35 captures** pass before timing. Each of three processes uses the existing buffer allocator, one baseline context/output, two aligned input backings and a separate input+16 condition. A and B reference the **same callable, binary, variant and context**. Seven rotated/reversed rounds bracket each pair with original-panel64 anchors; unchanged 75 ms calibration and >=50 ms accepted batches produce **252 batches / 81 output checks**. This primary-only diagnostic does not replace or increment the twenty completed full-five frames. All copies, cleanup and SFENCE remain charged.

Apparent B cycle reductions for identical code, computed independently from seven batches per label (negative means apparent slowdown):

| Process/backing | A cycles/call | B cycles/call | Apparent B cycle reduction |
|---|---:|---:|---:|
| 1/0 | 1,792,861 | 1,792,051 | +0.0452% |
| 1/1 | 1,792,791 | 1,792,801 | -0.0006% |
| 2/0 | 1,800,588 | 1,799,990 | +0.0332% |
| 2/1 | 1,799,866 | 1,797,423 | +0.1357% |
| 3/0 | 1,797,651 | 1,799,472 | -0.1013% |
| 3/1 | 1,798,833 | 1,798,076 | +0.0421% |

All 0/16 reference records remain separate. No short batches or descheduling flags occur; minimum thread CPU / elapsed is **0.997295**, counter running ratio **1.0**. Aligned individual-round differences span **-0.263% to +0.364%**. Original bracketing anchor changes span **-3.788% to +2.809%**; all remain, with cache-state/order/drift contributions unresolved. This is descriptive sensitivity in one diagnostic, not a confidence interval, correction factor, universal noise floor or retrospective change to acceptance rules. A/A cannot determine the cause of earlier recompiled-library/context differences.

After A/A, twelve acknowledged `cycles:uD` recordings sample both aligned backings at periods **1,000,003 and 1,500,007**. Actual perf.data attributes verify hardware cycles, user-only mode, precise_ip=0, fixed period and pinned scheduling. Three independent runtime mappings match the actual library's p5_run symbol. ECE-only classification checks the frozen disassembly hash and actual loop ranges; the Mac recomputes every category from derived CSVs. All **80,209 samples** match native record counts, with **zero lost/throttle/unthrottle records**. Every pass has thread CPU / elapsed >0.9977; no descheduling flags. Raw assembly, perf data and decoded IPs stay on ECE.

Ranges across six process/backing passes **within each period**, denominator all sampled cycle IPs:

| Sampled region | Period 1,000,003 | Period 1,500,007 |
|---|---:|---:|
| Main M6 reduction bodies | 91.651–92.355% | 88.734–93.944% |
| Input copying | 3.931–4.449% | 2.336–6.927% |
| Four-channel cleanup bodies | 1.761–2.081% | 1.955–2.338% |
| Tile setup/output/control outside reductions | 1.225–1.432% | 1.136–1.351% |
| Outside baseline library | 0.399–0.710% | 0.318–1.006% |

These ranges are not additive cycle budgets. Main reduction is the largest sampled region and mostly performs necessary arithmetic. A cycle IP does not identify the exclusive cost of its instruction: execution overlaps and non-precise samples skid. The wider second-period copy range demonstrates sensitivity that precludes one exact copy-time percentage. Period aliasing/skid and process effects remain possible; no cache mechanism is established. Existing checked PMU/PEBS evidence remains complementary and cannot be added to these populations. A useful next diagnostic is coarse copy/compute boundary instrumentation with a measured perturbation control on ECE, followed by one supported intervention and the full unchanged protocol. That diagnostic/candidate is not yet implemented.

The [checked gap calculator](../code/tools/optimization_gap.py) uses **only Step81's independently verified exact-baseline six medians** for the current full-five budget: useful FLOPs **52,428,800**, arithmetic floor **1,638,400 cycles**, 95% target **1,724,631.58 cycles**. Each cell needs **67,855–71,429 fewer cycles, or 3.786–3.977%** of current cycles. This is a calculated requirement, not a speed prediction. It does not subtract a sampled fraction or assume all non-FMA time is removable. The calculator rejects duplicate/mixed cells, pooled/unverified studies and inconsistent arithmetic; a same-context gain cannot hide a loss against the exact baseline. Six analysis tests and four evidence-intake tests pass, including tamper/raw-assembly rejection.

The [18-theorem Lean4.19.0 model](../archives/project_support/proofs/block_major_input_v1/PanelCopy.lean) remains useful for mapping, bounds, coverage, lifetime/readiness and ordered-reduction transformations. It does not mechanically prove the C++/compiler/ISA or hardware FP32 execution and has no validated performance model. Both the rejected overlap and prefetch experiments had checked models. Lean protects stated correctness properties; ECE measurements select performance. This unchanged-kernel diagnostic adds no new proof and does not recheck or broaden the old proof scope.

Two initial attempts remain frozen and independently hash-verified. V1 stopped after the first process's A/A when a text verifier expected zero attributes omitted by perf. V2 verified actual attributes but stopped decoding non-UTF8 raw output; a direct binary audit found **40,888 samples, zero lost records, 1,115 throttle/unthrottle pairs**, at the original faster rate. The host limit was 31,000 samples/s. V3 lowered the rate tenfold, extended each pass and audited binary record headers. Failed/throttled attempts are not pooled into completed timing or sampling results. The inherited export inventory's one-process prose is corrected additively by verified native completion, three distinct PIDs, twelve passes and 252 batches; original inventory bytes remain untouched.

**Decision: retain the exact 91% baseline.** This pass improves measurement and selection infrastructure. Step81 remains the latest full-five goal evidence: primary90 met / 95 unmet; predeclared-control all-five>80 unmet; descriptive selected frame met. Official estimates, validated policy, historical 90% reference, every earlier result and reconciled TeX/PDF/ZIP remain unchanged. No detector-level claim or submission.

[Outcome](../archives/experiments/42_systematic_gap_analysis/outcome.json), [independent verification](../archives/experiments/42_systematic_gap_analysis/completed_v3_verified/verification.json), [per-pass sample CSV](../archives/experiments/42_systematic_gap_analysis/phase_samples_by_pass.csv), [six A/A pairs](../archives/experiments/42_systematic_gap_analysis/aa_six_aligned_pairs.csv), [calculated gap](../archives/experiments/42_systematic_gap_analysis/latest_full_five_gap.json), [failed-attempt verification](../archives/experiments/42_systematic_gap_analysis/failed_attempts_verification.json), [frozen workflow manifest](../archives/project_support/diagnostics/systematic_region_profile_v3/manifest.json).

<a id="region-profile-repeat-flame"></a>

## Fresh ECE region-sampling repeat and flame graph

**31 October 2026, America/Los_Angeles — native validated/measured, independently verified, analyzed and visualized.** User requested the prepared region diagnostic on the retained91%baseline and a flame graph. Step82 had already completed, so its run/evidence remain frozen and a new unchanged-v3 repeat was executed onECE: `systematic-region-profile-v3-run-20261031T174741Z-4044812`, exact `533ab30d7c4b445e807a8ff0a6a9ed283512cc332b19fc326b574accc8c621c1` variant1. No target source, compiler flags, kernel, allocation protocol or performance acceptance rule changed.

Fresh optimized and separate ClangASan/UBSan guards each pass24,432calls/3,053shapes. All280numerical checks/35captures pass before timing. Three independent processes, one callable/context/output per process, two aligned input backings plus separate+16, seven rotated/reversed rounds, original bracketing anchors,75ms calibration/min50ms produce252acceptedA/A batches/81output checks. Then twelve acknowledged,pinned user-cycle passes at periods1,000,003 and1,500,007 produce **76,908samples**. Actual event attributes,runtime symbol mappings and binary-record sample counts verify. **Zero lost/throttle/unthrottle records**,zero short/descheduling flags;154returnedhashes and214native/rawpairs verify. The independent reviewer recounts every derived sample category. Earlier80,209samples are not pooled with this repeat.

Ranges over the six process/backing passes **within each period**; denominator is all sampled cycle IPs:

| Sampled region | Period1,000,003 | Period1,500,007 |
|---|---:|---:|
| Main M6 reduction bodies | 91.632–92.664% | 88.328–92.860% |
| Input copying | 3.847–4.327% | 3.323–7.288% |
| Four-channel cleanup bodies | 1.851–2.486% | 1.731–2.234% |
| Tile setup/output/control | 1.184–1.556% | 1.196–1.427% |
| Outside baseline library | 0.392–0.539% | 0.421–1.224% |

**What this localizes:** main reductions dominate sampled activity. This region performs necessary FMA arithmetic and also experiences delivery/other stalls; these samples cannot separate the two. Copying is the largest surrounding region, with about4%at the first period and a wider second-period population. The repeated period/process sensitivity prevents assigning one exact CPU-time percentage to copying. Cleanup/setup are smaller populations; dispatch/fence have no separately observed category here, which does not prove zero cost. Fine-grained sample placement is non-precise and has skid. Existing matched PMU/PEBS delivery evidence is complementary; its overlapping events and conditional load densities cannot be added to these shares or treated as exclusive stalled cycles.

**Where to investigate next:** measure coarse copy/compute boundaries onECE with an explicit timer/whole-call perturbation control before choosing one intervention. The main-loop sample population is mostly useful work and is not an88–93%removable bottleneck. Copying is worth quantifying because Step81's separate full-five baseline needs a calculated67,855–71,429fewer cycles/call,3.786–3.977%,to95%. That numerical proximity does not establish that copying can supply the gap. Earlier direct-input/overlap/prefetch negative results remain relevant; this run neither revives a rejected technique nor proves95%feasible/impossible. The coarse boundary diagnostic is proposed, not implemented here.

The displayed **region flame graph** is a hierarchy of the ECE-derived region and instruction-class categories. **No call chains were recorded.** Its top cells name sampled instruction locations,not exclusive instruction costs. Both periods are shown,with process/backing selection and region zoom; all twelve pass compositions remain visible. Every graph node reconciles with its parent and independently verified sample population. Browser checks exercise controls at desktop and narrow widths,find no script errors/horizontal overflow,and preserve visually reviewed screenshots. The source fragment and all input counts are retained [with the analysis](../archives/experiments/43_region_profile_repeat_flame_graph/analysis/).

Identical-call A/A aligned apparent B-cycle reductions span **-0.124%to+0.079%**; aligned individual-round differences **-0.620%to+0.302%**. Original bracketing-anchor changes **-3.131%to+3.565%** are all retained. MinimumA/AthreadCPU/elapsed0.997095,counterrunningratio1.0;minimumprofilethreadCPU/elapsed0.997796. These describe one diagnostic's sensitivity,not a confidence interval,correction factor,universal noise floor or revised acceptance threshold.

**Decision: retain exact533ab30d#1.** This repeat localizes hot regions and supplies an honest interactive flame-style view. It changes no kernel or full-five goal status. Step81 remains the latest full-five frame(primary90met/95unmet;predeclaredallfive>80unmet,descriptive selected frame met). Original production policy/official estimates,historical90%reference and every prior run stay separate. All target execution,instruction inspection and raw assembly/perf/IP evidence remain onECE. Report/supplement sources and checked PDFs retain their through-Step75 scope; presentation,rehearsal and actual hand-in remain outstanding.

[Outcome](../archives/experiments/43_region_profile_repeat_flame_graph/outcome.json), [independent verification](../archives/experiments/43_region_profile_repeat_flame_graph/verified/verification.json), [per-pass counts](../archives/experiments/43_region_profile_repeat_flame_graph/analysis/phase_samples_by_pass.csv), [graph data](../archives/experiments/43_region_profile_repeat_flame_graph/analysis/flame_graph_data.json), [browser QA](../archives/experiments/43_region_profile_repeat_flame_graph/analysis/visual_qa.json).


<a id="copy-compute-timing"></a>

## Coarse copy/compute hardware-cycle timing with observer controls

**31 October 2026, America/Los_Angeles — implemented on ECE, native validated/measured and independently reviewed.** The user authorized coarse boundary timing followed by one supported optimization. Run `phase-timing-v1-run-20261031T180237Z-4049811` compares compact uninstrumented and instrumented variants in one baseline-sized context, with separate exact frozen533ab30d#1 and historical90%bd709f01#1 references using identical public buffers. The retained baseline's source/configuration/binary is unchanged.

The observer reads the same batch hardware user-cycle event through its perf mmap metadata and RDPMC, with seqlock/index/counter-width handling and LFENCE/compiler boundaries. It counts complete panel copy, all panel computation including output/cleanup, and the per-call streaming fence interval. No TSC conversion. Empty read-pair means are86.00–86.69cycles (minimum85, recorded maximum3162); no outlier is discarded and no estimated timer cost is subtracted. Timer/data-bookkeeping and code/register-placement effects remain included in observed whole-call perturbation.

Fresh optimized and separateClangASan/UBSan gates each pass24,432calls/3,053shapes. All280numerical checks/35captures (bias/no-bias,changedinput,FP64,bitwise-original) pass before378primary diagnostic batches/135outputchecks. Three independent processes, two alignedbackings/separateinput+16, seven rotated/reversedrounds with original bracketing anchors,75mscalibration/min50ms. Every instrumented batch has exactly7completed panel copies percall and0invalid cycle reads. Allrecords retained;0short/0descheduling, minimum counterrunningratio1.0,minimumthreadCPU/elapsed0.995335.

Six aligned process/backing medians, cycles per completed call:

| Process/backing | Copy interval | Compute interval | Instrumented versus same-library control |
|---|---:|---:|---:|
| 1/0 | 80,430 | 1,714,496 | +0.208% cycles |
| 1/1 | 80,373 | 1,715,436 | +0.202% cycles |
| 2/0 | 77,453 | 1,710,196 | +0.220% cycles |
| 2/1 | 78,385 | 1,707,572 | +0.104% cycles |
| 3/0 | 79,903 | 1,708,812 | +0.283% cycles |
| 3/1 | 80,385 | 1,706,355 | +0.052% cycles |

Copy intervals account for4.313–4.475% of the instrumented public batch counter. Fence intervals86.87–87.21cycles are near the empty-read cost; they are not isolated SFENCE latency measurements. Residual public/control/observer work is8,597–9,146cycles. Medians of separate components need not sum to the median whole call. Compared with the exact frozen binary, instrumented medians range0.186%faster to0.865%slower; recompiled uninstrumented control ranges0.289%faster to0.662%slower. Therefore same-library observer overhead and exact-baseline comparisons remain separate.

These are actual intervals in an instrumented program, not exclusive causal costs of the frozen binary. Deferred stores/cache effects can appear in later regions; serialization, bookkeeping and register/code placement can alter execution. The nontrivial measured copy interval supports one isolated copy-traversal trial, without forecasting95% or treating all copy cycles as removable. The compute interval mostly contains required arithmetic; reducing instruction counts alone is not sufficient evidence.

All95returnedhashes and96nativearchive/rawpairs verify. Raw assembly staysECE. A preparation receipt's initial source hash predates an added required intrinsic header; the final frozen source manifest and native build are authoritative, and an additive [receipt correction](../archives/experiments/44_copy_compute_timing/source_receipt_addendum.json) preserves both identities. No native failure, source change to the retained baseline, additional full-five frame, policy adoption or detector-level claim.

[Outcome](../archives/experiments/44_copy_compute_timing/outcome.json),[independent verification and all records](../archives/experiments/44_copy_compute_timing/verified/verification.json),[observer source manifest](../archives/project_support/diagnostics/phase_timing_v1/manifest.json). Existing sampling studies remain separate; their fractions are not added to these intervals.


<a id="block-first-copy"></a>

## One block-first compact copy traversal after phase timing

**31 October 2026, America/Los_Angeles — one change implemented on ECE, model checked, native tested/measured, independently recomputed and rejected.** Candidate `block_first_copy_v1`#1 reaches **90.666–90.828%** primary peak. It is **0.413–0.613% slower than its same-context compact copy control** and **0.147–0.609% slower than exact frozen533ab30d#1** across all six aligned pairs. **Reject the traversal change; retain the frozen ~91% baseline.** The exact baseline remeasures **90.961–91.219%** in this separate frame; earlier observations remain unpooled.

The [declared hypothesis](../archives/experiments/45_block_first_copy/preimplementation_hypothesis.json) follows the verified coarse timing: copy intervals77,453–80,430cycles/call with0.052–0.283%same-library observer overhead. Those are instrumented intervals, not exact frozen-binary costs or a forecast. The single change swaps the compact copy loops from four-row-group outer/spatial16 inner to spatial16 outer/four-row-group inner. Each contiguous16KiB scratch block is filled together; the counterhypothesis is worse strided-source/translation locality and colder earlier blocks before compute. Both are hypotheses, not demonstrated stall mechanisms.

Both variants retain outer64 and complete the entire valid panel copy before compute. The compact destination mapping, four-row grouping/eight loads before stores,409600validcopybytes perprimarycall,98368byteworkspace,M6/U4/fullC/packed6/252+4,bias/ascendingFP32FMA,streamingalignmentguard/cachedfallback/per-callSFENCE remain. No timer observer, prefetch, second scratch slot or rejected driver/overlap component is included. The final16-position copy is equivalent under the interchange. Olderpanel16 compact experiments usedM5/U1/tail6 and changed panel lifetime; panel32 tests usedM6/U2/KC128/chunkcopy. The earlier spatial-copy unroll used paddedstride80/sourceprefetch. This test changes only traversal inside the existing compact full-panel copy; no sweep.

AlltargetC++/intrinsic/registerconstraint generation,reproduction,compilation,execution and assembly inspection occur onECE. Thirty preparation tests pass;43source entries plusmanifest hash-match native copies. Candidate source independently reproduces byte-for-byte from the frozen baseline onECE. [Receipt](../archives/experiments/45_block_first_copy/ECE_source_reproduction.json). BothmainU4bodies have87instructions,48FMAs,16YMM,no vectorstack references or memoryFMAs. Copyhelpers use8YMM/nospills. The64-wide complete functions have74versus36staticinstructions because GCC unrolls them differently; dynamic vector-copy work is unchanged and static counts do not establish a cycle gain or cause of loss. [ECE main-loop inspection](../archives/experiments/45_block_first_copy/ECE_inspection.json),[copy-helper counts](../archives/experiments/45_block_first_copy/ECE_copy_helper_inspection.json). No rawassembly is returned or inspected onMac.

[15new Lean4.19.0 theorem declarations](../archives/project_support/proofs/block_first_copy_v1/BlockFirst.lean) extend the unchanged18-root packing model. Job rank `(s/16)*64+k/4` covers the spatial-block-first/four-row-group order; declarations cover mapping/bounds/injectivity, vector grouping, allocation/source bounds, untouched jobs/padding, readiness, scratch lifetime and ordered generic reduction. All33roots are checked again during native build; every dependency is audited to standard axioms, no placeholders/warnings. [Independent proof review](../archives/experiments/45_block_first_copy/proof_verification.json),[manual C++ correspondence](../archives/project_support/proofs/block_first_copy_v1/cpp_correspondence.json). This is a mathematical model with manual code correspondence, not a mechanized C++/compiler/ISA/FP32hardware or performance proof.

Run `block-first-copy-v1-run-20261031T180840Z-4051790-afbc3ba1`, librarySHA256 `3e9a402ceb03717bd6df720176ac55d4c3147b3ddd39cd4d5d43e9bacb27393b`#1. Signed cycle reductions, negative means slower:

| Process/backing | Versus same-context copy control | Versus exact frozen91%baseline |
|---|---:|---:|
| 1/0 | -0.491% | -0.147% |
| 1/1 | -0.413% | -0.231% |
| 2/0 | -0.445% | -0.609% |
| 2/1 | -0.537% | -0.393% |
| 3/0 | -0.613% | -0.392% |
| 3/1 | -0.450% | -0.233% |

The candidate still saves0.826–1.060%versus the separate historical90%reference; this does not beat the current retained implementation. Recompiled compact control reaches91.070–91.274% in this frame; it is not promoted over the frozen baseline by descriptive selection. Copy ordering/control/translation/cache-state and code-placement effects coexist. The unchanged main arithmetic bodies narrow implementation scope, but no exclusive physical cause of the regression is established. This non-advancing trial is not reprofiled and no particular stall improvement is claimed.

Fresh optimized and separateClangASan/UBSan guards each pass24,432calls/3,053shapes; all280numerics/35captures,bias/no-bias,changedinput,FP64 and bitwise-original pass BEFORE3,465acceptedbatches/1,215outputchecks. Unchanged3processes,2alignedbackings,separateinput+16,7rotated/reversedrounds,originalanchors,75mscalibration/min50ms. AllfiveCSVs independently reproduce byte-for-byte;130returnedhashes and129ECE native/rawpairs verify. Zero short attempts. One primary OpenCV alignedslot0 batch inrepeat3 has threadCPU/elapsed0.969451 and is flagged, retained under the existing duration-only acceptance policy; no filtering or rerun. [Flagged record](../archives/experiments/45_block_first_copy/flagged_samples_retained.json). The first offline intake used the wrong package-folder layout and failed before extraction; its [correction record](../archives/experiments/45_block_first_copy/offline_review_layout_correction.json) preserves the failure and verifies native bytes were unchanged. There are no failed native attempts in this trial.

| C/S/O | Descriptive selected peak range, this frame only | Selection |
|---|---:|---|
| 256/400/256 | 91.070–91.274% | `compact_copy_control` |
| 192/1600/64 | 83.540–83.663% | `frozen_compact_best` |
| 512/400/256 | 85.094–85.366% | `frozen_compact_best` |
| 80/400/80 | 82.843–83.662% | `frozen_layout_best` |
| 384/100/256 | 80.897–81.966% | `compact_copy_control` |

Primary90 **met**,95 **unmet** for both candidate and exact retained baseline. The [predeclared exact-control frame](../archives/experiments/45_block_first_copy/predeclared_goal_frame.json) fails allfive>80% because fixed S100f06d0752#0 spans **79.757–81.339%**. Descriptive selection exceeds80%onallfive, using the unchanged S100 algorithm in the new control library; it is not a primary-copy benefit or adopted policy. Twenty-one complete full-five frames remain separate. All historical results, original90%reference,current91%configuration/source/binary,officialestimates,productionpolicy and reconciled formalTeX/PDF/ZIP remain unchanged. Scientific metadata receives additive observations and an explicitly versioned descriptive view. Slides/rehearsal/humanhand-in remain pending,submission_ready=false. The requested phase measurement and one optimization trial are complete; the negative result neither establishes95% nor proves it impossible.

[Outcome](../archives/experiments/45_block_first_copy/outcome.json),[all six pairs](../archives/experiments/45_block_first_copy/primary_copy_pair.json),[independent full-five review](../archives/experiments/45_block_first_copy/block-first-copy-v1-summary-export-20261031T181739Z/verification.json),[source manifest](../archives/project_support/diagnostics/block_first_copy_v1/manifest.json).


<a id="hot-cache-ceiling"></a>

## Hot-cache compute-ceiling study on the frozen91%baseline

**31 October2026,America/Los_Angeles — implemented onECE,nativevalidated/measured,independentlyverified.** Run `hot-cache-ceiling-v1-run-20261031T190124Z-4070514` follows the user's request for a controlled compute-ceiling investigation before one optimization. The exact533ab30d#1 source/configuration/binary stays frozen. The diagnostic library has two unchanged compact public variants and separate exact91%/historical90%references; private microkernels are diagnostic only.

A single compiled M6/U4/C256/XS16/YS400 tile function repeats1050times/entry with one finalSFENCE and the same six output addresses. One mode reuses one6KiBpacked coefficientgroup; the other cycles42groups/252KiB. Both read the same16KiBowned input tile and use the same function/call counts/output pattern. Pointertable initialization, bias/output work and call/control/fence overhead remain timed. Input preparation is excluded only in the microdiagnostic; all complete public reference calls still charge everycopy,cleanupandfence. Microstatebackings affect excluded preparation,not independent timed inputbackings. Threeprocesses have independent contexts; no internaladdress equality is assumed across libraries.

Fresh GCC8.5 optimized and separateClangASan/UBSan guards pass24,432calls/3,053shapes EACH, and all280numerical checks/35captures pass beforetiming. Additional guarded micro-API executables each pass360checks across all42groups,leading/trailingguardpages,readonly/inaccessibleoriginalbuffers,bias/no-bias andchangedinputs. Workerchecks cover another126captured group results against the exact frozen public output bitwise. Seven rotated/reversedrounds,twoalignedstates/separateinput+16,originalbracketinganchors,75mscalibration/min50ms produce567accepteddiagnosticbatches/216outputchecks. No short/descheduling flags; minimumthreadCPU/elapsed0.996249. This is not another full-five optimization frame.

| Process/backing | One hot group: cycles/M6tile | 42groups: cycles/M6tile | Hot cycle reduction |
|---|---:|---:|---:|
| 1/0 | 1,573.744 | 1,581.881 | +0.514% |
| 1/1 | 1,572.349 | 1,583.256 | +0.689% |
| 2/0 | 1,560.774 | 1,577.409 | +1.055% |
| 2/1 | 1,560.876 | 1,577.231 | +1.037% |
| 3/0 | 1,560.636 | 1,572.636 | +0.763% |
| 3/1 | 1,559.083 | 1,570.912 | +0.753% |

Each M6tile has49,152usefulFLOPs and an arithmetic floor of1,536cycles. Measured micro useful-FMA fractions are **97.602–98.519% hot** and **97.015–97.778% wide**. These are not full-operator peak results: the micro excludes recurring preparation, omits four-channel cleanup, repeats one spatial tile and fixes output addresses. The emptywrapper measures7.799–7.898cycles/tile-slot and is not subtracted. It has16.28–16.35instructions/slot,versus~5620instructions/M6tile inboth compute modes; the required repeated arithmetic/load work is verified,not optimized away.

Small user-cycle/instruction/raw08d1 L1-load-miss groups use the previously verified helper byte-for-byte, reopened perbatch. Effective encoding is checked against nativeperfdetails and helper source; both counter schedules run at1.0. RetiredL1loadmisses/tile are0.256–0.272hot and1.243–1.603wide. This verifies a data-delivery difference in the controlled case; counts include a small bookkeeping envelope,do not count all cacheline traffic,and are not exclusive stalledcycles or speedup forecasts. This is counter counting,not sampling; no sample-loss conclusion is inferred.

ECE-only extraction and LLVM20 MCA model the **exact frozen loop** and **diagnostic loop separately**. Both have87instructions/48vectorFMAs/16YMM/no vectorstack spills; model throughput24.0014cycles/U4 approaches the24cycle arithmetic floor. MCA uses optimistic load latencies and does not predict cache hits/misses or physicalmemory placement. The agreement is evidence of limited inner-loop scheduling headroom under favorable conditions,not a proof of hardware timing or exact whole-call decomposition. All rawassembly/extractedloop sources/MCAinstruction reports stayECE. [ECE-derived model metadata](../archives/experiments/46_hot_cache_compute_ceiling/verified/results/raw/hot-cache-ceiling-v1-run-20261031T190124Z-4070514/hot_ceiling_inspection.json).

**Conclusion:** the coefficientworking-set change saves only0.514–1.055% in this microdiagnostic,insufficient alone for the current roughly4% whole-call gap. Alongside the separately measured77–80kcopy interval,this supports testing one chargedcopy/scratchworking-set intervention rather than claiming a large FMA-schedule fix. It does not prove95% impossible or assign everypublic-call excesscycle. The chosen serial32trial is separately predeclared; no parameter sweep or newpolicy.

All109returnedhashes and119nativearchive/rawpairs verify. Source manifest and compiledlibrary identity match; original18modeltheorems rechecked. Nativecounter/MCAraw artifacts remainECE. [Outcome](../archives/experiments/46_hot_cache_compute_ceiling/outcome.json),[independent verification](../archives/experiments/46_hot_cache_compute_ceiling/verified/verification.json),[six medians](../archives/experiments/46_hot_cache_compute_ceiling/six_aligned_micro_medians.csv). Baseline,allpreviousframes,formalreport/supplement andofficialestimates stay unchanged; submission remains separate.

<a id="serial-subpanel32"></a>
## Serial32-position scratch reuse after the hot-cache study

**31 October 2026, America/Los_Angeles.** The [preimplementation hypothesis](../archives/experiments/47_serial_subpanel32/preimplementation_hypothesis.json)
was recorded after independent review of the hot-cache study. Favorable compute
already approached the arithmetic ceiling, and changing the coefficient working
set saved only0.514–1.055% in that microdiagnostic. This motivated one charged
copy/scratch trial; it does not establish an exclusive baseline bottleneck or
predict95%.

The outer64-position panel remains. Variant0 copies/consumes all64 positions;
variant1 copies32, computes its two16-position blocks, then reuses the same
32KiB scratch span for the other32. The final16 positions are unchanged. This
creates13 serial copy/compute epochs instead of7. Both variants allocate the
same98,368-byte workspace and copy all409,600 valid input bytes per primary
call. Four-row source grouping/eight loads before stores, compact16KiB blocks,
M6/U4/fullC/packed6,252+4 output handling, bias, ascending FP32 FMA order,
streaming alignment guard, cached fallback and per-call SFENCE remain.

This is a serial single-buffer schedule. It does not combine rejected overlap,
source prefetch or the rejected spatial-block-first copy traversal. Earlier
panel32 used M6/U2/KC128/stride32; earlier panel16 used M5/U1/tail6. Those
experiments changed arithmetic/layout parameters that this trial retains.
Extra source passes, copy calls/control and code placement could offset a
smaller scratch footprint; all are part of the charged experiment.

The [versioned Lean4.19.0 proof](../archives/project_support/proofs/serial_subpanel32_v1/Subpanel.lean)
adds16 checked roots and rechecks the original18. New roots cover the13-subpanel
partition and outer-panel correspondence, packed/source/allocation bounds,
vector coverage, copy readiness, scratch lifetime and preservation of ordered
reduction, plus charged-byte/tile counts. Original inverse/injectivity and
vector-address lemmas are reused. Dependencies are audited with no placeholders;
the last two count theorems have no axioms. The [manual C++ correspondence](../archives/project_support/proofs/serial_subpanel32_v1/cpp_correspondence.json)
does not mechanically verify C++, compiler/ISA, hardware FP32 or performance.

All target source and register-constraint generation, reproduction, compilation,
execution and instruction inspection occurred onECE. [Source reproduction](../archives/experiments/47_serial_subpanel32/ECE_source_reproduction.json)
checks that only `primary_layout` changed in the C++ source, all four arithmetic
headers are byte-identical, and the copy generator only adds support for Width32.
[ECE inspection](../archives/experiments/47_serial_subpanel32/ECE_inspection.json)
finds all four main U4 bodies at87instructions/48FMAs/16YMM with no vector stack
references. Static equality does not identify the cause of any timing change.
Thirty preparation tests passed. An [additive scope correction](../archives/experiments/47_serial_subpanel32/scope_addendum.json)
identifies inherited driver-description tags in the frozen configuration;
actual source dispatch and explicit copy-subpanel fields define this trial.

Run `serial-subpanel32-v1-run-20261031T190900Z-4073995-29602a33`, library
SHA256 `817e0730c9dfd133244d8b586f9cf652e6d9585bf86f5f490a82287a435ed0a6`
variant1 reaches **89.093–89.159%** primary peak. It is **1.591–1.832% slower
than its same-context control** and **1.885–2.101% slower than exact533ab30d#1**
in all six aligned pairs. **Reject serial32 scratch reuse; retain the frozen
baseline.** Signed cycle reductions below are ratios of paired medians;
negative means slower. No runs are pooled.

| Process/backing | Candidate cycles | Versus same-context64 control | Versus exact91% baseline |
|---|---:|---:|---:|
| 1/0 | 1,838,982 | -1.832% | -1.967% |
| 1/1 | 1,837,890 | -1.633% | -1.885% |
| 2/0 | 1,838,034 | -1.591% | -1.968% |
| 2/1 | 1,838,551 | -1.716% | -1.995% |
| 3/0 | 1,837,608 | -1.725% | -2.081% |
| 3/1 | 1,838,469 | -1.673% | -2.101% |

The retained baseline remeasures **90.826–91.015%** in this frame. It still
needs a calculated **4.195–4.394% cycle reduction** to reach95% here; this is
a budget, not a forecast or a sum of event fractions. The hot study makes a
large inner-loop scheduling gain less plausible under favorable conditions.
The native trial rejects the specific smaller-scratch hypothesis. More
copy/control epochs and source passes are plausible competing costs, but
cache/TLB/prefetch, store and placement effects remain unresolved. No advancing
candidate or physical stall improvement is claimed, so no follow-up reprofile
is used to rescue this negative result. It does not prove95% impossible.

Fresh optimized and separate Clang ASan/UBSan gates each pass **24,432 calls
across3,053 shapes**. All **280 numerical checks across35 captures**, including
bias/no-bias, changed input, FP64 and bitwise-original comparisons, precede
**3,465 accepted batches and1,215 output checks**. Three processes, two aligned
backings and separate input+16, seven rotated/reversed rounds, original anchors,
75ms calibration and minimum50ms batches retain the native protocol. All five
independently recomputed CSVs are byte-identical. There are0 short attempts,
0 descheduling flags and0 failed native attempts; minimum thread CPU/elapsed
is0.995687. Every slow sample remains. All130 returned hashes,129 native/raw
pairs and44 source entries including the manifest verify. Raw assembly and
native archives remain onECE.

The descriptive selected frame retains exact controls as follows:

| C/S/O | Six-median peak range | Descriptive selection |
|---|---:|---|
| 256/400/256 | 90.826–91.015% | Exact frozen91% baseline |
| 192/1600/64 | 83.394–83.857% | Exact compact #3 |
| 512/400/256 | 85.245–85.826% | Exact compact #3 |
| 80/400/80 | 82.565–83.085% | Exact layout #3 |
| 384/100/256 | 80.633–82.109% | Frozen working-baseline library #0 |

Candidate90 and95 are **unmet**; retained-baseline90 is **met**,95 **unmet**.
The [predeclared exact-control frame](../archives/experiments/47_serial_subpanel32/predeclared_goal_frame.json)
fails all-five>80 because fixed S100f06d0752#0 spans **79.277–80.939%**.
The descriptive selected frame exceeds80% on all five using the unchanged
S100 algorithm from a different frozen library; it is neither a serial32 gain
nor an adopted policy. Twenty-two full-five frames remain separate.

[Outcome](../archives/experiments/47_serial_subpanel32/outcome.json),
[independent verification](../archives/experiments/47_serial_subpanel32/serial-subpanel32-v1-summary-export-20261031T191745Z/verification.json),
[six paired changes](../archives/experiments/47_serial_subpanel32/primary_subpanel_pair.json),
[five-shape synthesis](../archives/experiments/47_serial_subpanel32/matched_five_shape_synthesis.json),
[cycle budget](../archives/experiments/47_serial_subpanel32/current_full_five_gap.json).
The requested hot-cache study and one optimization experiment are complete.
Baseline configuration/source/binary, historical90% reference, all earlier
evidence, official estimates and production policy remain unchanged. Scientific
metadata is additive; report/supplement TeX/PDF/ZIP retain their checked
through-Step75 scope. Resources are refreshed after source edits. Slides,
rehearsal and human hand-in remain pending; submission_ready=false.

<a id="external-blas-comparison"></a>
## External BLIS/MKL comparison under the unchanged gate

**31 October2026, America/Los_Angeles — implemented onECE, native guarded and
numerically compared, independently reconciled; neither wrapper eligible for timing.**
Run `external-blas-v1-run-20261031T192957Z-4088254-3a8f172f` compares BLIS2.1
(GCC8.5, Haswell, CBLAS enabled, threading disabled) and Intel oneMKL2024.2.2
(official Intel wheel, sequential LP64, one thread). Dependencies live in an
isolated ECE folder; the original target environment and baseline are unchanged.
The MKL wheel matches its published SHA256; dependency archives, versions and
shared-library hashes are recorded. Third-party source/assembly stays onECE.

Both variants use the same owned weights/bias/context and output. Each public
call initializes output from bias, computes row-major `W[O,C]*X[C,S]` through
ordinary SGEMM with alpha1/beta1, then executes SFENCE. Input arrives in the
original layout. Library-internal packing and allocation would be charged in
the call; no converted input persists across calls. Wrapper compilation uses
the recorded GCC8.5 flags. Third-party vendor/build flags are separately scoped.

Fresh optimized and separate Clang ASan/UBSan wrapper gates each pass24,432
calls/3,053 shapes. Guard pages protect original arrays, including inaccessible
original weights/bias after context creation. The sanitizer instruments the
wrapper and guard, not the prebuilt MKL or optimized BLIS internals.

| Library | Numerical checks | Tolerance / FP64 failures | Bitwise-original failures | Eligible timing |
|---|---:|---:|---:|---|
| BLIS2.1 | 140 | 0 | 78 | No |
| MKL2024.2.2 | 140 | 0 | 94 | No |

All280 checks cover all35 captures, bias/no-bias and changed input. With bias,
both libraries fail66/70 bitwise checks; without bias, BLIS fails12/70 and MKL
28/70. These observations establish incompatibility with our ordered-FMA
reference; they do not establish a unique implementation cause or a violation
of either library's own BLAS contract. No tolerance was relaxed and no output
was repaired. The required gate stops the run with exit1 before timing:
**0 batches and no five result CSVs**. Consequently there is no admissible
BLIS/MKL throughput ranking or95% claim from this comparison.

All59 returned hashes,58 native/raw pairs and24 source entries including the
manifest independently verify. The failed native attempt and every numerical
record remain preserved. [Outcome](../archives/experiments/48_external_blas_comparison/outcome.json),
[independent verification](../archives/experiments/48_external_blas_comparison/external-blas-v1-summary-export-20261031T193139Z/verification.json),
[all numerical comparisons](../archives/experiments/48_external_blas_comparison/numerical_compatibility.csv),
[bias breakdown](../archives/experiments/48_external_blas_comparison/bias_compatibility_summary.json).
Keep exact533ab30d#1; this study adds no full-five performance frame and changes
no policy, official estimate or checked report/supplement.

<a id="fused-pack-first-use"></a>
## Fused first-use packing: feasibility and one native trial

**31 October2026, America/Los_Angeles.** After the external comparison, the
[preimplementation hypothesis](../archives/experiments/49_fused_pack_first_use/preimplementation_hypothesis.json)
selects one design inspired by [GEMMFIP](https://arxiv.org/abs/2302.08417), whose
[public implementation](https://github.com/xrq-phys/blis) fuses packing with first
use. This trial preserves our original FP32 order and uses our own kernel.

Within each retained outer64 panel, both variants process16-position micropanels,
giving25 copy/compute epochs. The same-context control copies16 then computes
all42 M6 output groups. The candidate copies each row while computing the first
six output channels directly from the loaded source registers, then computes
the other41 M6 groups from completed scratch. Both perform the final4-channel
cleanup. This isolates fusion against a serial16 control and also compares
against exact533ab30d#1 with its original64-position schedule. The serial16
control is not a promoted baseline.

Both variants copy all409,600 valid input bytes per primary call, allocate the
same98,368-byte workspace and retain M6/U4/fullC/packed6/252+4, bias, ascending
FMA order, streaming alignment guard/cached fallback and per-call streaming
SFENCE. Active scratch is16KiB. Four-row groups remain ascending, while the
fused helper processes two input vectors per row to limit register pressure.
There is no two-buffer overlap, source prefetch, persistent input conversion
or output repair. More source passes/epochs and store/TLB/cache costs can
offset immediate reuse. The first25 M6 tiles have only38,400 ideal arithmetic
cycles, less than the current75–79k95% gap; this is an opportunity estimate,
not a prediction that fusion will achieve95%.

[ECE feasibility](../archives/experiments/49_fused_pack_first_use/ECE_feasibility.json)
observes both fused branches at93instructions/48FMAs/15YMM with no vector stack
references or calls. The actual timed library matches the prototype's SHA256;
its remaining U4 reductions retain87instructions/48FMAs/16YMM with no vector
spills. Static counts establish register feasibility, not speed or stall causes.
All target source/constraint generation, reproduction, compilation, execution
and instruction inspection occur onECE; raw assembly remains there.

The [new Lean4.19.0 model](../archives/project_support/proofs/fused_pack_first_use_v1/Fused.lean) has24 checked
roots and rechecks the original18. It proves25-position-block partition and
outer correspondence, mapping/injectivity/source/output/allocation bounds,
vector coverage and U4 order; copy and compute state steps commute because they
write separate modeled state and read immutable input. Scratch projection,
readiness and lifetime preserve later reads. The accumulator prefix and first/
later ordered-reduction theorems preserve the same generic FMA sequence and bias.
Count and register-budget lemmas are arithmetic models. Dependencies are audited
with no placeholders. The [manual C++ correspondence](../archives/project_support/proofs/fused_pack_first_use_v1/cpp_correspondence.json)
states the ownership assumptions and does not prove compiler/ISA/FP32 hardware
or performance correctness. Native guards/numerics remain separate evidence.

Thirty preparation tests pass. Two initial synthetic analyzer tests failed due
to inherited ablation labels; deriving the pair from this configuration fixes
the new analyzer without changing the kernel or timing protocol. The failed
source/log draft remains in the [preparation evidence](../archives/experiments/49_fused_pack_first_use/preparation/).
[Independent preparation review](../archives/experiments/49_fused_pack_first_use/independent_preparation_review.json)
checks all62 returned preparation hashes and44 source entries including the
manifest. The native full-five results are independently reconciled below.

Run `fused-pack-first-use-v1-run-20261031T193545Z-4090273-9c5fd4da`, library
SHA256 `158ca078df9d169c295c41a0a2127ea86ff540eb44207524c20c6e408ce2a8a7`
variant1 reaches **88.370–88.694%** primary peak. It is **2.629–3.075% slower
than exact533ab30d#1 in all six pairs**. Against the matched serial16 control,
fusion is mixed:0.495% slower to0.228% faster, with five slower pairs and one
faster pair. **Reject this fused first-use design; retain the frozen baseline.**
Signed reductions use ratios of paired medians; negative means slower.

| Process/backing | Candidate cycles | Versus serial16 control | Versus exact91% baseline |
|---|---:|---:|---:|
| 1/0 | 1,854,032 | -0.473% | -2.798% |
| 1/1 | 1,852,694 | -0.107% | -2.873% |
| 2/0 | 1,851,811 | -0.237% | -3.075% |
| 2/1 | 1,850,095 | +0.228% | -2.629% |
| 3/0 | 1,851,397 | -0.495% | -2.895% |
| 3/1 | 1,847,251 | -0.196% | -2.673% |

The exact baseline remeasures **90.842–91.196%** in this frame and still needs
a calculated4.004–4.377% cycle reduction to95%. The serial16 control itself is
2.314–2.863% slower than that baseline. Thus register feasibility and preservation
of arithmetic did not make this schedule effective; immediate reuse does not
consistently recover the serial16 cost. Extra epochs/source passes, stores,
cache/TLB and code/context placement remain competing explanations. These
comparisons are not an exclusive causal decomposition. No physical stall
improvement is claimed and no reprofile follows this nonadvancing candidate.
The result does not prove95% impossible.

Fresh optimized and separate Clang ASan/UBSan gates each pass **24,432 calls
across3,053 shapes**. All **280 numerical checks/35 captures**, including
bias/no-bias, changed input, FP64 and bitwise-original comparisons, pass before
**3,465 accepted batches and1,215 output checks**. The three-process/two-aligned-
backing/separate+16, seven rotated/reversed rounds, original anchors,75ms
calibration and minimum50ms accepted batches remain unchanged. All five CSVs
independently recompute byte-for-byte. There are0 short attempts,0 descheduling
flags and0 native failures in this fused run; minimum thread CPU/elapsed is
0.996312. Every slow sample remains, as do the separate external-library gate
failure and failed synthetic preparation draft. All130 returned hashes,129
native/raw pairs and44 source entries verify; raw assembly/native archives stayECE.

The descriptive selected frame is:

| C/S/O | Six-median peak range | Descriptive selection |
|---|---:|---|
| 256/400/256 | 90.842–91.196% | Exact frozen91% baseline |
| 192/1600/64 | 83.392–83.782% | Exact compact #3 |
| 512/400/256 | 85.682–85.983% | Exact compact #3 |
| 80/400/80 | 82.633–83.744% | Exact layout #3 |
| 384/100/256 | 81.498–81.607% | New library variant1, unchanged S100 path |

Candidate90/95 are **unmet**; retained-baseline90 is **met**,95 **unmet**.
The [predeclared exact-control frame](../archives/experiments/49_fused_pack_first_use/predeclared_goal_frame.json)
fails all-five>80 because fixed S100f06d0752#0 spans **79.101–80.735%**.
Descriptive selection exceeds80% on all five. The new primary fusion does not
execute on S100; that descriptive selection is not a fusion benefit or policy.
Twenty-three complete full-five frames remain separate; the external comparison
adds no timing frame. No results are pooled.

[Outcome](../archives/experiments/49_fused_pack_first_use/outcome.json),
[independent verification](../archives/experiments/49_fused_pack_first_use/fused-pack-first-use-v1-summary-export-20261031T194437Z/verification.json),
[all six pairs](../archives/experiments/49_fused_pack_first_use/primary_fused_pair.json),
[five-shape synthesis](../archives/experiments/49_fused_pack_first_use/matched_five_shape_synthesis.json),
[cycle budget](../archives/experiments/49_fused_pack_first_use/current_full_five_gap.json),
[actual-library ECE inspection](../archives/experiments/49_fused_pack_first_use/ECE_inspection.json).
The requested external comparison, feasibility check and one viable native
trial are complete. All prior observations, baseline configuration/source/binary,
official estimates and production policy remain unchanged. Scientific metadata
adds new scoped records and a second versioned descriptive view; earlier views
and their selection fields remain intact. Checked formal report/supplement
TeX/PDF/ZIP retain their through-Step75 scope. All9 resource exports and537
ZIP source members hash-match after source edits; all10 protected baseline/formal
files remain unchanged. Slides, rehearsal and human hand-in remain separate,submission_ready=false.


<a id="software-pipeline-64"></a>
## Full software pipeline with unchanged64-position packing (Step90)

The user requested an ECE feasibility check and one candidate if feasible, retaining
exact `block_major_input_v1` #1 (`533ab30d…`) as a frozen reference. The
[predeclaration](../archives/experiments/50_software_pipeline_64/study_scope.json)
selects one rotating-register schedule, with no packing or tile sweep. The previous
within-U4 lookahead trials used the older stride80 kernel and did not carry operands
across the backedge; one emitted memory-operand FMAs and the other extra input reads.
The separate serial32 and fused-first-use trials changed readiness granularity.
This experiment retains complete outer64 copying, the original four-row source
traversal and block-major destinations before any compute. It adds no second buffer.

Twelve accumulators leave four of16YMM registers for operands. A naive pipeline
needs17 registers:12accumulators, two current inputs, two next inputs and one weight.
The chosen schedule reuses dying operands. Let L/H hold current low/high input,
Q the current weight and F the remaining slot. After the m2 pair F loads the next
low input. After m5's low FMA, L loads next channel's m0 weight; after m5's high FMA,
Q loads next high input. Roles rotate `(L,H,Q,F) → (F,Q,L,H)`, returning after four
channels. The prologue loads row0;63U4iterations process0–251 and carry252; a
four-channel drain processes252–255, with no row256 reads. All twelve output
chains still apply FP32 FMAs in ascending channel order. Register-only constraints
fix dependencies; actual memory accesses remain compiler-visible intrinsics.

ECE GCC8.5 inspection of both cached/streaming branches gives84instructions,
48FMAs,8input-vector loads and24weight broadcasts per steady U4,16YMM and zero
vector spills, register copies, memory-operand FMAs or calls. The exact frozen
baseline has87instructions, including three register copies. Derived native
register dataflow accounts for six FMA uses per input load and two per broadcast.
Two input loads and one weight cross the candidate backedge, versus none in the
frozen baseline. Input-load-to-first-use instruction distances change from
`6,4,2,2,3,3,5,2` to `12,4,12,4,12,4,16,7`. These are instruction distances, not
cycles. Resident MCA remains24.0014 versus24.0012cycles/U4; both have a24cycle
arithmetic floor. Feasibility establishes a real schedule change and preserved
load count; it does not predict an end-to-end gain or95%.

The [new Lean4.19.0 model](../archives/project_support/proofs/software_pipeline_v1/Pipeline.lean) checks29
new theorem roots and rechecks the unchanged18-root block-major model. It covers
role rotation/distinctness, channel/vector/weight bounds and coverage, guarded
prefetch/drain, carried operand readiness, scratch readiness/lifetime, copy counts
and bias-initialized ordered reduction. All theorem dependencies are audited;
accepted sources contain no proof placeholders. The
[manual correspondence](../archives/project_support/proofs/software_pipeline_v1/cpp_correspondence.json)
links those definitions to the generated source. This is not mechanical C++,
compiler, instruction-semantics, hardware FP32 or performance verification. A
failed first proof elaboration and an inherited synthetic operation-name failure
are preserved; the corrected proof and all30 preparation tests pass.

Native correctness/timing and independent reconciliation are complete. Frozen baseline/config/source, historical90%reference, official
estimates and checked through-Step75 report/supplement remain unchanged.


The complete native run is `software-pipeline-v1-run-20261031T202058Z-4105587-3f57200c`, library SHA256
`c776c3e4e274a48373fa7a0901e1c67f862b918ec1c64cbf9e7ff34784270561`. Both optimized and separate Clang20
ASan/UBSan builds pass24,432 guard calls/3,053 shapes each. All280 numerical
checks over35 captures, including optional bias, changed input, FP64 and
bitwise-original comparisons, pass before timing. The unchanged protocol uses
three processes, two aligned backings, separate input+16, seven rotated/reversed
rounds, original anchors,75ms calibration and minimum50ms accepted batches.
Every one of409,600 valid input-copy bytes, output cleanup and per-call SFENCE
remains charged; workspace stays98,368bytes in both variants.

**Result: reject this candidate.** It reaches **90.353–90.697%** of arithmetic
peak, taking **0.417–0.767% more cycles than its same-context control** and
**0.316–0.735% more than the exact frozen91%baseline**, losing allsix pairs
against both. The frozen baseline measures **90.891–91.149%** in this frame.
The same-context control differs from exactbaseline by−0.100% to+0.041%; it is
not substituted for the exact library. Positive values below mean extra cycles:

| Process/backing | Candidate cycles/call | Own control cycles/call | Exact91 cycles/call | Extra vs own | Extra vs exact91 |
|---|---:|---:|---:|---:|---:|
| 1/0 | 1812873.0 | 1802641.4 | 1801895.6 | 0.568% | 0.609% |
| 1/1 | 1810167.7 | 1801744.5 | 1802026.9 | 0.468% | 0.452% |
| 2/0 | 1813323.6 | 1799513.6 | 1800084.2 | 0.767% | 0.735% |
| 2/1 | 1812153.1 | 1802040.1 | 1802604.9 | 0.561% | 0.530% |
| 3/0 | 1806454.0 | 1798954.9 | 1800754.9 | 0.417% | 0.316% |
| 3/1 | 1806817.6 | 1797452.0 | 1797504.2 | 0.521% | 0.518% |

[Six paired medians](../archives/experiments/50_software_pipeline_64/primary_pipeline_pair.json)
and [independent verification](../archives/experiments/50_software_pipeline_64/software-pipeline-v1-summary-export-20261031T203003Z/verification.json)
recompute allfive CSVs byte-for-byte:3,465 accepted batches/1,215outputchecks,
zero short attempts, zero descheduling flags, minimum threadCPU/elapsed0.995619.
All134 returned hashes and139 native/raw archive pairs verify. Compiler assembly
and MCA instruction reports stay onECE. The first offline intake rejected the
newly retained MCA report suffixes; versioned reviewers extend that whitelist,
leaving the frozen tools unchanged. Both intake failures and the first extraction
are preserved, together with proof/synthetic preparation failures and all samples.

The descriptive selected frame is:

| C/S/O | Six-median peak range | Descriptive selection |
|---|---:|---|
| 256/400/256 | 90.891–91.149% | frozen_working_baseline |
| 192/1600/64 | 83.776–83.969% | frozen_compact_best |
| 512/400/256 | 85.144–85.226% | frozen_compact_best |
| 80/400/80 | 82.609–83.336% | frozen_layout_best |
| 384/100/256 | 80.601–81.559% | frozen_working_baseline |

Both candidate and retained baseline meet90%; neither meets95%. The
[predeclared exact-control frame](../archives/experiments/50_software_pipeline_64/predeclared_goal_frame.json)
fails allfive>80 because fixed S100f06d0752#0 spans79.881–80.659%. Descriptive
selection exceeds80 on allfive; it is not a new production policy. The exact
baseline still needs4.054–4.326% fewer cycles to reach95% in this frame.

What is established is narrower than a physical explanation: the rotation fits,
preserves the read counts and moves input availability earlier, yet whole-call
cycles get worse. Three removed register copies do not reduce either resident
model's24cycle FMA floor. Some weight-load lead distances also become shorter;
changes to dependencies, instruction scheduling and code placement compete with
input lookahead. None is isolated as the cause by this trial. Original copy/cache
costs remain charged. No exclusive stall-time attribution, speedup forecast or
proof that95% is impossible follows. This is one tested schedule, not an
exhaustion of software pipelining. The candidate does not advance, so no reprofile
or physical stall-improvement claim is made.

The61-row inventory and additive scientific records include this24th full-five
frame while retaining every earlier result and frame-selection field. Exact533
baseline/config/source, original90%reference, official estimates, production
policy and checked through-Step75 report/supplementTeX/PDF/ZIP remain frozen.


<a id="pipeline-regression-profile"></a>
## Why the rejected software pipeline is slower: matched profile (Step91)

The exact rejected library `c776c3e4…` is profiled without rebuilding it: variant0
is its compact64 control, variant1 the input-focused pipeline, with the separate
exact frozen `533ab30d…` #1 reference. Both variants share one context/output and
two aligned input backings in each of three processes; reference addresses are
independently mapped. Kernel and frozen tools remain unchanged. New workflows
`matched_stall_profile_v6` and `winner_load_profile_v8` retain their sources and
hashes. Each diagnostic first passes fresh24,432guardcalls/3,053shapes in both
optimized/sanitizer builds and280numerical checks. The failed firstPEBSv7 attempt
also passed those gates, then hit a raw perf-dump UTF8decode error; its archive
and records remain. V8 parses bytes and completes all36passes.

[Counter verification](../archives/experiments/51_software_pipeline_regression_profile/counters/verification.json)
checks648accepted records:12serialized groups of cycles/instructions/oneevent,
threeprocesses/twoalignedbackings/three rotated-reversed rounds. Effective raw
encodings, user/hypervisor exclusions, read format, kernel eventIDs, positive
counts and scheduling ratios verify.75mscalibration/min50ms,allshort/slow/flagged
records retained;0short/0descheduling. Profile counters include the matched
wrapper overhead and are separate from full-five timing. Changes below compare
pipeline to its same-context control acrosssix process/backing medians:

| Observation | Pipeline change | Interpretation / limit |
|---|---:|---|
| Retired instructions | −3.3705% | Fewer instructions do not imply fewer cycles. |
| Retired L1-miss events | +5.784–7.112% | Consistent increase despite unchanged logical reads. |
| Stalls with loads pending | +0.989–2.704% | Supports a load-readiness hypothesis; overlaps other events. |
| L2 demand-read misses | +0.095–0.580% | Small increase; does not identify the affected instruction. |
| Reservation-station stalls | +11.823–240.463% | Strongly placement/process sensitive; not exclusive extra time. |
| MITE-delivered uops | +39.968–77.656% | Absolute median changes about12.4k→19.4k/call; not a time fraction. |
| DSB-delivered uops | −3.521–3.569% | Much of the reduction accompanies fewer instructions. |

Store-buffer stalls, L2-pending stalls, instruction-delivery starvation, total
execution stalls and instruction-cache misses have mixed signs. The native
instruction-density summaries do not establish a particular DSB conflict.
Counters overlap: their changes cannot be summed into a cycle explanation.

[Precise-load verification](../archives/experiments/51_software_pipeline_regression_profile/precise_load/verification.json)
checks13,383samples/36passes, effective event0x1cd/preciseIP2, periods1024/128 and
latency thresholds30/128. All loss/throttle record counts arezero. Corrected
observers identify the actual64KiB compact panel and distinguish allocation
padding; packed coefficients/bias/source ranges are value/hash checked. Separate
library maps are checked against each public function address. Sample classification
and compiler/disassembly inspection occur only onECE; raw traces/instructions stay
there. All53counter,45failedPEBS and451successfulPEBSreturned hashes and all native
archive/raw pairs verify independently.

At threshold30 the pipeline has1,946packed6-weight samples, versus1,739control and
1,521exactbaseline. Per-completed-call weight sample density is **2.966–24.929%
higher than control in allsixcells**, and8.619–41.795%higher than exactbaseline.
Input-copy samples are2,059pipeline/2,066control; scratch samples179/148, with
mixed per-cell density changes. Different pass call counts matter: raw sample
totals alone are not a comparison. Of the1,946pipeline weight samples,1,921 are
main-reduction coefficient broadcasts whose reported data source isLFB/MAB.
That is consistent with reads meeting an in-flight fill, alongside the small
L2demand-miss change; it does not isolate the cause of their latency. At threshold128, pipeline haszero packed6-weight
samples;263of275samples are originalinputcopy. This population is sparse and
separate from threshold30; absence of sampled weights is not absence of long
weight loads. Conditional fractions/densities and latency weights are not actual
miss rates, exclusive CPUtime or predicted speedups.

The defensible diagnosis is that the small whole-call regression accompanies
more load-related pressure and a consistent increase in sampled medium-latency
weight reads, while frontend delivery also changes. It does not uniquely isolate
a physical cause. ECE dataflow shows many later coefficient broadcasts immediately
precede their use while a spare register holds nextinputearly. This supports one
tradeoff experiment: use that register for coefficient lookahead, then load the
nextlowinput later. The [predeclaration](../archives/experiments/52_pipeline_weight_lookahead/preimplementation_hypothesis.json)
selects one schedule, keeping64packing/readcounts/math/output/fence unchanged.
No baseline change, goal result or95impossibility conclusion follows from this
profile alone. [Profile outcome](../archives/experiments/51_software_pipeline_regression_profile/outcome.json).


<a id="pipeline-weight-lookahead"></a>
## One balanced coefficient/input lookahead trial (Step92)

[Predeclaration](../archives/experiments/52_pipeline_weight_lookahead/preimplementation_hypothesis.json)
was written after verified Step91 profiles and before kernel edits. The hypothesis
is to trade some nextinput leadtime for more current-coefficient leadtime under
the measured load/RS pressure. It is an experiment, not an assertion that the
profile isolated a unique bottleneck or predicts95%.

Variant0 in the new library retains the rejected input-focused pipeline;
variant1 preloads weight2/3 into Q/F, then weight4 before consuming3 and weight5
before consuming4. Only after the m4 pair does Q load nextlowinput. After m5low,
L loads nextweight0; after m5high, F loads nexthighinput. Roles rotate
`(L,H,Q,F) → (Q,F,L,H)`, returning after two channels and therefore afterU4.
Prologue row0,63steadyU4iterations and drain252–255 remain, with no row256read.
The original64-position fullcopy/four-row traversal, block-major destinations,
409,600validcopybytes,98,368byteworkspace,M6/fullC/packed6/252+4,bias,ascendingFP32
FMAorder and alignment-guarded streaming/cachedfallback/per-callSFENCE stay fixed.
All other-shape source paths remain unchanged. Separate exact533baseline and
historical90%references plus predeclared other-shape controls remain in the run;
newcontrol and old frozen c776library are distinct binary identities.

The first ECE allocator prototype has95instructions and sixvectorstack references
per main body; it is preserved and never timed. The same schedule is corrected
by explicitly binding only its four operand registers toYMM12–15. Corrected
candidate and control both have84instructions/48FMA/16YMM,8input-vectorloads/
24broadcasts and zero vectorstack references, copies, memory-FMAs or calls in
both output branches. Native dataflow checks six uses per input load and two per
weight broadcast, with two inputs/one weight carried across the backedge.
Later coefficient first-use instruction gaps increase to4; nextlowinput gaps
fall from12 to6 (16→10 across the backedge). These are instruction distances,
not cycles. ResidentMCA is24.0012cycles/U4 for both schedules, no throughput
forecast. Every recurring copy, startup/drain, cleanup store and fence remains
inside the measured public call.

[WeightPipeline.lean](../archives/project_support/proofs/pipeline_weight_lookahead_v1/WeightPipeline.lean)
checks16new roots with pinnedLean4.19.0, rechecking the unchanged29pipeline and
18mapping roots. The extension proves role rotation/distinctness, weight bounds,
coefficient-slot readiness, carried-input/weight readiness, guarded drain and
bias-initialized ordered reduction back to originalinput. All dependencies are
audited with no placeholders. The
[manual correspondence](../archives/project_support/proofs/pipeline_weight_lookahead_v1/cpp_correspondence.json)
links source/constraints to those models; it does not prove C++/compiler/ISA,
hardwareFP32 or performance. All30preparationtests and native feasibility pass.
Source/register-constraint generation, compilation, execution and instruction
inspection occur onECE only; raw compiler assembly/MCA reports stay there.

Native run `pipeline-weight-lookahead-v1-run-20261031T210055Z-4119169-603536b1`
passes fresh24,432guardcalls/3,053shapes each optimized/sanitizer build and all280
numerical checks/35captures, including bias/no-bias, changedinput, FP64 and
bitwise-original comparisons, before timing. Full-five timing and independent
reconciliation are complete below.


**Result: partial recovery, no advancement.** The candidate reaches
**90.663–91.001%** of arithmetic peak. It reduces whole-call cycles
**0.253–0.476% versus the input-focused pipeline control in allsixpairs**,
but is mixed against exact533baseline: **0.420%slower to0.053%faster**, winning
only2of6pairs. Exactbaseline remeasures **90.923–91.069%** in this separateframe.
Retain the frozenbaseline. Positive percentages below mean fewer candidatecycles:

| Process/backing | Candidate cycles/call | Pipeline control cycles/call | Exact91 cycles/call | Reduction vs pipeline | Reduction vs exact91 |
|---|---:|---:|---:|---:|---:|
| 1/0 | 1800424.2 | 1808999.6 | 1801026.0 | +0.474% | +0.033% |
| 1/1 | 1801001.3 | 1806447.5 | 1801963.1 | +0.301% | +0.053% |
| 2/0 | 1802286.7 | 1810900.6 | 1799593.8 | +0.476% | -0.150% |
| 2/1 | 1802327.7 | 1809647.7 | 1799074.0 | +0.404% | -0.181% |
| 3/0 | 1807130.1 | 1811719.7 | 1799571.9 | +0.253% | -0.420% |
| 3/1 | 1806142.4 | 1813774.9 | 1799459.2 | +0.421% | -0.371% |

[Six paired medians](../archives/experiments/52_pipeline_weight_lookahead/primary_weight_pair.json)
and [independent verification](../archives/experiments/52_pipeline_weight_lookahead/pipeline-weight-lookahead-v1-summary-export-20261031T211003Z/verification.json)
recompute allfiveCSVs byte-for-byte:3,465accepted batches/1,215outputchecks,
threeprocesses/twoalignedbackings andseparateinput+16,sevenrotated/reversedrounds,
originalanchors,75mscalibration/minimum50msaccepted batches.0short/0descheduling,
minimumthreadCPU/elapsed0.995631; every slow sample remains. All140returnedhashes
and145native/raw archive pairs verify. The timed library isbyte-identical to the
correctedprototype, SHA256`55c96766c9b613f9f580d557f78e73cb300c7650ac33795a4a3654cb91f7e6d2`.
The [full preparation archive](../archives/experiments/52_pipeline_weight_lookahead/ECE_final_identity.json)
also preserves the spilling prototype/source and raw inspection onECE.

The descriptive selected frame is:

| C/S/O | Six-median peak range | Descriptive selection |
|---|---:|---|
| 256/400/256 | 90.923–91.069% | frozen_working_baseline |
| 192/1600/64 | 83.839–83.992% | frozen_compact_best |
| 512/400/256 | 85.744–85.857% | frozen_compact_best |
| 80/400/80 | 82.705–83.658% | frozen_layout_best |
| 384/100/256 | 82.150–82.333% | frozen_working_baseline |

Candidate and baseline meet90%; neither meets95%. In this frame the
[predeclared exact-control set](../archives/experiments/52_pipeline_weight_lookahead/predeclared_goal_frame.json)
**does meet allfive>80%**, including fixedS100f06d0752#0 at80.679–81.407%.
Descriptive selection also meetsallfive>80. Earlier frames with below80cells
remain unchanged; these are not repeatability guarantees or an adoptedpolicy.
Exactbaseline still requires4.138–4.292% fewer cycles to reach95% here.

Balancing lookahead is useful relative to this rejected pipeline, but does not
establish a new best kernel. The result supports a scheduling tradeoff, with
register binding/code placement also part of the emitted implementation; it does
not uniquely prove which physical stalls changed. No advancing candidate or
post-fix stall-reduction claim is made, so no further candidate reprofile or
parameter sweep follows. The62-row inventory,25th separate full-five frame and
additive descriptive-view revision4 preserve every earlier result/pointer.
Baseline/source/config, original90%reference, officialestimates, productionpolicy
and checked through-Step75 report/supplement remain unchanged.95% remains
unproven, not disproven. [Outcome](../archives/experiments/52_pipeline_weight_lookahead/outcome.json).


<a id="balanced-pipeline-profile"></a>
## Matched profile of the balanced pipeline (Step93)

Exact library55c96766#0(input-focusedcontrol)/#1(balanced) shares onecontext,
output andtwoalignedbackings perprocess; exact533ab30d#1 uses an independently
mapped context/library. Newmatched_stall_profile_v7/winner_load_profile_v9 preserve
older tools. Each firstpasses24,432guards/3,053shapes eachoptimized/sanitizer and
280numericalchecks. [Counterverification](../archives/experiments/53_balanced_pipeline_profile/counters/verification.json)
checks648records/12serializedcycles+instructions+oneeventgroups,effectiveencodings,
attributes/kernelIDs/scheduling,75mscalibration/min50ms,3processes/3rotated-reversed
rounds.0short/0descheduling; allslowrecords remain. OneSBgroup six-cell median
comparison includes10.506%morecycles despite noCPUtime deschedulingflag. It is
preserved, notfiltered orpooled with nativefull-five timing. Counters include
matched wrapperoverhead and overlap rather than partitionCPUtime.

| Observation | Balanced versus input-focused control | Balanced versus exact91baseline |
|---|---:|---:|
| Retired instructions | Nearlyequal steadybody counts | −3.4023% |
| RetiredL1-miss events | +9.263–11.001% | +8.835–13.014% |
| Instruction-delivery starvation | −14.403–19.976% | Mixed |
| Reservation-station stalls | −11.355–66.250% | Mixed |
| Totalexecution stalls | −0.591–4.022% | Mixed |
| MITE-delivered uops | +15.761–33.623% | +31.183–39.414% |

Loadpending/L2pending/storebuffer/RFO/L2readmiss/frontendstarvation changes against
exactbaseline have mixedsigns. DSB-delivered uops fall3.547–3.590% versusbaseline,
alongside fewerinstructions; MITEcounts areabout16.7k/call versus12.3kbaseline,
notthatfraction ofcycles. The balance repairs some costs versus the olderpipeline,
but does not establish that instruction count, loadpending or onefrontend event
explains the residual baselinegap.

[Precise-loadverification](../archives/experiments/53_balanced_pipeline_profile/precise_load/verification.json)
checks13,167samples/36passes atthresholds30/128,periods1024/128,actualevent0x1cd,
preciseIP2,user-only settings andzero loss/throttle/descheduling. Active64KiB
scratch/ownedweights/bias/output/input ranges and separateELFmaps are checked;
classification occursECEonly. All53counter/449PEBSreturnedhashes and53/631native
archive/rawpairs verify. Rawinstructions/PEBSremainECE.

Atthreshold30, balanced has1,666packed6weight samples/185scratch samples versus
1,416/125 forbaseline. After normalizing by completedcalls, weight-density changes
versusbaseline range−10.736%to+50.896%,scratch−18.849%to+125.065%:mixed andsometimes
sparse. Versusinputcontrol,weightdensity−3.776%to+8.851%,also mixed. Atthreshold128,
327of338balanced samples are originalinputcopy; onlyoneweight andthreescratch
samplesoccur. These conditional densities/weights are notmissrates,exclusiveCPUtime
orpredictedgain. [Six-cellpairs](../archives/experiments/53_balanced_pipeline_profile/precise_load_pairs.json).

Recordedvirtualgeometry differsbetweenlibraries: balancedpacked6base is0mod64,
baseline48mod64; bothscratchbases are0mod64,withpageoffsets2048/2880. This alone
cannotassignphysicalcache sets,banks orlatency. Inparticular, ordinaryweight
misalignment doesnot explain why the alreadyaligned candidate fails towin.
[Addressrecord](../archives/experiments/53_balanced_pipeline_profile/address_geometry.json).

The remainingdefensible conclusion is broad: balancing reduces several pressures
versusinputcontrol,but has consistentlymoreL1-miss events thanbaseline andno
uniquelyisolated residualstall. One nextablation changes the scratch cacheline
pairing withoutchanging readcount orschedule. Atphase0,low/highvectors ofchannelk
sharealine; atphase32,high(k)/low(k+1)sharealine, changing the gapbetween accesses
toone line. CPUout-of-order execution/prefetch mayeraseorinvert anybenefit. This
is a measured-cost-motivated address/timinghypothesis, notanasserted bankconflict.
[Predeclaration](../archives/experiments/54_scratch_halfline_phase/preimplementation_hypothesis.json).

<a id="scratch-halfline-phase"></a>
## One32-byte scratch-phase ablation (Step94)

Bothnewvariants call the unchanged balanced M6/U4/fullC computeheader and original
four-row full64block-major packheader. Variant0 uses the original64-aligned
scratchbase;variant1adds8floats/32bytes. This is thesmallestnonzero shift preserving
32bytevectoralignment and flipping the64bytehalfline. Nooffsetsweep,extra
allocation/copy,weightlayout orFMAorder change iscombined. Active64KiB plusshift
fits the unchanged98,368bytescratchallocation. All409,600validinputcopybytes,
startup/drain,252+4cleanup,alignment-guardedNT/cachedoutput andSFENCE staytimed;
last16panel andallnonprimarysourcepaths remain unchanged.

ECE GCC8.5 emits84instructions/48FMA/16YMM with8inputloads/24broadcasts and no
vectorspills,moves,memoryFMAs orcalls inbothoutputbranches. Correspondingphase0/32
main instructionstreams haveidentical canonical hashes after removingPCs/branch
targetlabels, andidentical entrymod64. The copy/callercode anddataaddresses still
differ. ResidentMCA remains24.0012cycles/U4,notaspeedforecast. [Nativeidentity](../archives/experiments/54_scratch_halfline_phase/preparation/prototype-01/native_body_identity.json).

[ScratchPhase.lean](../archives/project_support/proofs/scratch_halfline_phase_v1/ScratchPhase.lean) adds16
checkedLean4.19.0roots fortranslatedmapping/injectivity/coverage/allocation,
vectoralignment/relativecachelinepairing,copyreadiness/padding/lifetime andordered
reduction. Original18mapping/29pipeline/16weight roots recheck unchanged; all
dependencies audited,noplaceholders. [Manualcorrespondence](../archives/project_support/proofs/scratch_halfline_phase_v1/cpp_correspondence.json)
is notmechanicalC++/compiler/ISA/physicalcachemapping/performanceproof. All31
preparationtests andnative feasibilitypass; targetsource/constraint generation,
compilation/execution andinstructioninspection stayECEonly.

Native `scratch-halfline-phase-v1-run-20261031T213535Z-4132496-d10734cd` passes
24,432guards/3,053shapes eachoptimized/sanitizer andall280numerics/35captures,
includingbias/no-bias,changedinput,FP64 andbitwiseoriginal, beforetiming.
Full-five timing andindependent reconciliation are complete below.


**Result: reject the 32-byte shift.** The candidate reaches **90.458–90.654%**
of arithmetic peak. It takes **0.256–0.512% more cycles than its same-context
unshifted balanced control** and **0.355–0.498% more than exact533baseline**,
losing all six pairs against both. The baseline remeasures **90.855–91.019%**
in this separate frame. Positive percentages below mean extra candidate cycles:

| Process/backing | Shifted cycles/call | Phase0 control cycles/call | Exact91 cycles/call | Extra vs phase0 | Extra vs exact91 |
|---|---:|---:|---:|---:|---:|
| 1/0 | 1807304.7 | 1802688.9 | 1800072.5 | 0.256% | 0.402% |
| 1/1 | 1809459.3 | 1801581.1 | 1802048.2 | 0.437% | 0.411% |
| 2/0 | 1810515.3 | 1802792.3 | 1803315.3 | 0.428% | 0.399% |
| 2/1 | 1811217.3 | 1804509.5 | 1802240.5 | 0.372% | 0.498% |
| 3/0 | 1807831.4 | 1799292.2 | 1801433.6 | 0.475% | 0.355% |
| 3/1 | 1808194.5 | 1798983.0 | 1800353.2 | 0.512% | 0.436% |

[Six paired medians](../archives/experiments/54_scratch_halfline_phase/primary_phase_pair.json)
and [independent verification](../archives/experiments/54_scratch_halfline_phase/scratch-halfline-phase-v1-summary-export-20261031T214437Z/verification.json)
recompute all five CSVs byte-for-byte. The unchanged protocol records 3,465 accepted
batches/1,215 output checks, three processes/two aligned backings plus separate
input+16, seven rotated/reversed rounds, original anchors, 75ms calibration and
minimum50ms batches. There are zero short attempts and zero descheduling flags;
minimum threadCPU/elapsed is0.983802 (the predeclared flag threshold is0.98).
Every slow sample remains. All144 returned hashes and149 native/raw pairs verify.
The timed library matches the prototype, SHA256`61fe9f0621dac24eed4c25a32226c55a5f2211c420957a00d8f483c016c87cd6`.
[Full preparation/archive identity](../archives/experiments/54_scratch_halfline_phase/ECE_final_identity.json)
retains native source/inspection and raw assembly/MCA onECE.

The descriptive selected frame is:

| C/S/O | Six-median peak range | Descriptive selection |
|---|---:|---|
| 256/400/256 | 90.855–91.019% | frozen_working_baseline |
| 192/1600/64 | 83.661–84.024% | frozen_compact_best |
| 512/400/256 | 85.437–85.920% | frozen_compact_best |
| 80/400/80 | 82.899–83.438% | frozen_layout_best |
| 384/100/256 | 80.358–82.166% | frozen_90_reference |

Both candidate and retained baseline meet90%; neither meets95%. The
[predeclared exact-control frame](../archives/experiments/54_scratch_halfline_phase/predeclared_goal_frame.json)
fails all-five>80 because fixed S100f06d0752#0 ranges78.721–81.027%. Descriptive
selection meets all-five>80 using the exact old90reference's unchanged S100path.
The previous frame's fixed-control success remains separate; no repeatability or
production-policy claim follows. The baseline needs4.191–4.363% fewer cycles to
reach95% in this frame.

The address translation is safe and the intended cache-line pairing is proved
in the model, but it does not improve performance. Matching compute streams and
read counts help isolate this one address-phase experiment; copy/caller code,
line sharing and actual cache/prefetch effects still compete. No unique physical
cause of the balanced pipeline's residual gap is established. No candidate
advancement, post-fix stall-improvement claim or extra phase sweep follows.
The63-row inventory,26th separate full-five frame and additive descriptive-view
revision5 preserve all earlier results/pointers. Baseline/source/config, original
90%reference, official estimates, production policy and the checked through-Step75
formal report/supplement remain unchanged.95% is unmet, not proved impossible.
[Outcome](../archives/experiments/54_scratch_halfline_phase/outcome.json).

<a id="conv-silu-fusion"></a>

## Primary Conv+bias+SiLU fusion trial

**1 November 2026, America/Los_Angeles. Implemented on ECE, natively validated,
measured and independently reconciled. Neither fused implementation is adopted.**
Run `conv-silu-v1-run-20261102T004958Z-476268-03de3ef4` starts at16:49 PST.
It compares complete C256/S400/O256 Conv+bias+SiLU sequences, not the previous
Conv-only arithmetic-peak objective. Exact retained533ab30d#1 and historical
bd709f01#1 convolution binaries remain byte-identical.

The ECE-generated experiment retains outer64/block16 packing, all409,600 input
copy bytes and ascending full-C FP32 FMA. It tests a fused M6/U4/252+4 epilogue
and one predeclared M5/U4/255+1 alternative with more register space. Separate
controls apply the **same** finite-FP32 SiLU implementation in-place after the
exact frozen convolution or a same-context cached-store convolution. Immutable
setup is excluded; recurring packing, activation, cleanup, output stores and
required fences are timed. The cached control distinguishes fusion from changing
non-temporal stores/fence policy.

Before timing, optimized and separate Clang ASan/UBSan builds each pass24,432
Conv-regression and48,864 composed-operator guard calls across3,053 shapes.
All560 composed checks on35 captures (bias/no-bias, changed inputs) pass the
existing FP64 tolerance and match the separate path bit for bit. The underlying
convolution also matches the exact frozen reference bit for bit. The activation
passes1,396,080 finite-FP32 values, including random finite bit patterns and dense
near-zero/range-boundary samples, under1e-6+1e-6|FP64|; worst scaled error0.177884.
This is tested coverage, not an all-input proof or exact-libm claim.

Three independent processes, two aligned backings plus separate input+16,
seven rotated/reversed rounds, five warmups,75ms calibration and50ms accepted
batches produce **504 batches and1,062 passing output checks**. Zero short or
descheduling-flagged batches; minimum threadCPU/elapsed0.996510. Identical-call
A/A core-cycle changes range−0.109% to+0.122%, a descriptive sensitivity check.
All records remain. Nonprimary validation uses composed fallback paths and does
not establish fusion for those shapes. No full-five frame was added.

| Implementation | Median elapsed time | Six aligned-condition elapsed range | Paired cycle change versus exact separate |
|---|---:|---:|---:|
| Exact retained convolution + separate SiLU |662.929µs|660.349–663.847µs|reference|
| Same-context cached convolution + separate SiLU |667.798µs|665.309–671.112µs|+0.655–0.863%|
| Fused M6/U4 |668.107µs|665.122–670.566µs|+0.539–1.519%|
| Fused M5/U4 |680.254µs|676.618–691.478µs|+2.392–4.753%|

Both fused variants observe higher core cycles than the exact separate reference
in all six aligned conditions. M6 versus the cached separate control is mixed:
−0.243% to+0.858%. M6's exact-reference gaps remain below the predeclared2%
descriptive separation floor, so no strong separated-regression claim follows.
Neither candidate satisfies the advancement rule. Keep the current baseline.

ECE-produced inspection summaries report16YMM for both fused functions and no
vector-stack accesses in their focused main reductions (48/40 FMAs in84/72
instructions). There are3/2 vector-stack accesses elsewhere in the complete
functions. These counts do not establish an exclusive explanation for timing.
No unique cache, scheduling or spill-cost attribution is claimed. Fusion is
feasible and correct within coverage; this trial does not establish a performance
benefit or general impossibility of a better fused design.

The new library is`1c14bc927c62781b7486c2565f0440bead9ab5ed1656b7f0db0a373dc9f40c92`.
The assembly-free package checksum,58 returned-file hashes and66 native/raw
pairs checked onECE are retained with the [collection](../archives/experiments/55_conv_silu_fusion/README.md).
An independent local reviewer recomputes all54 condition medians and30 native
paired ratios and checks all gates/rows. [Verification](../archives/experiments/55_conv_silu_fusion/analysis/verification.json).
Sources, compilation, execution, disassembly and inspection occurred onECE;
raw instructions/native binaries remain there. No detector substitution, new
production policy, baseline promotion or revised Conv-only95% claim follows.
The report PDFs remain unchanged; the source export gains this separate study.


<a id="conv-silu-profile"></a>

## Explaining the fusion trial with unchanged-binary profiling

**1 November2026, America/Los_Angeles.** A separate ECE diagnostic profiles the
exact Step107 library, without changing any kernel. Run
`conv-silu-profile-v1-run-20261102T010734Z-481871` repeats native/sanitizer guards
(24,432 Conv and48,864 composed calls each) and560 numerical checks before three
processes/two aligned backings/three rounds/six verified small counter groups.
All432 records pass duration, output and effective-event/ID/running-time checks;
zero short or descheduling flags. An independent reviewer verifies144 condition
medians and every saved change range. These are diagnostic passes, not another
full-five or replacement504-batch timing frame. One cached separate load-group
median is slower without a descheduling flag; it is retained.

| Fused M6 versus exact retained Conv+separateSiLU | Six aligned-condition event change |
|---|---:|
| Retired instructions |−3.813 to−3.813%|
| Retired load µops |+5.613 to+5.614%|
| Retired store µops |−30.280 to−30.274%|
| Load-pending stall event |+2.166 to+6.998%|
| L1-load-miss event |+0.201 to+4.998%|

The ECE instruction audit finds204 read-only constant-memory operands in the
minimal M6 tile loop covering96 outputs, all outside its main reduction. The
actual timed separate activation loop has no read-only constant operand inside
its loop and six vector stack reads per8 outputs; constants were moved outside
that loop into registers/stack storage. Thus fusion removes an output read/write
pass but the emitted epilogue adds other memory operands. Retired load µops rise
by5.65% even versus the cached separate control. The main reduction itself has
no vector stack access. Register/constant scheduling is a supported contributor;
these observations do not assign an exclusive cycle cost to it.

The original convolution uses non-temporal stores while the fused output uses
cached stores. L2 RFO-miss events are about1,042–1,116/call for exact separate,
6,839–7,152 for fusedM6 and7,211–7,439 for cached separate. FusedM6 is3.75–5.20%
LOWER than cached separate on this event, despite being6.13–6.84times the exact
NT-reference event count. The cached control supports a store-allocation
tradeoff; it does not establish that all the timing gap is caused by stores.
RFO events are not DRAM bytes, and counters overlap.

M5 also sacrifices convolution input reuse. The source schedule performs
25*256*2*(42+1)=550,400 input-vector reads with M6 and
25*256*2*(51+1)=665,600 with M5: **20.93% more logical input-vector reads**,
115,200vectors/3,686,400logicalbytes. Actual total retired load µops rise9.32%
versus exact separate; this total includes other loads and is not the same
quantity as the logical input-read count. The smaller tile therefore obtains
register space at a measurable reuse cost.

The output pass eliminated by fusion is819,200logicalread+writebytes. This is
not a measured DRAM saving. The supported explanation is a tradeoff between
fewer output stores and more operand reads/different cache-allocation behavior;
no unique physical cause or additive CPU-time partition is proved. RS-event
changes are mixed. A useful next experiment would retain the original store
policy and then reduce epilogue constant loads, separately. No such new kernel
was implemented here, and the baseline and original timing conclusions remain
unchanged. [Verified profile and static summaries](../archives/experiments/56_conv_silu_profile/README.md).
