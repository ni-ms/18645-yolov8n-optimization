from pathlib import Path
import json
R=(Path(__file__).resolve().parents[1] / '.project')
# Verified native evidence. This document-authoring script never loads a kernel.
S=[{'title': 'YOLOv8n pointwise convolution',
  'seconds': 20,
  'kind': 'cover',
  'content': {'subtitle': 'FP32 kernel design and implementation',
              'byline': 'Nikhil Sharma\nHow to Write Fast Code I\n29 October 2026',
              'status': 'Native correctness verified. Broader performance selection remains open.'},
  'notes': 'This is my assigned YOLOv8n pointwise contribution. I explain output tiles, register lifetimes '
           'and the compiled loop. The native implementation passed numerical and memory checks. Performance '
           'studies support conditional choices and expose a large input-placement effect on one shape. '
           'Broader placement-aware selection remains open.',
  'sources': 'Local Project 2 handout and submitted proposal in evidence/.'},
 {'title': 'Computation and public contract',
  'seconds': 45,
  'kind': 'scope',
  'content': {'equation': 'Y[o,s] = b[o] + sum_k W[o,k] X[k,s]',
              'lines': ['Assigned channel-mixing kernel, 25 eligible nodes per resolution',
                        'Batch-one FP32 NCHW, 1x1 filter, unit stride and dilation',
                        'Zero padding, one group, optional bias, identity activation',
                        'Independent outputs (o,s), ascending-k dependent FMAs']},
  'notes': 'The proposal assigns pointwise convolution to my contribution, with twenty-five eligible nodes '
           'per resolution. One output mixes input channels at the same position. With S equal to H times W, '
           'the equation is a channel dot product. Outputs at different channels or positions are '
           'independent. Each accumulator depends on its previous k step, and the final store follows the '
           'completed reduction. The public operation accepts contiguous NCHW, row-major weights and '
           'optional bias. Context creation copies weights and bias. Buffers may be unaligned for SIMD, with '
           'normal float alignment and no overlap. Activation remains outside the operation.',
  'sources': 'include/p2.h, src/p2.cpp, evidence/proposal.docx.'},
 {'title': 'Broadwell instruction limits',
  'seconds': 75,
  'kind': 'machine',
  'content': {'rows': [['Instruction', 'Latency', 'Capacity and units'],
                       ['256-bit FMA', '5 core cycles', '2/cycle, ports 0 and 1'],
                       ['Vector load', 'Memory result <=6', '2/cycle, load ports 2 and 3'],
                       ['Memory broadcast', 'Memory result <=7', '2/cycle, load ports 2 and 3'],
                       ['Vector store', 'Data dependence <=5', '1/cycle, store data port 4'],
                       ['Simple / complex LEA', '1 / 3', 'p1/5 / p1'],
                       ['Register CMP / JNE', '1 / unreported', 'CMP: 4/cycle. JNE: port bound 2/cycle']],
              'bottom': '32 FLOP/core-cycle = 2 FMAs x 8 lanes x 2 FLOPs\n'
                        '76.8 GFLOP/s assumes nominal 2.4 GHz'},
  'notes': 'The native environment identifies ECE006 as Broadwell, with sixteen YMM registers, thirty-two '
           'KiB L1 data cache and two hundred fifty-six KiB private L2. CPU four is pinned without reserving '
           'its sibling. FMA has five cycles of accumulator dependence and two issue slots per cycle. Two '
           'pipes times eight lanes times two operations gives thirty-two FLOP/core-cycle. Multiplying by '
           'nominal two-point-four GHz gives seventy-six-point-eight gigaflops per second. This is a '
           'frequency assumption. Memory-latency entries are dependence-test upper bounds. Loads and '
           'broadcasts share ports two and three. Register CMP produces flags in one cycle, with a '
           'quarter-cycle port bound. JNE reads ZF and RIP. Its half-cycle port bound differs from generic '
           'harness measurements, and the source reports no branch latency. Adjacent CMP and JNE can fuse. '
           'Fusion remains a conditional loop-model assumption. Sustained timed AVX frequency remains '
           'unmeasured.',
  'sources': 'https://uops.info/instructions.xml; evidence/broadwell_instructions.json. Intel SKU 92984 '
             'specifications. Intel Optimization Reference Manual vol 2, Haswell/Broadwell chapters.; '
             'docs/loop_control_characterization.md; evidence/loop_control_characterization.json.'},
 {'title': 'Tile dimensions from live values',
  'seconds': 75,
  'kind': 'tiles',
  'content': {'rows': [['Tile M x N', 'FMA chains', 'Minimum YMM', 'Initial bound'],
                       ['2 x 16', '4', '7 / 16', '12.8 FLOP/cycle'],
                       ['3 x 16', '6', '9 / 16', '19.2'],
                       ['4 x 16', '8', '11 / 16', '25.6'],
                       ['5 x 16', '10', '13 / 16', '32.0'],
                       ['6 x 16', '12', '15 / 16', '32.0'],
                       ['4 x 24', '12', '16 / 16', '32.0']],
              'bottom': 'A = M*V, N = 8V, registers = A + V + 1\n'
                        'T per k >= max(A/2, 5, (M+V)/2), before instruction overhead'},
  'notes': 'Let M be output channels and V the number of eight-position vectors per channel. The tile needs '
           'M times V accumulators, V inputs and one streamed broadcast. This gives A plus V plus one at '
           'most sixteen. With five-cycle FMA dependence and two issue slots, ten independent chains can '
           'fill both pipes in the optimistic model. Five-by-sixteen supplies ten chains using thirteen '
           'source live values. Six-by-sixteen supplies twelve using fifteen. Four-by-twenty-four also '
           'supplies twelve but uses sixteen source values. At width sixteen, the register inequality limits '
           'M to six. At width twenty-four, it limits M to four. Taking the maximum of FMA issue, recurrence '
           'and load demand gives the shown bound. Setup, stores, loop work, tails and cache effects remain '
           'outside it. The generator enumerates thirty feasible pairs under this operand schedule, plus '
           'controls for thirty-nine public variants.',
  'sources': 'tools/generate_tiles.py, results/processed/tile_model.csv. Bounds are derived, not measured.'},
 {'title': 'Spatial SIMD in NCHW',
  'seconds': 70,
  'kind': 'lanes',
  'content': {'equation': 'A[m,v][l] holds Y[o+m, s+8v+l]',
              'rows': [['Input channel k', 'lane 0', 'lane 1', '...', 'lane 7'],
                       ['input vector x0', 'X[k,s]', 'X[k,s+1]', '...', 'X[k,s+7]'],
                       ['weight broadcast', 'W[o+m,k]', 'same', 'same', 'same'],
                       ['accumulator update', 'a0 = FMA', 'a1 = FMA', '...', 'a7 = FMA']],
              'lines': ['Two input vectors cover sixteen positions',
                        'Each input vector serves all five output channels',
                        'Each weight broadcast serves both spatial vectors']},
  'notes': 'A SIMD lane represents an independent output position. The first vector covers s through s plus '
           'seven, and the next covers the following eight positions. At one k, two contiguous input loads '
           'serve every output channel in the tile. Each coefficient broadcast updates both vectors for its '
           'channel. Ten accumulator vectors persist across C, with no horizontal reduction. Their lanes '
           'already have final NCHW order. The address identity k times S plus s follows from flattening h '
           'and w, so no input expansion or output transpose is necessary. The address, reduction-induction '
           'and bounds proof establishes direct-layout feasibility. The target witness also passed seventeen '
           'thousand comparisons with zero packed bytes and conversion calls. Layout performance remains a '
           'separate public-call measurement.',
  'sources': 'src/tiles_generated.h direct_5_16; include/p2.h.; '
             'results/collected/suite-target-20261029T024716Z/results/raw/suite-target-20261029T024716Z/layout_proof.json.'},
 {'title': 'Native 5 x 16 register assignment',
  'seconds': 60,
  'kind': 'registers',
  'content': {'rows': [['Role', 'Required vectors', 'Native YMM assignment'],
                       ['Output accumulators', '10', 'ymm3 through ymm12'],
                       ['Input vectors', '2', 'ymm0 and ymm1'],
                       ['Streamed broadcast', '1', 'ymm2']],
              'bottom': '5 x 16 uses 13 YMM. 6 x 16 uses 15 YMM.\n'
                        'Neither reduction loop spills vectors or calls another function.'},
  'notes': 'The source requires ten accumulator vectors, two live input vectors and one streamed coefficient '
           'broadcast. The native binary assigns ymm3 through ymm12 to accumulators, ymm0 and ymm1 to the '
           'adjacent inputs, and ymm2 to the broadcast. Six-by-sixteen extends the accumulators through '
           'ymm14. That gives thirteen and fifteen YMM registers, leaving three and one outside the source '
           'live set. The accumulators persist across C. Inputs and the broadcast register are reused at '
           'each k. Neither reduction loop contains vector stack accesses or calls. Saving general-purpose '
           'registers in the prologue is separate from accumulator spills. A valid stack spill would also be '
           'separate from a buffer overflow, which needs bounds and memory evidence.',
  'sources': 'results/collected/suite-target-20261029T024716Z/build/libp2.disassembly.txt; '
             'results/processed/native_assembly_review.csv.'},
 {'title': 'Full-tile accumulation',
  'seconds': 90,
  'kind': 'code',
  'content': {'code': 'initialize 10 accumulators from bias\n'
                      'for k = 0 .. C-1:\n'
                      '    x0 = load8(X + k*S + s)\n'
                      '    x1 = load8(X + k*S + s + 8)\n'
                      '    for m = 0 .. 4:     // emitted unrolled\n'
                      '        wm = broadcast(W[(o+m)*C+k])\n'
                      '        a[m,0] = FMA(x0, wm, a[m,0])\n'
                      '        a[m,1] = FMA(x1, wm, a[m,1])\n'
                      'store 10 vectors to public NCHW output',
              'bottom': 'Bias initializes the chains. Activation, if present in the graph, follows the '
                        'complete reduction.'},
  'notes': 'Bias initializes ten vectors, with two copies per output channel. A null bias becomes owned zero '
           'bias. For each increasing k, two loads fetch sixteen positions and a broadcast supplies one '
           'coefficient. The generator emits the m dimension as straight-line accumulator updates. The '
           'native k loop advances by one. Input and broadcast registers are replaced each iteration while '
           'the ten accumulator values persist. Each output keeps its own ascending reduction order. At '
           'completion, ten vector stores write NCHW directly. There is no horizontal lane sum or output '
           'rearrangement. Explicit FMA intrinsics fix fused arithmetic even with implicit contraction '
           'disabled. The separate multiply/add controls change arithmetic while keeping the tile fixed. '
           'Activation follows the complete reduction in the graph and stays outside this operation. For '
           'example, lane one of the second vector for channel o plus two produces Y at that channel and '
           'position s plus nine.',
  'sources': 'tools/generate_tiles.py; src/tiles_generated.h; src/p2.cpp. Pseudocode maps directly to the '
             'emitted explicit variables.'},
 {'title': 'Native assembly inspection',
  'seconds': 80,
  'kind': 'assembly',
  'content': {'code': '5 x 16 reduction per k:\n'
                      '2 input loads + 5 broadcasts + 10 vector FMAs\n'
                      '2 pointer adds + CMP + JNE\n'
                      '10 vector stores after all C channels',
              'rows': [['Native property', '5 x 16 / 6 x 16'],
                       ['Compiler and reduction unroll', 'GCC 8.5.0 / one k'],
                       ['True loop instructions', '21 / 24'],
                       ['YMM registers, vector spills, calls', '13 / 15 registers, zero spills/calls'],
                       ['Conditional arithmetic ceiling', '32 FLOP/core-cycle for each']]},
  'notes': 'GCC 8.5.0 builds candidate and source OpenCV at O3, without fast-math and with implicit '
           'contraction disabled. The true five-by-sixteen and six-by-sixteen loops contain twenty-one and '
           'twenty-four instructions, each advancing by one k. The second adds two FMAs and one broadcast '
           'for twenty percent more work. Both also have two pointer adds, CMP and JNE. FMA, recurrence and '
           'loads overlap. Their maximum gives conditional five- and six-cycle bounds, each supporting '
           'thirty-two FLOP/core-cycle. Four-wide delivery with compare/branch fusion does not tighten '
           'these. Startup, stores, tails and cache effects are excluded. The original checker counted '
           'setup, stores and return, producing sixty-two and seventy-four. Reviewed loops and the corrected '
           'checker agree on twenty-one and twenty-four. All thirty-six reviewed functions retain the '
           'declared arithmetic mode without vector stack accesses in reductions. Overfull controls reload '
           'memory operands, tightening their load bounds. Exported-tile timings include wrappers, '
           'initialization and stores.',
  'sources': 'results/collected/suite-target-20261029T024716Z/build/libp2.disassembly.txt; '
             'results/processed/native_assembly_review.csv; '
             'results/analysis/suite-target-20261029T024716Z/compiler_assembly_rechecked.json.'},
 {'title': 'Cleanup preserves the public shape',
  'seconds': 50,
  'kind': 'tails',
  'content': {'rows': [['Dimension', 'Full path', 'Cleanup'],
                       ['Spatial S', 'N=8V positions per full tile', 'Scalar FMA for S mod N'],
                       ['Output channels O',
                        'M complete output channels',
                        '1 x 8 SIMD, then scalar positions'],
                       ['Reduction C', 'All k in increasing order', 'Native 5 x 16 / 6 x 16: unroll one'],
                       ['Packed output channels',
                        'Eight SIMD channels',
                        'Zero-padded weights, discard invalid lanes']],
              'bottom': 'No reduction padding. Small shapes can execute entirely in cleanup.\n'
                        'Useful work remains 2*O*C*S FLOPs.'},
  'notes': 'The driver first executes complete output-channel groups and complete spatial tiles. Spatial '
           'leftovers use scalar FMA. Leftover channels use a one-by-eight vector path, followed by scalar '
           'positions. Bounds follow the exact public dimensions, with no reduction padding. The native '
           'five-by-sixteen and six-by-sixteen k loops advance by one, without an odd-C unroll epilogue. At '
           'O equal to one, both execute the common fallback. At O equal to eighty, five divides evenly '
           'while six leaves two channels, consistent with the two original five-channel wins. This does not '
           'isolate cleanup causality. Packed output pads channels internally and drops extra lanes during '
           'conversion.',
  'sources': 'src/p2.cpp direct and p2_compute drivers; tools/validate.py; results/processed/workloads.csv.'},
 {'title': 'Output-channel SIMD with packing',
  'seconds': 60,
  'kind': 'packing',
  'content': {'rows': [['Choice', 'Direct NCHW', 'Packed channel SIMD'],
                       ['SIMD lanes', 'Eight spatial positions', 'Eight output channels'],
                       ['At each k', 'V input loads, M broadcasts', 'One weight load, P input broadcasts'],
                       ['Output representation', 'Public NCHW', 'Yp[s*Op+o]'],
                       ['Recurring conversion', 'None', 'Input pack and output unpack']],
              'equation': 'Xp[s*C+k] = X[k*S+s]\n'
                          'Wp[(ob*C+k)*8+l] = W[(8*ob+l)*C+k]\n'
                          'Op = 8*ceil(O/8), P = 4 or 12'},
  'notes': 'The packed orientation places eight output channels in each vector. Packed weights make those '
           'coefficients contiguous and persist across calls. Input packing changes channel-major storage to '
           'position-major. At each k, one weight vector serves P spatial positions through scalar '
           'broadcasts. P equals twelve supplies enough accumulator chains with fourteen YMM registers. The '
           'native loop has twenty-eight instructions per k, no vector spill and a scalar stack compare '
           'read. Fourteen reads per k give a conditional twenty-seven-point-four-three load-port ceiling. '
           'Packed output needs conversion back to NCHW on every public call. Public timing includes both '
           'conversions. Prepared math omits them and therefore cannot choose the public layout alone.',
  'sources': 'src/p2.cpp; src/tiles_generated.h; results/processed/layout_comparison.csv; '
             'results/processed/native_assembly_review.csv.'},
 {'title': 'Bounded traversal and working sets',
  'seconds': 60,
  'kind': 'memory',
  'content': {'rows': [['Case or panel', 'Footprint', 'Capacity implication'],
                       ['C=32, panel256', '32 KiB', 'L1 full before weights/output'],
                       ['C=512, panel64', '128 KiB', 'L2 can hold input + current weights/output'],
                       ['C=512, panel256', '512 KiB', 'Exceeds private L2'],
                       ['C=O=32, S=25600', '6.25 MiB active x,w,y,b', 'Whole tensors exceed private caches']],
              'bottom': 'Panel64 versus output-major 5 x 16: 24 wins, 2 losses, 9 ties.\n'
                        'Capacity/reuse motivates the model. Cache-miss causality remains open.'},
  'notes': 'The active working set follows actual x, weights, y and bias storage. The C and O equal '
           'thirty-two layer with twenty-five thousand six hundred positions occupies about '
           'six-point-two-five MiB, above private cache capacity. Panel-major traversal reuses a bounded '
           'input region across output groups. At C five hundred twelve, panel64 input occupies one hundred '
           'twenty-eight KiB. Panel256 input alone occupies five hundred twelve KiB, exceeding private L2. '
           'These capacities motivate traversal controls while holding five-by-sixteen arithmetic fixed. '
           'Original panel64 public timing wins twenty-four shapes, loses two and ties nine against '
           'output-major. Placement remains conditional, and no cache-miss experiment establishes the '
           'mechanism.',
  'sources': 'results/processed/workloads.csv; src/p2.cpp direct(panel); Intel cache model in '
             'evidence/hardware.json.; results/processed/controlled_comparisons.csv.'},
 {'title': 'Actual graph consumers',
  'seconds': 30,
  'kind': 'graph',
  'content': {'lines': ['Concat feeds /model.2/cv2/conv/Conv',
                        'Pointwise output feeds Sigmoid and Mul for SiLU',
                        'Detection-head pointwise outputs feed channel Concat',
                        'DFL pointwise follows Transpose and feeds Reshape'],
              'bottom': 'Shared packed-layout propagation is outside this implementation.\n'
                        'Public calls preserve the captured NCHW boundary.'},
  'notes': 'Actual captured neighbors include Concat, Sigmoid and Mul for SiLU, detection-head channel '
           'concatenation, and DFL transpose/reshape operations. Sharing a packed format would require '
           'compatible implementations for every consumer. That propagation remains unimplemented. The '
           'current public boundary retains NCHW and activation stays after the full reduction.',
  'sources': 'evidence/graph_neighbors.json, generated from verified yolov8n-s320.onnx. Ultralytics v8.3.0 '
             'model source.'},
 {'title': 'Native numerical and memory evidence',
  'seconds': 60,
  'kind': 'results_table',
  'content': {'rows': [['Evidence', 'Recorded result'],
                       ['All 39 variants, FP64 and OpenCV', '90,544 comparisons passed'],
                       ['Optimized guards / separate ASan + UBSan', '64,116 calls each, 411 shapes'],
                       ['Zero-packed-storage witness', '17,000 comparisons, 500 captures'],
                       ['Original locked policy replay', '5,000 isolated-layer cases passed']],
              'bottom': 'Maximum development absolute error: 1.9641e-5\n'
                        'Tolerance: abs(error) <= 1e-4 + 1e-4*abs(reference)'},
  'notes': 'All thirty-nine variants passed ninety thousand five hundred forty-four FP64 and OpenCV '
           'comparisons. The maximum absolute error is one point nine six four one times ten to the minus '
           'five, within the stated tolerance. Coverage includes synthetic boundaries, bias modes, changed '
           'inputs, unaligned buffers, ownership and five hundred captures. Optimized protected pages and a '
           'separate Clang sanitizer build each passed sixty-four thousand one hundred sixteen calls over '
           'four hundred eleven shapes. Direct-only contexts passed seventeen thousand zero-storage '
           'comparisons. The original locked policy passed five thousand isolated-layer replays across one '
           'hundred images per resolution. These do not substitute candidates into the detector or establish '
           'detection quality. A changed policy requires a new locked replay.',
  'sources': 'results/collected/suite-target-20261029T024716Z/results/raw/suite-target-20261029T024716Z/validation.json, '
             'guard_pages.log, sanitizers.log, layout_proof.json, validation_100.json; '
             'results/processed/numerical_errors.csv.'},
 {'title': 'Matched measurement protocol',
  'seconds': 55,
  'kind': 'protocol',
  'content': {'lines': ['35 matched shapes, identical captures and parameters',
                        'Source OpenCV 4.12.0 setInput + forward, plain C++, candidates',
                        'Public packed timing includes recurring input/output conversions',
                        'Three processes, seven rotating batches, 20 ms calibration target',
                        'Tie unless gap exceeds max(2%, both process ranges)'],
              'bottom': 'Median of process medians. All samples retained.\n'
                        'Useful GFLOP/s = 2*O*C*S / elapsed ns.'},
  'notes': 'The matrix contains thirty-five matched captured shapes and forty-four operations. OpenCV '
           'includes setInput and forward through Python return. Candidates include wrappers and recurring '
           'conversions, with preallocated scratch. Loading, graph construction and immutable preparation '
           'stay outside timing. Seven rotating batches repeat in three processes. Calibration targets '
           'twenty milliseconds, but thirteen hundred eleven later batches fell below it. All samples '
           'remain. We use median of process medians and separate contenders only above two percent and both '
           'process ranges. This descriptive rule is not a significance test. Valid hardware user cycles and '
           'elapsed time both include public-call work. Follow-up and probe protocols remain separate.',
  'sources': 'results/collected/suite-target-20261029T024716Z/results/raw/suite-target-20261029T024716Z/repeat-*/samples.jsonl; '
             'results/processed/performance_recomputed.csv; report/native_findings.txt.'},
 {'title': 'Original-run public throughput',
  'kind': 'performance_chart',
  'content': {'categories': ['1',
                             '2',
                             '3',
                             '4',
                             '5',
                             '6',
                             '7',
                             '8',
                             '9',
                             '10',
                             '11',
                             '12',
                             '13',
                             '14',
                             '15',
                             '16',
                             '17',
                             '18',
                             '19',
                             '20',
                             '21',
                             '22',
                             '23',
                             '24',
                             '25',
                             '26',
                             '27',
                             '28',
                             '29',
                             '30',
                             '31',
                             '32',
                             '33',
                             '34',
                             '35'],
              'series': [{'name': 'OpenCV',
                          'values': [2.399095,
                                     2.511805,
                                     33.8836,
                                     32.772827,
                                     36.350892,
                                     31.307275,
                                     38.309487,
                                     46.274237,
                                     47.892837,
                                     48.145683,
                                     43.962215,
                                     52.030795,
                                     53.674988,
                                     51.777221,
                                     52.639,
                                     51.02479,
                                     63.35501,
                                     55.380366,
                                     65.419747,
                                     53.309219,
                                     67.473584,
                                     58.330535,
                                     68.364485,
                                     52.365854,
                                     60.28031,
                                     68.241386,
                                     69.793192,
                                     77.661956,
                                     70.623493,
                                     67.91391,
                                     68.826774,
                                     76.729729,
                                     67.725483,
                                     69.693046,
                                     77.490996],
                          'color': '#143244'},
                         {'name': '5 x 16',
                          'values': [13.705471,
                                     15.999872,
                                     45.64346,
                                     27.116835,
                                     22.839982,
                                     24.198772,
                                     26.631245,
                                     63.060263,
                                     23.981132,
                                     33.83282,
                                     28.591385,
                                     71.041481,
                                     36.348542,
                                     38.182235,
                                     33.811596,
                                     24.311293,
                                     52.928906,
                                     24.625357,
                                     32.886006,
                                     23.115425,
                                     39.363418,
                                     36.812094,
                                     38.19762,
                                     23.881037,
                                     23.601509,
                                     24.251372,
                                     39.365899,
                                     45.83927,
                                     27.211235,
                                     23.191885,
                                     33.215056,
                                     42.418878,
                                     34.78239,
                                     22.170357,
                                     40.450359],
                          'color': '#246b80'},
                         {'name': '6 x 16',
                          'values': [13.857597,
                                     16.11562,
                                     47.116184,
                                     28.359306,
                                     24.595784,
                                     25.252675,
                                     26.823474,
                                     63.979521,
                                     26.569991,
                                     34.73688,
                                     27.727624,
                                     63.647522,
                                     35.822408,
                                     37.425888,
                                     34.541471,
                                     25.646189,
                                     58.472128,
                                     25.873684,
                                     36.275736,
                                     25.22376,
                                     42.598206,
                                     37.906894,
                                     41.726664,
                                     25.196222,
                                     24.083137,
                                     24.1533,
                                     42.54354,
                                     45.594803,
                                     32.174849,
                                     23.082022,
                                     37.062949,
                                     43.135227,
                                     37.812154,
                                     22.216589,
                                     41.186963],
                          'color': '#6b64a6'},
                         {'name': '5 x 16 panel64',
                          'values': [13.113387,
                                     15.166869,
                                     50.177388,
                                     37.490967,
                                     36.134216,
                                     35.648995,
                                     26.670245,
                                     61.991672,
                                     48.957737,
                                     56.760291,
                                     29.613541,
                                     71.328249,
                                     71.837622,
                                     59.691949,
                                     52.36671,
                                     39.79508,
                                     53.989427,
                                     41.454277,
                                     61.505862,
                                     38.555051,
                                     71.387682,
                                     56.738815,
                                     70.720722,
                                     31.126362,
                                     23.132458,
                                     23.963262,
                                     57.789186,
                                     77.517373,
                                     46.143392,
                                     22.8987,
                                     54.338777,
                                     71.592495,
                                     58.74193,
                                     22.190708,
                                     62.922227],
                          'color': '#318568'},
                         {'name': 'Packed12 public',
                          'values': [2.44165,
                                     2.464892,
                                     16.302542,
                                     14.791205,
                                     18.909961,
                                     16.37753,
                                     39.036137,
                                     36.231983,
                                     23.873525,
                                     22.05316,
                                     40.030081,
                                     43.043766,
                                     32.521163,
                                     24.950894,
                                     29.244904,
                                     26.088689,
                                     40.751016,
                                     33.236039,
                                     35.657126,
                                     29.976085,
                                     45.684685,
                                     34.115913,
                                     40.086459,
                                     32.197937,
                                     46.986545,
                                     51.82498,
                                     49.050201,
                                     46.551776,
                                     41.656853,
                                     53.434591,
                                     49.028305,
                                     50.023932,
                                     46.446615,
                                     50.939062,
                                     51.435634],
                          'color': '#b56b29'}],
              'bottom': '35 shapes ordered by C, S, O. C=16..512, S=100..33600, O=1..256.\n'
                        'Placement-conditional medians. Subsequent studies remain separate.'},
  'notes': 'This chart compares complete public calls on the same thirty-five shapes. The horizontal axis is '
           'a shape index ordered by C, S and O. It is not a continuous data-size scale. The source notes '
           'provide the exact mapping. Each point counts two O C S useful operations divided by median '
           'elapsed time. The five series use identical captures. The curves cross because shape, cleanup, '
           'conversion, traversal and placement matter. OpenCV ranges from two-point-four to '
           'seventy-seven-point-six-six gigaflops per second. Panel64 reaches seventy-seven-point-five-two. '
           'Seventy-seven-plus can exceed a base-frequency conversion without violating the arithmetic cycle '
           'ceiling. Some original process ranges are large, reaching about seventy-two percent for panel64. '
           'These plotted medians retain their original protocol and allocation conditions. The following '
           'comparisons apply the declared tie rule, and the later controlled result does not replace this '
           'entire dataset. No fixed variant lies in every original tie set.',
  'sources': 'results/processed/performance.csv, performance_recomputed.csv. Shape index key: 1: '
             'C=16,S=8400,O=1 (s320-i001-n229); 2: C=16,S=33600,O=1 (s640-i001-n229); 3: C=32,S=6400,O=32 '
             '(s320-i001-n006); 4: C=32,S=25600,O=32 (s640-i001-n006); 5: C=48,S=6400,O=32 (s320-i001-n018); '
             '6: C=48,S=25600,O=32 (s640-i001-n018); 7: C=64,S=100,O=64 (s320-i001-n207); 8: C=64,S=400,O=64 '
             '(s320-i001-n192); 9: C=64,S=1600,O=64 (s320-i001-n024); 10: C=64,S=6400,O=64 (s640-i001-n024); '
             '11: C=80,S=100,O=80 (s320-i001-n214); 12: C=80,S=400,O=80 (s320-i001-n199); 13: '
             'C=80,S=1600,O=80 (s320-i001-n184); 14: C=80,S=6400,O=80 (s640-i001-n184); 15: C=96,S=1600,O=64 '
             '(s320-i001-n132); 16: C=96,S=6400,O=64 (s640-i001-n132); 17: C=128,S=400,O=128 '
             '(s320-i001-n049); 18: C=128,S=1600,O=64 (s320-i001-n043); 19: C=128,S=1600,O=128 '
             '(s640-i001-n049); 20: C=128,S=6400,O=64 (s640-i001-n043); 21: C=192,S=400,O=128 '
             '(s320-i001-n114); 22: C=192,S=1600,O=64 (s320-i001-n121); 23: C=192,S=1600,O=128 '
             '(s640-i001-n114); 24: C=192,S=6400,O=64 (s640-i001-n121); 25: C=256,S=100,O=128 '
             '(s320-i001-n089); 26: C=256,S=100,O=256 (s320-i001-n074); 27: C=256,S=400,O=128 '
             '(s320-i001-n068); 28: C=256,S=400,O=256 (s640-i001-n074); 29: C=256,S=1600,O=128 '
             '(s640-i001-n068); 30: C=384,S=100,O=256 (s320-i001-n086); 31: C=384,S=400,O=128 '
             '(s320-i001-n103); 32: C=384,S=400,O=256 (s640-i001-n086); 33: C=384,S=1600,O=128 '
             '(s640-i001-n103); 34: C=512,S=100,O=256 (s320-i001-n096); 35: C=512,S=400,O=256 '
             '(s640-i001-n096)',
  'seconds': 90},
 {'title': 'Original layout and traversal comparisons',
  'kind': 'comparison_table',
  'content': {'rows': [['Matched public comparison', 'First wins', 'Second wins', 'Ties'],
                       ['Best direct / best packed', '24', '6', '5'],
                       ['Packed12 / packed4', '35', '0', '0'],
                       ['Panel64 / output-major 5 x 16', '24', '2', '9'],
                       ['Panel256 / output-major 5 x 16', '18', '1', '16'],
                       ['Panel64 / panel256', '13', '1', '21']],
              'bottom': 'Pack + unpack medians: 10.4%..69.2% of packed public time.\n'
                        'Separately timed phases show scale, without additive attribution.'},
  'notes': 'These original public comparisons use the predeclared variation rule and preserve ties. The best '
           'direct layout wins twenty-four shapes, best packed wins six, and five remain tied. Packed twelve '
           'beats packed four on all thirty-five. Prepared packed math omits recurring conversions and '
           'cannot choose the public layout by itself. Independently timed input-pack and output-unpack '
           'medians sum to ten-point-four through sixty-nine-point-two percent of packed public time. That '
           'describes cost scale, not an additive causal decomposition. Panel64 beats output-major '
           'five-by-sixteen on twenty-four shapes while losing two and tying nine. Panel256 and the '
           'panel-size comparison show more ties. Their capacity/reuse rationale is plausible, but measured '
           'cache misses do not establish it. All rankings remain conditional on placement.',
  'sources': 'results/processed/layout_comparison.csv; results/processed/controlled_comparisons.csv; '
             'report/native_findings.txt.',
  'seconds': 55},
 {'title': '5 x 16 versus 6 x 16',
  'kind': 'tile_results',
  'content': {'rows': [['Study / example', '5 x 16', '6 x 16', 'Decision'],
                       ['Original 35 shapes', '2 wins', '12 wins', '21 ties'],
                       ['C64, S1600, O64', '546.56 us', '493.31 us', '6 x 16'],
                       ['C80, S400, O80', '72.07 us', '80.44 us', '5 x 16'],
                       ['C80, S100, O80', '44.77 us', '46.16 us', '5 x 16'],
                       ['Five-process follow-up', '16 focused shapes', '0 separated', '16 ties']],
              'bottom': 'Follow-up: 24,640 complete rows, all >=50 ms.\n'
                        '555 / 640 public cells retain process ranges above 10%.'},
  'notes': 'The original study separates twelve six-by-sixteen wins and two five-by-sixteen wins with '
           'twenty-one ties. Both five-channel wins have O equal to eighty, consistent with cleanup geometry '
           'but without isolated causality. The long follow-up selected sixteen original shapes with '
           'unstable public timing. It used five processes, longer batches and extra quiet-core diagnostics. '
           'Every one of twenty-four thousand six hundred forty rows is complete, cycle-valid and at least '
           'fifty milliseconds. Every focused five-by-sixteen versus six-by-sixteen comparison still ties. '
           'Five hundred fifty-five of six hundred forty public cells retain ranges above ten percent. In '
           'process five every selected input changes placement by sixteen bytes, and other allocations also '
           'move. This association explains why longer batches alone did not make the allocation conditions '
           'comparable. The original counts remain an original observation. The follow-up cannot supply '
           'replacement counts for the nineteen shapes it did not rerun.',
  'sources': 'results/processed/comparison_5x16_6x16.csv; '
             'results/processed/followup/comparison_5x16_6x16.csv; report/timing_followup_findings.txt.',
  'seconds': 60},
 {'title': 'Controlled input-placement effect',
  'kind': 'alignment_chart',
  'content': {'categories': ['5 x 16', '6 x 16', '5 x 16 panel64'],
              'series': [{'name': 'Input +0 B', 'values': [1.287, 1.238, 0.779], 'color': '#246b80'},
                         {'name': 'Input +16 B', 'values': [1.824, 1.723, 1.154], 'color': '#b56b29'}],
              'bottom': 'C=192, S=1600, O=64. Output fixed at +0 B.\n'
                        'Elapsed increases: 41.7%, 39.1%, 48.2%. Probe copies stay outside timing.'},
  'notes': 'The probe independently controls input and output offsets on one shape, C one hundred '
           'ninety-two, S sixteen hundred and O sixty-four. The native binary, tensor values, context and '
           'backing allocations stay fixed within each process. Input and output views vary by zero or '
           'sixteen bytes modulo sixty-four. At fixed output zero, input plus sixteen slows five-by-sixteen '
           'from one-point-two-eight-seven to one-point-eight-two-four milliseconds, a forty-one-point-seven '
           'percent increase. Six-by-sixteen slows thirty-nine-point-one percent and panel64 '
           'forty-eight-point-two percent. Displayed medians are rounded. Percentages come from the '
           'unrounded source values. All eighteen within-process input contrasts across both output '
           'placements and three processes slow in elapsed time and user cycles. Output-only contrasts '
           'remain unseparated. All two hundred fifty-two checked samples meet duration and cycle checks, '
           'with fixed-condition process ranges one-point-three-three through five-point-seven-six percent. '
           'This confirms input-placement causality on this shape. Address geometry predicts one of two '
           'thirty-two-byte loads crosses a line at the shifted placement. Exact split-load, cache and TLB '
           'attribution remains open. The result does not generalize to every shape. Input-restoration '
           'copies are outside timing, so a recurring alignment copy needs a complete public-cost comparison '
           'before recommendation.',
  'sources': 'report/alignment_probe_findings.txt; '
             'results/processed/alignment_probe/condition_performance.csv and factor_contrasts.csv.',
  'seconds': 80},
 {'title': 'Measured rates and arithmetic peak',
  'kind': 'peak_table',
  'content': {'rows': [['Public implementation', 'Useful GFLOP/s range', 'Max FLOP / user-cycle'],
                       ['OpenCV source', '2.40 .. 77.66', '23.01 / 32 = 71.91%'],
                       ['5 x 16', '13.71 .. 71.04', '21.09'],
                       ['6 x 16', '13.86 .. 63.98', '18.95'],
                       ['5 x 16 panel64', '13.11 .. 77.52', '23.12 / 32 = 72.25%'],
                       ['Packed12 public', '2.44 .. 53.43', '15.87']],
              'bottom': 'Counters include the public call and Python work.\n'
                        'Sustained timed AVX frequency remains unmeasured.'},
  'notes': 'The ranges span different shapes and their endpoints must not be paired as speedup bounds. '
           'Useful arithmetic counts two O C S. OpenCV reaches twenty-three-point-zero-one useful FLOP per '
           'hardware user-core-cycle. Panel64 reaches twenty-three-point-one-two, or '
           'seventy-two-point-two-five percent of the thirty-two arithmetic ceiling. These public boundaries '
           'include Python and wrapper work, and therefore differ from pure reduction-loop utilization. The '
           'hardware counter running ratio is one. Elapsed nanoseconds and measured user cycles remain '
           'distinct. Seventy-seven gigaflops per second can exceed nominal seventy-six-point-eight at base '
           'frequency while remaining below the cycle ceiling. Sustained AVX frequency stays unmeasured. For '
           'one traced representative shape, perf identifies runFastConv, the AVX2 convBlock_F32 path and '
           'packInputData. Other shape families remain outside that specific path attribution.',
  'sources': 'results/processed/performance_recomputed.csv; '
             'results/collected/suite-target-20261029T024716Z/results/raw/suite-target-20261029T024716Z/baseline_trace/perf-report.txt; '
             'report/native_findings.txt.',
  'seconds': 45},
 {'title': 'Supported conclusions and open selection',
  'kind': 'conclusions',
  'content': {'lines': ['Direct NCHW execution needs no intermediate tensor',
                        'Native loops confirm reuse and ascending reductions',
                        'Public layout and tile rankings depend on shape and placement',
                        'The original mixed policy is correctness-tested',
                        'Broader placement-aware selection remains open']},
  'notes': 'Direct spatial SIMD gives a constructive implementation without a materialized intermediate '
           'layout. Native assembly confirms reuse and actual instruction and register counts. Numerical, '
           'guard, sanitizer and replay evidence support their declared coverage. The original policy '
           'selects twenty-seven direct and eight packed shapes. Its replay correctness is established while '
           'placement-independent performance is not. The probe confirms a large input-placement cause on '
           'one shape. The prepared broader placement matrix and copy-plus-kernel comparisons still require '
           'ECE execution. We retain conditional rankings and ties. Detector substitution, detection '
           'quality, activation fusion, shared packed layouts and multicore scaling stay outside this '
           'isolated Conv+bias study.',
  'sources': 'report/native_findings.txt; report/timing_followup_findings.txt; '
             'report/alignment_probe_findings.txt; results/processed/selection.json; '
             'docs/ECE_ALIGNMENT_RERUN.txt.',
  'seconds': 40}]
(R/'report/deck_content.json').write_text(json.dumps(S,indent=2)+'\n')
notes=[];t=0
for i,s in enumerate(S,1):
 end=t+s['seconds'];notes.extend([f"Slide {i}: {s['title']} ({t//60}:{t%60:02d}-{end//60}:{end%60:02d})",s['notes'],'Sources: '+s['sources'],'']);t=end
(R/'report/speaker_notes.txt').write_text('\n'.join(notes)+'\n')
print(len(S),'slides, planned',t,'seconds')
