# The project end to end: a fast 1×1 convolution for YOLOv8n

This document explains, from first principles, everything the 1×1 convolution work did. It covers:

- the problem;
- the machine;
- how the sequential kernel is built, and why each piece is the way it is;
- every data layout and conversion;
- the loop and reduction ordering;
- the optimizations that were kept and the ones that were rejected;
- how the work was parallelized with OpenMP and measured.

Terms are defined where they first appear and collected again in the [glossary](#13-glossary) at the end.

Sources: the code in `code/optimized/` and `code/openmp/`, the milestone report (`report/report.tex`), the Project 4 report (`report/project4_final/final_1x1.tex`), the experiment log (`docs/findings.md`) and the timeline (`status.md`). Numbers are copied from those records, and the record each comes from is named. When a cause was never isolated by measurement, this document says so.

---

## Contents

1. [The problem](#1-the-problem)
2. [The machine and its peak](#2-the-machine-ece006-and-its-peak)
3. [The core idea: outer products in registers](#3-the-core-idea-outer-products-in-registers)
4. [Choosing the register tile (why 6×16)](#4-choosing-the-register-tile-why-616)
5. [The microkernel, line by line](#5-the-microkernel-line-by-line)
6. [Data layouts and conversions](#6-data-layouts-and-conversions)
7. [Loop order, blocking and the full sequential call](#7-loop-order-blocking-and-the-full-sequential-call)
8. [Ordering, exactness and compiler flags](#8-ordering-exactness-and-compiler-flags)
9. [How we got from 68% to 91%: the optimization journey](#9-how-we-got-from-68-to-91-the-optimization-journey)
10. [SiLU and fusion](#10-silu-and-fusion)
11. [Parallelizing with OpenMP](#11-parallelizing-with-openmp)
12. [How everything was measured and tested](#12-how-everything-was-measured-and-tested)
13. [Glossary](#13-glossary)
14. [Where things live](#14-where-things-live)
15. [Next steps, and what more time would buy](#15-next-steps-and-what-more-time-would-buy)

---

## 1. The problem

### 1.1 What a 1×1 convolution computes

YOLOv8n is a small object-detection neural network. Many of its layers are **1×1 convolutions**, also called **pointwise convolutions**. A normal convolution slides a k×k window over the image. A 1×1 convolution has a window of a single pixel, so it never looks at neighbouring pixels. At each pixel it **mixes the channels**: every output channel is a weighted sum of all the input channels at that same pixel, plus a bias.

Notation used throughout:

| Symbol | Meaning |
|---|---|
| `C` | number of input channels |
| `O` | number of output channels |
| `S` | number of spatial positions, `H × W` (for example 20×20 = 400) |
| `X[k, s]` | input value at channel `k`, position `s` |
| `W[o, k]` | weight from input channel `k` to output channel `o` |
| `b[o]` | bias of output channel `o` |
| `Y[o, s]` | output value |

The operation is

```
Y[o, s] = b[o] + Σ_{k=0}^{C-1} W[o, k] · X[k, s]
```

Written as matrices, this is exactly **matrix multiplication**: `Y (O×S) = W (O×C) · X (C×S)`, plus a bias added to every column. A 1×1 convolution *is* a GEMM (general matrix–matrix multiply), so the same ideas that make matrix multiply fast apply here.

Every output `Y[o, s]` is an independent **dot product** of length `C`. That independence is what makes vectorizing (SIMD) and parallelizing (OpenMP) possible.

### 1.2 Storage format: NCHW, FP32

Tensors are stored in **NCHW** order (batch, channel, height, width). With batch 1, the input is `C` rows, and each row holds the `S` positions of one channel, contiguous in memory:

```
address of X[k, s] = k·S + s        (in floats)
address of Y[o, s] = o·S + s
address of W[o, k] = o·C + k        (weights are O rows of C)
```

The important consequence: **consecutive spatial positions of one channel are adjacent in memory.** So 8 neighbouring positions can be loaded with one vector instruction. No im2col or other rearrangement is needed for correctness, because a 1×1 convolution has no overlapping windows.

All values are **FP32** (32-bit IEEE floats). The public interface (`p5_run`, `ParallelConv::run`) takes NCHW in and returns NCHW out. Any internal rearrangement must be done, and paid for, inside the call.

### 1.3 The five workloads

The milestone study benchmarked 35 distinct 1×1 shapes captured from YOLOv8n inference on COCO val2017 images. The final work concentrates on five representative shapes:

| Workload `C/S/O` | Spatial grid | Useful FLOP `2·C·S·O` | Input | Weights | Output | Notes |
|---|---|---|---|---|---|---|
| **256/400/256** (primary) | 20×20 | 52.4 M | 400 KiB | 256 KiB | 400 KiB | The shape everything was tuned for |
| 192/1600/64 | 40×40 | 39.3 M | 1.17 MiB | 48 KiB | 400 KiB | Many positions, few outputs |
| 512/400/256 | 20×20 | 104.9 M | 800 KiB | 512 KiB | 400 KiB | Largest; weights exceed L2 |
| 80/400/80 | 20×20 | 5.1 M | 125 KiB | 25 KiB | 125 KiB | Tiny: about 57 µs on one core |
| 384/100/256 | 10×10 | 19.7 M | 150 KiB | 384 KiB | 100 KiB | Only 100 positions; awkward tails |

**FLOP** means floating-point operations. One multiply-add counts as 2 FLOP, which is where the factor of 2 comes from. Only these "useful" convolution FLOP are counted. Extra work such as packing, or padding lanes that compute garbage, is never credited.

**Arithmetic intensity** is FLOP per byte moved. For C256 it is about 52 M FLOP / ~1 MB ≈ 50 FLOP/byte, and everything fits in the 25 MiB L3 cache. These kernels are therefore **compute-bound**: the limit is how fast the core can do FMAs, not memory bandwidth. That is why the goal was stated as **a percentage of arithmetic peak**.

---

## 2. The machine (ECE006) and its peak

### 2.1 Hardware

**ECE006** has two Intel Xeon E5-2640 v4 processors (microarchitecture: **Broadwell**, 2016) at a nominal 2.40 GHz:

- **2 sockets × 10 cores**, with 2 hyper-threads per core: 40 logical CPUs.
- **2 NUMA nodes**, one per socket. On this machine, even CPU numbers are on node 0 and odd numbers on node 1. CPUs 20–39 are the hyper-thread siblings of 0–19.
- Per core: 32 KiB **L1D** (level-1 data cache) and 256 KiB **L2**. Per socket: 25 MiB shared **L3**.
- **AVX2 + FMA3** instruction sets. There is no AVX-512.
- **16 YMM registers** per core. Each is 256 bits wide and holds **8 FP32 values** ("8 lanes").
- Compilers: GCC 8.5 for every timed build, and Clang 20 for the sanitizer builds.

### 2.2 The instructions that matter

| Instruction (intrinsic) | What it does | Latency | Throughput |
|---|---|---|---|
| `vfmadd…ps` (`_mm256_fmadd_ps`) | `a = x·w + a` on 8 lanes: one **FMA** (fused multiply-add) | **5 cycles** | **2 per cycle** (ports 0 and 1) |
| `vmovups` load (`_mm256_loadu_ps`) | Load 8 consecutive floats | ≤6 | 2 per cycle, shared with broadcasts (ports 2 and 3) |
| `vbroadcastss` (`_mm256_set1_ps` from memory) | Load one float and copy it into all 8 lanes | ≤7 | Shares the 2 load ports |
| `vmovups` store / `vmovntps` (`_mm256_stream_ps`) | Store 8 floats (normal or **non-temporal**) | — | 1 per cycle |

- **Latency:** how many cycles until the result can be used by a dependent instruction.
- **Throughput:** how many such instructions can *start* per cycle when they are independent.
- **Ports:** the execution units the scheduler sends micro-ops (µops) to. Broadwell has two FMA ports (0 and 1) and two load ports (2 and 3).

### 2.3 The peak

```
8 lanes × 2 FLOP per FMA lane × 2 FMAs per cycle = 32 FLOP per cycle per core
32 FLOP/cycle × 2.4 GHz = 76.8 GFLOP/s per core (nominal)
```

The project always quotes peak **per cycle**, and measures **core cycles** with hardware performance counters instead of wall-clock time:

```
percent of peak = useful FLOP / (32 × measured core cycles per call)
```

Why cycles: the CPU's **Turbo Boost** raises the clock above 2.4 GHz (up to 3.4 GHz) by an amount that depends on temperature and on how many cores are busy, and it was never measured directly. A one-thread run reaches 84–97 GFLOP/s, which is *above* the "76.8 GFLOP/s peak". That is impossible at 2.4 GHz and simply means turbo was active. Counting cycles makes the percentage independent of clock speed.

**Worked example (primary).** 52,428,800 FLOP at 91.019% → 52,428,800 / (32 × 0.91019) = 1,800,072 cycles per call. The arithmetic floor, at 100%, is 1,638,400 cycles. Reaching 95% would need 1,724,632 cycles, which is about 4.2–4.4% fewer than now.

### 2.4 The two consequences that drive the whole design

1. **Latency × throughput = 10.** An FMA takes 5 cycles and two can start every cycle, so 5 × 2 = **10 independent FMAs must be in flight** at all times to keep both FMA units busy. A single accumulator would stall for 5 cycles between updates. The kernel therefore needs **at least 10 independent accumulator chains.**
2. **Two loads per cycle versus two FMAs per cycle.** Every FMA needs operands. If the kernel needed one fresh load per FMA, the load ports would saturate at the same rate as the FMA ports, with nothing to spare. Operands must be **reused from registers**: one loaded value has to feed several FMAs.

---

## 3. The core idea: outer products in registers

Look at the computation for a small block of outputs: `M` output channels × `N` spatial positions. For one input channel `k`:

```
for each m in 0..M-1, for each n in 0..N-1:
    Y[o+m, s+n] += W[o+m, k] · X[k, s+n]
```

This is an **outer product**: a column of `M` weights times a row of `N` inputs gives an `M×N` block of updates. Repeating it for every `k` from 0 to `C−1` accumulates the full dot products.

The vectorized form, with `N = 16` positions in two vectors of 8:

- Load the input row `X[k, s..s+15]` as **two vectors**, `x0` (positions 0–7) and `x1` (positions 8–15). This is cheap because NCHW makes those 16 floats contiguous.
- For each of the `M` output channels, **broadcast** the single weight `W[o+m, k]` into a vector `q`.
- Do `acc[m][0] += x0 · q` and `acc[m][1] += x1 · q` (two FMAs).

The **SIMD lanes run over spatial positions**, and the **output channels are unrolled across registers**. The accumulators `acc[m][v]` stay in registers for the entire `k` loop and are written to memory once, at the end.

Reuse in this scheme:

- each input vector feeds `M` FMAs (one per output channel);
- each broadcast weight feeds `V = N/8` FMAs (one per spatial vector);
- each output is stored once, after all `C` updates.

There is **no horizontal reduction** (adding the lanes of one vector together), because each lane is a different output. That keeps the inner loop to pure FMAs plus loads.

---

## 4. Choosing the register tile (why 6×16)

A **register tile** (or **microkernel tile**) `M × N` is the block of outputs held in registers at once. With `V = N/8` vectors per channel, the constraints are:

| Constraint | Formula | Reason |
|---|---|---|
| Enough independent chains | `M·V ≥ 10` | Hide the 5-cycle FMA latency on 2 ports (§2.4) |
| Fit in registers | `R = M·V + V + 1 ≤ 16` | `M·V` accumulators, `V` input vectors and 1 broadcast weight, at the same time |
| Loads keep up | `(M + V)/2 ≤ M·V/2`, which is `M + V ≤ M·V` | Per `k`: `V` loads plus `M` broadcasts on 2 load ports must fit in the `M·V/2` cycles the FMAs take |

Trying the smallest useful `V = 2` (`N = 16`):

| Tile | Accumulators | Registers `R` | Loads per k | FMA cycles per k | Verdict |
|---|---|---|---|---|---|
| 4×16 | 8 | 11 | 6 → 3 cycles | 4 | Only 8 chains: **latency-bound**, at most 80% |
| **5×16** | 10 | 13 | 7 → 3.5 cycles | 5 | Feasible, exactly 10 chains |
| **6×16** | 12 | **15** | 8 → 4 cycles | 6 | Feasible, more reuse |
| 7×16 | 14 | 17 | — | — | **Does not fit** in 16 registers |

`V = 1` (8 positions) would need `M ≥ 10` and then loads would be tight. `V = 3` (24 positions) would need `R = 3M + 4 ≤ 16`, so `M ≤ 4` with 12 accumulators, which reuses each input vector only 4 times.

**6×16 was chosen as the primary tile.** It holds 96 outputs in 12 accumulators, uses 15 of the 16 registers for one reduction step, does 192 FLOP per `k` in an ideal 6 cycles (exactly 32 FLOP/cycle), and reuses each input vector 6 times. 5×16 has the same theoretical ceiling but less reuse. It is kept for workloads where `O` divides by 5 better (C80, C384), and a 5×16 variant also measured better on some shapes.

### Alternatives that lost, and why

- **12 channels × 8 positions** (`M=12, V=1`). This fits in 14 registers, but the compiled loop had 15 reads per `k` (including two scalar stack reloads). That limits it to 192/(15/2) = 25.6 FLOP/cycle, or 80%. A packed 12×8 variant with 14 reads was bounded at 85.7% before its layout conversions were even counted.
- **12×12** needs at least 18 accumulators, so it cannot fit.
- **Output channels in the SIMD lanes** ("orientation" study, step 41). Tiles of 16 or 24 output channels × 6 or 4 positions were built and measured over the full operator. They reached 60% on the primary shape against 89% for the retained tile, because of extra weight re-reads and the transpose back to NCHW. The idea was kept for exactly one place: the 4-position tail of S100 (§7.4).
- **A "weight-held" 3×32 schedule.** Its register plan fit on paper, but the compiler emitted memory-operand FMAs, giving 15 loads per 192 FLOP. It was rejected.

---

## 5. The microkernel, line by line

The retained compute template is `fixed_tile<M, Packed, U, C, XS, YS, PF, First, Stream>` in `code/optimized/fixed_tiles.h`. For `M = 6` and `U = 4` it looks like this (one of the four unrolled steps shown):

```cpp
// 12 accumulators: a{m}_{0|1} = output channel m, positions 0-7 | 8-15
__m256 a0_0 = First ? _mm256_set1_ps(b[0]) : _mm256_loadu_ps(y + 0*YS + 0);
...                                                   // a0_1 ... a5_1
for (int k = kb; k < ke; k += U) {
    // step k+0 (steps k+1, k+2, k+3 are identical with the next row)
    __m256 x0 = _mm256_loadu_ps(x + (k+0)*XS + 0);    // input positions 0-7
    __m256 x1 = _mm256_loadu_ps(x + (k+0)*XS + 8);    // input positions 8-15
    __m256 q  = _mm256_set1_ps(w[(k+0)*6 + 0]);       // broadcast W[o+0, k]
    a0_0 = _mm256_fmadd_ps(x0, q, a0_0);
    a0_1 = _mm256_fmadd_ps(x1, q, a0_1);
    q = _mm256_set1_ps(w[(k+0)*6 + 1]);               // broadcast W[o+1, k]
    a1_0 = _mm256_fmadd_ps(x0, q, a1_0);
    a1_1 = _mm256_fmadd_ps(x1, q, a1_1);
    ...                                               // m = 2..5
}
_mm256_stream_ps(y + 0*YS + 0, a0_0);  // or _mm256_storeu_ps, see Stream
...
```

The template parameters:

| Parameter | Meaning | Why it is a compile-time constant |
|---|---|---|
| `M` | Output channels in the tile (5 or 6) | Picks the register plan |
| `Packed` | Read weights from the packed layout `w[k*M + m]` (§6.2) instead of row-major `w[m*C + k]` | Contiguous weight reads |
| `U` | **Unroll factor**: reduction steps per loop iteration (1, 2 or 4) | Fewer loop-control instructions; better scheduling |
| `C`, `XS`, `YS` | Channel count, input row pitch, output row pitch | Turns address arithmetic into constant offsets |
| `PF` | Software-prefetch weights 16 rows ahead | Tested; **off** in the retained kernel |
| `First` | Start accumulators from the **bias** (`true`), or from the partial sums already in `y` (`false`) | Allows splitting the `k` loop into chunks (§7.3) |
| `Stream` | Use non-temporal stores | §7.5 |

**`if constexpr` specialization.** Every workload calls the template with its exact `C/S/O`, so the compiler generates a separate, fully constant version for each. The fixed-shape study that introduced this specialization moved the primary from about 85.8% to 88.1–88.5% (§9).

**What the compiler emitted** (generated and inspected on ECE only, per project rule). One U4 iteration of the retained loop is **87 instructions: 48 FMAs, 8 input loads, 24 broadcasts and 3 register moves, using all 16 YMM registers with no spills to the stack and no calls.** LLVM-MCA, a static pipeline model, predicts 24.0 cycles per U4 iteration against the arithmetic floor of 24 cycles (48 FMAs ÷ 2 per cycle). The hot loop is essentially at peak. A "hot-cache" microbenchmark, with data already in cache and no packing, measured the loop at **97.6–98.5% of peak**. The remaining ~9% in the full call is outside this loop (§9.4).

**Unroll choice.** U1, U2, U4 and U8 were compared on the primary. Against U2, U4 took 0.42–0.64% fewer cycles, U1 0.27–0.59% more, and U8 0.39–3.1% more. U4 was kept. The other workloads use U2 (C192, C512, C80) or U1 (C384), whichever measured best in their own studies.

---

## 6. Data layouts and conversions

A **layout** is the order in which a tensor's elements sit in memory. **Packing** means copying data into a different layout that suits the kernel. Packing costs time, so it pays off only if the kernel then runs enough faster. The project packs **weights once** (at construction, not timed) and **input on every call** (timed). Output is written **directly in NCHW**.

### 6.1 Input stays NCHW at the interface

The kernel *could* read the NCHW input directly: row `k` of the tile starts at `x + k·S + s`. This "direct" variant exists. In a controlled test it was **3.0–3.25% slower** than packing (step 50), even though packing is extra work. In the direct form, each step reads one row 1,600 bytes (S = 400 floats) further on, so a 16-position tile walks 256 widely spaced rows. A packed copy makes the tile's input compact and aligned. The measured result was clear; the exact cache or TLB mechanism was not isolated.

Two other early findings explain why packing into owned, aligned scratch is worth it:

- **Input alignment matters a lot.** Shifting the input pointer by 16 bytes made C192 kernels 39–48% slower (step 12).
- **Copying a misaligned input into aligned storage paid for itself**, cutting total latency 23–29% including the copy (step 13).

### 6.2 Weight packing (done once, at construction)

Original weights are row-major `W[o, k]` at `o·C + k`. The tile needs, for each `k`, the `M` weights of its channel group, one after another. The packed layout groups `M` output channels and interleaves them per `k`:

```
wp6[(g·C + k)·6 + m] = W[6g + m, k]       g = group index, m = 0..5
```

```
original W (row-major):          packed wp6 for group g:
row 6g+0: w00 w01 w02 ...        k=0: w00 w10 w20 w30 w40 w50
row 6g+1: w10 w11 w12 ...        k=1: w01 w11 w21 w31 w41 w51
row 6g+2: w20 w21 w22 ...        k=2: w02 w12 ...
 ...                             (24 bytes per k, read in order)
```

The tile's 6 broadcasts for step `k` read 24 consecutive bytes, and step `k+1` continues right after. The whole group is one sequential stream of `6·C` floats: 6 KiB for C = 256.

Variants of the same idea: `wp5` (5-channel groups, for C80 and C384) and `wp8` (8-channel groups, used only by the C384 spatial tail, §7.4). Only *complete* groups are packed. Leftover channels (for example the last 4 of 256 = 42×6 + 4) are computed from the original row-major copy `w`.

The packed weights for C256 come to 252 KiB, about the size of L2. A hot-cache experiment compared re-reading one 6 KiB group with cycling through all 42 groups (252 KiB). The difference was only **0.5–1.1%** (step 86). Streaming the weights from L2 is cheap, and was not the main remaining cost.

### 6.3 Input packing, version 1: padded panel (stride 80)

This is used by C192, C512, C80 and C384, and was the primary's layout up to the 90% kernel.

The input is processed in **panels** of 64 spatial positions. Each panel is copied into a scratch buffer with a **row pitch** (stride, `XS`) of **80 floats** instead of 64:

```
packed[k·80 + s] = X[k, p0 + s]          s = 0..63 (positions 64..79 unused)
```

```
scratch (one row per input channel, 80-float pitch):
k=0: [ s0 ............ s63 | pad×16 ]
k=1: [ s0 ............ s63 | pad×16 ]
 ...  C rows
```

Why 80 and not 64: on the primary, a pitch of 64 was **4.4–6.4% slower** and 96 was **6.8–8.6% slower** than 80 (step 45). Earlier, changing the pitch from 64 to 80 was one of the three changes that moved the primary from about 79% to 85.5%. A pitch of 64 floats (256 bytes) maps every row to a repeating small set of cache sets, which is a common cause of cache conflicts. That was the hypothesis. The measurement shows the effect; it does not prove the mechanism.

### 6.4 Input packing, version 2: block-major (the retained primary layout)

This is used for the primary shape only, and is the change that took the primary from about 90% to **91.2–91.4%**.

Within each 64-position panel, the scratch is reorganized so that each **16-position block** is fully contiguous across all `C` channels:

```
Xp[ (s/16)·C·16 + k·16 + (s mod 16) ] = X[k, p0 + s]
```

```
block-major scratch for one 64-position panel (C = 256):
block 0 (positions 0-15):   k=0 [16 floats] k=1 [16 floats] ... k=255 [16 floats]   = 16 KiB
block 1 (positions 16-31):  k=0 [16] ... k=255 [16]                                  = 16 KiB
block 2, block 3 ...                                                                 (64 KiB total)
```

Why this is good:

- One `k` row of a block is 16 floats = **64 bytes = exactly one cache line**, aligned. The tile reads one full line per reduction step.
- A whole 16×C block (16 KiB) is **one contiguous stream** that fits in the 32 KiB L1D. The tile walks it from start to end, which is the easiest pattern for the hardware prefetcher.
- The tile's row pitch becomes `XS = 16`.

Measured: **1.1–1.4% fewer cycles** than the same code with the stride-80 layout, in all six process/backing pairs. Hardware counters in the new layout showed L1 load-miss events down 21–22%, L2 demand misses down 17–21%, and RFO misses down 58–60%. These support "better data delivery" but do not prove which effect causes the speedup.

The layout's address mapping (bijective, in bounds, covering every element) and its ordered-reduction property were also **proved in Lean 4**, a proof assistant, with 18 theorems. The proof covers the mathematical model, not the compiled code. Native tests cover the code.

### 6.5 How the copy itself is written

`pack_four_rows` and `pack_block_major` (`code/optimized/pack_tiles.h`) copy **four channel rows at a time**. They issue 8 vector loads (4 rows × 16 floats) before any of the 8 stores. An empty `asm volatile` with the 8 registers as operands is a **compiler barrier**: it stops GCC from interleaving each load with its store. Having many loads outstanding at once gives more memory-level parallelism. This "same-layout copy" change gained a small **0.08–0.32%** (step 51).

The copy is still the largest non-FMA cost. Instrumented timing measured it at about **77–80 thousand cycles per call**, about 4.3% of the call (step 84). That is roughly the gap between 91% and 95%.

### 6.6 Output

The output is written straight into NCHW `y` from the accumulators. There is no output packing. Rows are `YS = S` floats apart. The only exception is the C384 spatial tail, which builds its 4-position block in a small temporary and then scatters it (§7.4).

### 6.7 Layouts elsewhere (for comparison)

- **OpenCV** (the baseline) packs its own input for an AVX2 block kernel (`runFastConv` → `convBlock_F32`).
- **The team's row kernel** (§11.13) uses a channel-blocked layout `[C/8][H+2][W+2][8]`. It is similar to NCHW8c: 8 channels sit in the 8 lanes, and a zero border ring serves 3×3 padding. That puts *channels* in the lanes, the opposite of our *positions* in the lanes.
- **Packed4/packed12** were tried in the milestone. They padded output channels and converted input and output on every call, and only won on a few early shapes.

---

## 7. Loop order, blocking and the full sequential call

### 7.1 The primary call (C256/S400/O256), `primary_layout<Compact=true>`

```
for p0 in 0, 64, 128, ..., 384:              // 7 panels: 6 × 64 positions, then one of 16
    width = min(64, 400 - p0)
    pack_block_major(X[:, p0 : p0+width]) → scratch        // copy (timed)
    for s in 0, 16, ..., width-16:                         // 16-position blocks inside the panel
        in = scratch + (s/16)·256·16                       // this block: 16 KiB, contiguous
        for o in 0, 6, ..., 246:                           // 42 groups of 6 output channels
            fixed_tile<6, U=4, XS=16, YS=400, First=true>(in, wp6 group, bias, Y + o·400 + p0 + s)
        fresh_tile<4, V=2>(in, W rows 252..255, ...)       // 4 leftover output channels
if output was 64-byte aligned: _mm_sfence()
```

That is 25 blocks × 42 = **1,050 main 6×16 tiles** per call, plus 25 four-channel cleanup tiles.

**Why this loop order (spatial outer, output channels inner).** One 16 KiB input block is loaded into L1 and then reused by all 42 output groups before moving on. Each weight group is read once per block, streaming from L2. The opposite order (output outer) would keep a weight group hot but re-read the input from farther away. The study that reached 85% combined spatial-outer order with the stride-80 padding and full-C reductions. The ablation showed that swapping the order *alone* was 3.0–3.8% slower. It only helped together with the padding. This is a typical result: optimizations interact, and each one was measured in context.

**Why a 64-position panel that is then split into 16-position blocks**, instead of packing 16 at a time? Several finer schedules were tried and all lost:

- serial 32-position sub-panels: 1.6–1.8% slower (step 87);
- packing fused with the first tile's compute ("first-use packing", inspired by GEMMFIP): 2.6–3.1% slower than the baseline (step 89);
- 16-position copy/compute epochs.

Packing 64 positions at once amortizes the copy loop's overheads and keeps copy and compute as separate, simple phases.

**Why the four leftover channels are a problem.** `256 = 42×6 + 4`. The 4×16 cleanup tile has only 8 accumulator chains, fewer than the 10 needed (§2.4), so it cannot run at full speed. It also reads row-major weights. Sampling put about 2% of call time there. Splitting the remainder as 246 + 5 + 5 (balanced cleanup) was tried and was 0.2–0.6% slower (step 47).

### 7.2 The other workloads, `chunk_driver`

For C192, C512, C80 and C384, the same source file uses the general path:

| Workload | Tile | Unroll | Output grouping | Reduction chunks | Spatial tail |
|---|---|---|---|---|---|
| C192/S1600/O64 | 6×16 | U2 | 10×6 + 4 cleanup | full C (192) | none (1600 = 25×64) |
| C512/S400/O256 | 6×16 | U2 | 42×6 + 4 | **two chunks of 256** | none (400 = 6×64 + 16) |
| C80/S400/O80 | 5×16 | U2 | 16×5 | full C | none |
| C384/S100/O256 | 5×16 | U1 | 50×5 + **one 6-channel tile** | full C (384) | **4 positions** (100 = 6×16 + 4) |

Each panel is copied with the stride-80 layout (§6.3). In the milestone, the per-shape best selections for these four took at most 4% fewer cycles than this general path. The general path runs at 84–91 GFLOP/s on one core.

### 7.3 Reduction chunking (`KC`) and the `First` flag

For C512 the `k` loop runs in two chunks: `k = 0..255`, then `k = 256..511`. The first chunk starts from the bias and stores partial sums into `y`. The second chunk (`First=false`) **loads those partial sums back** and continues adding. A store followed by a load of an FP32 value is exact, so every output still sees the same sequence of FMAs in ascending `k` order. Chunking is a memory-blocking choice that does not change a single bit of the result.

Chunk sizes of 64, 96 and 128 were all tried early. Smaller chunks cut L1 misses but added more partial-sum traffic and loop overhead, and full-C (or 256) won. One example from the counters: on C256, KC64 had 2.6× fewer L1 misses than KC128 but was *slower* (steps 29–30). Fewer cache misses do not automatically mean a faster call.

### 7.4 Tails: when the shape does not divide the tile

- **Output-channel tails** (`O mod M ≠ 0`). Smaller tiles `fresh_tile<1..5, V>` use the row-major weights. For C384, `256 = 51×5 + 1` would leave a 1-channel tile, so the code uses 50 five-channel groups plus **one 6-channel tile** (`Tail6`).
- **Spatial tails** (`width mod 8 ≠ 0`). The general fallback uses **masked** AVX2 loads and stores (`_mm256_maskload_ps` / `_mm256_maskstore_ps`), which read and write only the valid lanes.
- **The S100 special tail.** Positions 96–99 are only 4 values, so a masked 8-lane vector would waste half its lanes. Here the kernel **switches orientation**: lanes run over **8 output channels**, using the `wp8` weights, and each of the 4 input positions is broadcast. `tail_tile<3>` computes 24 output channels × 4 positions in 12 accumulators (3 channel vectors × 4 positions). It transposes through a 64-float temporary and scatters the results into NCHW. This "output-channel SIMD tail" took C384 from about 75% to **80.7–81.8%** (step 39), and was what got all five shapes above 80%. It costs 384 KiB of extra packed weights.
- **Padding S100 to 112 positions** was also tried: compute on zeros, then copy back. It caps useful work at 100/112 = 89.3% before any other cost, and it lost.

### 7.5 Streaming (non-temporal) stores and `sfence`

A normal store to a line that is not in cache triggers an **RFO** (read-for-ownership): the CPU first *reads* the line into cache, then overwrites it. Our 400 KiB output is written once and never read by this kernel, so that read is wasted, and the output also evicts useful data.

**Non-temporal stores** (`_mm256_stream_ps` / `vmovntps`) go through **write-combining buffers** straight toward memory. They skip the RFO and do not pollute the cache. Two conditions apply:

- They need **32-byte-aligned addresses**. The primary takes this path only when `y` is **64-byte aligned** (`((uintptr_t)y & 63) == 0`). Then every tile row starts on a line boundary: `400 floats × 4 B = 1600 B = 25 × 64`, and each 16-position block is exactly one line. Otherwise it falls back to normal `storeu`.
- They are **weakly ordered**: other cores may see them later than ordinary stores. `_mm_sfence()` at the end of the call makes them globally visible before the function returns.

Measured: **0.36–0.65% fewer cycles** than cached stores (step 55). This was the change that first pushed some primary medians across 90%. The cost is that the *next* layer finds the output in memory or L3 rather than L2, and that cost falls outside this operator's measured boundary.

### 7.6 Public API and safety checks

`p5_create(C, S, O, w, b)` copies and packs the weights. `p5_run(ctx, x, y, variant)` runs the operator. It rejects overlapping input and output buffers (`overlap()`) and never allocates.

- **Variant 1** is the retained **block-major** kernel (`nt_block_major`).
- **Variant 0** is the earlier stride-80 version, the historical 90% reference.

Shapes other than the five fall through to `current_driver`, a generic but still tiled path.

---

## 8. Ordering, exactness and compiler flags

### 8.1 Why the order of additions matters

Floating-point addition is **not associative**: `(a + b) + c` can differ from `a + (b + c)` in the last bit. A different summation order gives a slightly different result. That is usually fine numerically, but it makes "is this optimization correct?" hard to answer.

The project fixed one **canonical order** for every output: **start from the bias, then apply one FMA per input channel in ascending `k` = 0, 1, …, C−1.** Every optimization (layouts, unrolling, chunking, tails, streaming stores, parallel splits) was required to keep this order exactly. The test is then simple and strict: the new code's output must be **bitwise identical** to the reference. This is stronger than a tolerance check, and it catches indexing bugs that a tolerance might hide.

Consequences of this choice:

- **No splitting the reduction across threads** (§11.2).
- **No BLAS libraries.** BLIS 2.1 and Intel MKL were wrapped and tested as SGEMMs. Both were numerically fine within tolerance, but **not bitwise identical** to the ordered reference (MKL failed 94 of 140 bitwise checks, BLIS 78), because they sum in different orders. The strict gate stopped them before timing, so there is no BLIS/MKL speed comparison (step 88). This was a deliberate consequence of the chosen correctness standard, not a claim that those libraries are wrong.

Against an FP64 reference, all paths pass `|e| ≤ 1e-4 + 1e-4·|y_ref|`. The worst absolute error seen was 1.96·10⁻⁵.

### 8.2 Compiler flags

```
-std=c++17 -O3 -mavx2 -mfma -mtune=broadwell -fno-fast-math -ffp-contract=off
```

| Flag | Effect |
|---|---|
| `-O3` | Full optimization: inlining, unrolling and so on |
| `-mavx2 -mfma` | Allow AVX2 and FMA3 instructions |
| `-mtune=broadwell` | Schedule instructions for this microarchitecture |
| `-fno-fast-math` | **Forbid** reassociation and other value-changing float shortcuts, protecting the canonical order |
| `-ffp-contract=off` | Forbid the compiler from turning a separate `a*b + c` into an FMA on its own. Only the explicit `_mm256_fmadd_ps` calls are FMAs, so scalar and vector code paths round identically |
| `-fopenmp` | Enable OpenMP (parallel build only) |

`__restrict__` on the tile pointers promises the compiler that input and output do not alias. That lets it keep values in registers; the runtime overlap check enforces the promise. `__attribute__((always_inline))` forces the tiles to be inlined so the constants propagate. `noinline` on the pack helpers keeps their code separate and predictable.

---

## 9. How we got from 68% to 91%: the optimization journey

### 9.1 Progression on the primary C256/S400/O256

All values are percentages of the 32 FLOP/cycle peak. Each range spans the six process/backing medians of *one* study. Ranges from different studies are not pooled.

| Step | Change | Primary peak | What it taught |
|---|---|---|---|
| Original study (28 Oct) | Direct and packed variants, 5×16 and 6×16, mixed per-shape policy | 67.0–68.1% (matched original) | 6×16 vs 5×16 mostly tied; no universal winner; large timing variability |
| — | **OpenCV 4.12** baseline | **71.7–71.9%** | The target to beat |
| panel5 v2 | 64-position panels, KC128 blocking, grouped/vector cleanup | 73.7–75.4% | Cleanup paths matter a lot on awkward shapes: masked tails cut C384 cycles about 60% |
| v3 grid (29 variants) | Compact/padded panels, `__restrict__`, compile-time `First`, more tiles | 78.2–79.0% | Widening the search grid was not enough |
| ECE tuning | **Spatial-outer order + pitch 80 + KC256** | **85.5–85.8%** | The combination mattered; each part alone did not |
| Fixed-shape | **Templates with constant C/S/O and strides** | 88.1–88.5% | Constant addressing frees registers and instructions |
| Interleaved 6-channel weights | **`wp6` packing** for the 6×16 tile | 88.8–89.0% | Sequential weight broadcasts |
| Ordered unroll | **U4** | 88.9–89.1% | Fewer loop-control instructions |
| Four-row copy | Copy grouping with a compiler barrier | 89.4–89.6% | The copy is a real cost |
| Streaming output | **Non-temporal stores + sfence** | 89.9–90.0% | Avoiding RFO traffic helps |
| Exact-frozen confirmation | (no change; full five-shape protocol) | ≥ 90% | 90% confirmed; all five shapes > 80% |
| **Block-major input** | **`[block16][C][16]` scratch** | **91.19–91.37%** | Contiguous 16 KiB blocks; the retained kernel |
| Later remeasurement | (no change) | 90.86–91.02% | Separate measurement frame |

Against OpenCV, the retained primary takes **539 µs versus 684 µs** (1.26–1.29× faster in elapsed time). Across the five workloads, the sequential kernel is 1.15–1.80× faster than one-thread OpenCV.

### 9.2 Things tried and rejected (all measured on ECE, all with the full cost charged)

| Idea | Result | Takeaway |
|---|---|---|
| Read input directly, no packing | 3.0–3.25% slower | The copy pays for itself |
| Software prefetch of weights (16 rows ahead) | 0.26–0.81% slower | Hardware prefetch already handles sequential streams |
| Prefetch of source input rows | Fewer stalls, more instructions, mixed timing | Stall counters ≠ speed |
| Within-U4 load lookahead | Slower | The compiler's schedule was already good |
| Full software pipeline (rotating registers, 84 instead of 87 instructions) | Slower | Fewer instructions did not mean faster |
| Double-buffered copy/compute overlap (proved in Lean) | 0.17–0.57% slower | A proof gives correctness, not speed |
| Block-first copy traversal | 0.15–0.61% slower | — |
| Serial 32-position sub-panels | 1.6–1.8% slower | — |
| Fused first-use packing (GEMMFIP-style) | 2.6–3.1% slower | — |
| 32-byte scratch-phase shift | 0.36–0.50% slower | — |
| Balanced 246+5+5 cleanup | 0.2–0.6% slower | — |
| Output-channel SIMD for the whole operator | 60% on primary | Kept only for the S100 tail |
| Pitch 64 or 96 instead of 80 | 4–9% slower | — |
| U8 unroll | Up to 3.1% slower | — |
| BLIS / MKL | Not bitwise-compatible, so not timed | §8.1 |

How each trial was run: write down a hypothesis before implementing; change exactly one thing; compare against both the same-binary control and the exact frozen baseline across all six process/backing pairs; adopt only if it wins every pair. That discipline is why so many plausible ideas were rejected rather than kept on the strength of one lucky run.

### 9.3 Measurement-separation rule

Two timings are called "separated" only if their gap exceeds `max(2%, r_a, r_b)`, where each `r` is the spread of that condition's process medians divided by its median. Below that, results are reported as ties. This is a descriptive rule, not a statistical test.

### 9.4 Where the remaining ~9% goes

Sampling the retained kernel with hardware cycle counters (steps 82–83):

| Region | Share of sampled cycles |
|---|---|
| Main 6×16 reduction loops | 88–93% (mostly the necessary arithmetic) |
| Input copying | 2–7% (sensitive to sampling period and process) |
| 4-channel cleanup tiles | about 2% |
| Tile setup and stores outside the loops | about 1.3% |
| Outside the library | under 1% |

Combined with the hot-loop measurement (97.6–98.5%) and the copy interval (77–80 k cycles), the picture is: **the FMA loop is close to perfect; the remaining gap is packing, cleanup and edges.** Reaching 95% would need about 70 k fewer cycles per call, roughly the whole copy. It is neither achieved nor proved impossible.

---

## 10. SiLU and fusion

### 10.1 What SiLU is and how it is computed

YOLOv8n applies **SiLU** (sigmoid-weighted linear unit) after most convolutions:

```
SiLU(x) = x · sigmoid(x) = x / (1 + e^(−x))
```

Our measured operator is Conv+bias only. SiLU was implemented and studied separately. The vector SiLU:

1. Compute `t = e^z` with `z = −|x|`. The exponent is never positive, so `t` cannot overflow; this keeps it numerically stable.
2. **Range reduction:** `n = floor(z·log2(e) + ½)` and `q = z − n·ln 2`, with `ln 2` split into two constants for extra precision. Then `e^z = 2^n · e^q` with `q` small.
3. Approximate `e^q` with a **degree-6 polynomial** (Horner's scheme, all FMAs).
4. Build `2^n` directly from the **exponent bits** of an FP32 number (integer shift and add).
5. Compute `1/(1+t)` with the fast approximate reciprocal `rcp` plus **one Newton–Raphson step** to refine it.
6. Use a **blend** (select by sign) to pick `x/(1+t)` when `x ≥ 0` or `x·t/(1+t)` when `x < 0`.

It passes `1e-6 + 1e-6·|y64|` against FP64 on 1,396,080 test values. Per 8 outputs it costs about 30 vector instructions, 10 of them FMAs, and uses **18 constants**.

### 10.2 Fusing SiLU into the tile: tried, rejected

**Fusion** means applying SiLU to the accumulators right before storing them, instead of storing the convolution output and running a second pass that reads, activates and rewrites it.

| Version | Result versus conv + separate SiLU pass |
|---|---|
| Fused into 6×16 (M6) | **0.5–1.5% more cycles** |
| Fused into 5×16 (M5, frees 2 registers for constants) | **2.4–4.8% more cycles** |

Counter evidence (step 108) is consistent with this mechanism, though it does not prove a unique cause:

- Fusion removed the second pass's read-modify-write: **−30% store µops**.
- With 12 of 16 registers holding accumulators, the 18 SiLU constants cannot stay in registers. They become memory operands: 204 read-only constant operands in the fused tile loop. That is **+5.6% load µops**, competing with the input loads and broadcasts on the same two load ports.
- M5 frees registers but loses input reuse: **+21% input reads** and +9.3% total loads.

**Why more FMAs need not lower the percentage.** The percentage counts only convolution FLOP. SiLU adds about 3.9% more FMA work for C = 256, but that work issues in the epilogue, when the FMA ports may have spare capacity. What limits the kernel is the load ports, not the FMA count. The fused M6 kernel did 3.9% more FMA work yet took only 0.5–1.5% more cycles, and the extra *loads* are what accompany the slowdown.

---

## 11. Parallelizing with OpenMP

### 11.1 OpenMP in one paragraph

**OpenMP** is a set of compiler directives (`#pragma omp …`) and a runtime for shared-memory parallelism. `#pragma omp parallel num_threads(n) { … }` starts a **team** of `n` threads that all run the block, then **joins** them at an implicit **barrier** when the block ends. This is the **fork/join** model. Each thread knows its index from `omp_get_thread_num()`. Everything allocated outside the region is shared; local variables inside are private. Environment variables control the runtime: how many threads, where they run, whether they spin or sleep while waiting (§11.9).

### 11.2 What can run in parallel

Every output `Y[o, s]` is independent. So the work can be split over **spatial positions**, over **output channels**, or both, with no communication. The reduction over `k` is *not* split. Splitting it would need each thread to produce partial sums that are then added together, which breaks the canonical summation order (§8.1) and adds a combining step. Because the reduction is not split:

- the work needs no locks, atomics or reductions;
- each output is computed by exactly one thread with the same tile code and the same FMA order, so the **parallel result is bitwise identical to the sequential one, for every thread count and every plan.**

### 11.3 First attempt: panels only (step 138)

The first driver (`code/openmp/primary.cpp`) gave each thread whole 64-position panels. That keeps the sequential kernel unchanged, but S = 400 has only **⌈400/64⌉ = 7 panels**, and S = 100 has **2**. At most 7 (or 2) threads can do any work, and 7 panels split over 4 threads leaves one thread with 2 while others have 1 (**load imbalance**). In run C, panels-only stopped improving at 7 threads on the S400 shapes and at 2 threads on C384.

The first general attempt also added an output-channel split ("osplit"), but it still counted *items* rather than *work*. At 10 threads it produced 14 items, so some threads got two items and others one, and 10 threads ran slower than 7 on three workloads (step 140).

### 11.4 The work item

The final driver is `code/openmp/pointwise_omp.cpp`, class `pointwise::ParallelConv`. A **work item** is:

> one **spatial block** of `W` positions (W = 64 or 16) × one **contiguous range of output-channel groups**.

The groups are the same 6-channel (or 5-channel) groups as the sequential tile. With `G` full groups split into `K` chunks, chunk `k` covers groups `[⌊k·G/K⌋, ⌊(k+1)·G/K⌋)` (`chunk_lo`). The leftover cleanup channels (for example the 4 of 256) and the C384 4-position tail always belong to the **last** chunk. Items are numbered **block-major**: item `i` is block `i / K`, chunk `i mod K`.

Inside an item, `primary_item` and `chunk_item` run **exactly the sequential tile calls** for that block and channel range: same templates, same packing layout, same `First` handling, same streaming-store rule. Using 16-position blocks does not change any output's arithmetic, because the sequential kernel already works in 16-position tiles inside its 64-position panels.

### 11.5 Memory ownership

| Data | Ownership | Why |
|---|---|---|
| Original and packed weights, bias | **Shared, read-only** | Packed once in the constructor; read-only sharing needs no synchronization |
| Input `x` | Shared, read-only | — |
| Packing scratch | **One private buffer per thread**, 64-byte aligned, `C·80 + 16` floats | Threads pack the blocks they need without interfering |
| Output `y` | Shared, but **disjoint ranges** per item | No two items write the same element |
| Auto plans | Precomputed in the constructor | `run()` never plans or allocates |

**False sharing** happens when two threads write different data that happens to share one 64-byte cache line, so the line ping-pongs between cores. For S = 400 and S = 1600 with an aligned output, every 16-position segment of an output row is exactly one cache line, so items never share a line. For S = 100 (C384), a row is 400 bytes, not a multiple of 64. Neighbouring blocks' segments can share a line at their boundaries. Correctness is unaffected; the performance effect was never measured.

### 11.6 The cost-balanced planner

Choosing `W` and `K` is a trade-off:

- **More, smaller items** (W = 16, larger K) balance better across threads.
- But **every thread that touches a block must pack that block itself**. Splitting one block's output channels across 3 threads means the block is packed 3 times. Each item also has a fixed overhead.

The planner (`make_plan`) models this explicitly, in "FLOP-equivalents":

```
compute(i) = 2 · C · width(i) · outputs(i) + 2000          // useful FLOP + per-item overhead
pack(i)    = 22 · C · width(i)                              // packing cost of the item's block
```

The 22 comes from measurement: the copy runs at about 0.75 cycles per element, and the kernel at about 29 useful FLOP per cycle, so packing one element costs as much time as about 22 FLOP.

For each candidate `W ∈ {64, 16}` and every `K = 1 … G`:

1. **Total work** = Σ over items of `compute(i) + pack(i)/K`. Each block's packing is spread over its `K` items.
2. **Contiguous, cost-balanced assignment.** Walk the items in order with a running prefix sum. Item `i` goes to the thread whose share `[total·t/T, total·(t+1)/T)` contains the item's **midpoint** (`prefix + cost/2`). Each thread gets one contiguous range `[start[t], start[t+1])`.
3. **Exact makespan.** For each thread, add `compute` for its items plus `pack` **once for each distinct block it touches**. Its items for the same block are adjacent, so it packs that block once and reuses it. The **makespan** is the largest thread total, which is when the slowest thread finishes.
4. Keep the plan with the smallest makespan. Among plans within 0.1% of each other, prefer the one with fewer items.

The parallel loop that executes a plan:

```cpp
#pragma omp parallel num_threads(p.team)
{
    const int t = omp_get_thread_num();
    float* packed = scratch(t);                 // this thread's private buffer
    int last_block = -1;
    for (int i = p.start[t]; i < p.start[t + 1]; ++i) {
        const int q = i / K, k = i % K;         // block q, channel chunk k
        const bool pack = (q != last_block);    // pack only when the block changes
        last_block = q;
        ... primary_item / chunk_item(..., p0 = q*W, groups [g0, g1), last = (k == K-1), pack) ...
    }
    if (stream) _mm_sfence();                   // each thread fences its own streaming stores
}                                               // implicit barrier = join
```

**Why not `#pragma omp for` with `schedule(static)` or `schedule(dynamic)`?**

- `static` divides by **item count**, not cost. Items differ in cost: the last chunk carries the cleanup channels, and the last block can be narrower.
- `dynamic` hands out items one at a time through a shared counter. That adds synchronization to items lasting only a few microseconds, and it destroys **contiguity**: a thread would rarely get two items from the same block, so it would re-pack almost every time.
- A precomputed contiguous plan has zero scheduling cost inside the timed call, and it is deterministic.

**What the planner chose** (run C, close placement):

| Threads | C256 | C192 | C512 | C80 | C384 |
|---|---|---|---|---|---|
| 1 | 64×K1 = 7 items | 64×1 = 25 | 64×1 = 7 | 64×1 = 7 | 64×1 = 2 |
| 2 | 16×K2 = 50 | 16×1 = 100 | 16×2 = 50 | 16×2 = 50 | 16×8 = 56 |
| 10 | 16×2 = 50 | 16×1 = 100 | 16×2 = 50 | 16×2 = 50 | 16×15 = 105 |
| 20 | **16×15 = 375** | 16×1 = 100 | 16×15 = 375 | 16×4 = 100 | 16×3 = 21 |

With one thread it reproduces the sequential schedule exactly (64-position panels, no split). For every multithreaded case it picked 16-position blocks. For C192 it never splits output channels: there are already 100 blocks, and splitting would only add re-packing.

### 11.7 Streaming stores in parallel

The primary still uses non-temporal stores when `y` is 64-byte aligned. A fence orders only the stores of the thread that executes it, so **each thread runs its own `_mm_sfence()`** before the join. After the barrier, all output is visible to the caller.

### 11.8 Correctness of the parallel code

`check_all.cpp` compares the parallel output **bit for bit** with sequential `p5_run` variant 1. It covers all five workloads, bias on and off, 1/2/4/7/10/20 threads, output splits 1/2/3/auto, block widths 64/16/auto, and aligned and offset outputs (the offset case exercises the cached-store fallback). That is **1,440 comparisons, all passing in every ECE run.** A Clang build with **ASan** (AddressSanitizer: out-of-bounds and use-after-free) and **UBSan** (UndefinedBehaviorSanitizer) ran another **600**. The sequential **guard-page test** passed 24,432 calls over 3,053 shapes. It places inaccessible memory pages right before and after each buffer, so any out-of-bounds access crashes immediately.

### 11.9 Thread placement and NUMA

```
OMP_DYNAMIC=false                     # the runtime may not shrink the team
OMP_WAIT_POLICY=active                # idle threads spin instead of sleeping → faster fork/join
OMP_PLACES="{0}:10:2,{1}:10:2"        # places: CPUs 0,2,4,…,18 (socket 0), then 1,3,…,19 (socket 1)
OMP_PROC_BIND=close | spread
```

- **Places** are the CPUs threads may be pinned to. `{0}:10:2` means "10 places starting at CPU 0, stepping by 2". On ECE006 that is all of socket 0, one hardware thread per physical core.
- **`close`** binds thread `i` to place `i`. Up to 10 threads stay on socket 0, sharing one L3 and one memory node, and 20 threads use both sockets. This is the stage reported in the results.
- **`spread`** spreads threads evenly over the places, so they alternate sockets. It was run as a second stage for comparison.
- **No hyper-threads.** Two threads on one core would share its two FMA ports, which the kernel already saturates. Hyper-threading helps code that stalls a lot; this kernel does not.
- **NUMA** (non-uniform memory access): each socket has its own memory, and reading the other socket's memory or cache is slower. Linux places a page on the node of the thread that **first touches** it. Here the weights, packed weights and all per-thread scratch are allocated and first touched by the main thread on socket 0. So socket-1 threads read their weights, and even their own scratch, across the socket link. That is one candidate reason for the poor second-socket scaling (§11.12). It was not measured.
- **OpenCV** was pinned with `taskset` to the same CPU order.

### 11.10 How it was benchmarked

`bench.cpp` times **complete calls**: packing, compute, stores and the fork/join. Each cell does warm-up calls, calibrates a batch to last at least 50 ms, then records 7 batches and reports the **median**. After timing, the output is checked bitwise. Thread counts are 1, 2, 4, 7, 10 and 20. Inputs, weights and bias are random uniform values in [−1, 1]. The FP32 kernel has no data-dependent timing because no denormals occur.

Configurations timed: `panel64` (panels only, no output split), `auto` (the planner), `auto64` and `auto16` (planner with a fixed block width), plus the sequential `p5_run`.

**Baseline:** OpenCV 4.12.0 DNN, built from source with the same GCC 8.5, running the same ONNX Conv node with `cv2.setNumThreads(n)`, timing `setInput + forward`.

Methodology lessons recorded along the way:

1. **Overlapping runs invalidate timing.** Two early runs accidentally ran at the same time on the same cores, and their timings were discarded (step 142). After that, runs were strictly serialized, with `uptime` and `top` recorded before each one.
2. **ECE006 is shared.** Other users' jobs were visible. Three clean runs, A, B and C, were taken. Of 155 cells, 45–70 differed by more than 5% between run pairs, so **the full matrix is not repeatable at the 5% level.** The planner at 20 threads repeated within **4.3%** on all five workloads, and those are the quoted numbers.
3. **A sequential-baseline artifact.** The benchmark originally looped workload by workload. The sequential and 1-thread cells of four workloads were timed right after C256's 20-thread cells and came out 1.26–1.31× slower than the same code timed elsewhere. That made 2-thread efficiency look *superlinear* (117–124%). The likely cause is a lower clock after heavy all-core load, but frequency was not measured. Fix: `bench.cpp` now times every sequential baseline before any OpenMP team exists, then steps up through thread counts. The report uses the clean `spread`-stage sequential values (step 150).

### 11.11 Results (runs A/B/C, close placement, median µs)

| Workload | Sequential | Planner @20 | GFLOP/s @20 | Panels-only @20 | OpenCV best (threads) |
|---|---|---|---|---|---|
| 192/1600/64 | 446–466 | 59.4–59.7 | ~660 | 52–63 | 268–270 (10) |
| 256/400/256 | 540–543 | 70.7–71.0 | ~740 | 130–135 | 224–263 (7/10) |
| 512/400/256 | 1158–1164 | 144–148 | ~710–726 | 278–299 | 354–384 (7/10) |
| 384/100/256 | 223–228 | 38.6–40.1 | ~500 | 142–148 | 94–99 (7/10) |
| 80/400/80 | 56.9–57.4 | 13.8–14.4 (9.6–9.9 @10) | ~360 | 15.3–15.7 | 59–61 (7) |

- **Speedup over our own sequential kernel** at 20 threads: **7.5–8.0×** on C192, C256 and C512 (658–741 GFLOP/s).
- **Versus OpenCV:** **2.4–4.5×** faster than OpenCV at OpenCV's *best* thread count, and 3.0–9.7× at matched 20 threads. OpenCV peaks at 7–10 threads and gets slower beyond that.
- **Planner versus panels-only** at 20 threads: 1.8–2.0× on C256 and C512, and 3.6–3.8× on C384.
- **Parallel efficiency** (speedup ÷ threads, against our sequential kernel, run C): 91–97% at 2 threads, 52–75% at 10, and 20–40% at 20.

### 11.12 Why scaling stops, and known limitations

- **Turbo.** One core runs faster alone than when all cores are busy, which lowers efficiency figures at high thread counts even with perfect parallel code.
- **The second socket adds little.** Going from 10 to 20 threads gives 0.99–1.10× on four workloads (runs A and C) and *slows* C80 down (0.67–0.69×). The working set (0.3–1.7 MiB) fits in one socket's 25 MiB L3, so the second socket mainly adds cost. Possible contributors, none of them measured: the fork/join barrier spans both sockets; all-core turbo is lower; NUMA first-touch puts the weights and scratch on socket 0 (§11.9); the planner's model has no cross-socket cost and never caps the team size.
- **Tiny problems.** C80 takes 57 µs sequentially. At 20 threads each thread gets a few microseconds of work, which is comparable to fork/join and re-packing costs. The planner is slower at 20 threads than at 10 in all three runs.
- **C192 at 20 threads.** Panels-only (25 panels) beat the planner by about 11% (about 7 µs) in runs B and C, but lost by 6% in A. The cost model has no per-block fixed cost. Treated as a known limitation, not a consistent loss.

### 11.13 Relation to the team's final design

The final team report uses a **row kernel** (Junhao's) for 1×1 and 3×3 convolutions. Its tiles are 5 or 6 pixels × 16 output channels: 2 weight vectors and 1 broadcast per pixel. That is the same 12-accumulator register plan as our 6×16, **with the axes swapped**: lanes over output channels, on the channel-blocked `[C/8][H+2][W+2][8]` layout shared by all the network's kernels, so no packing is needed between layers. The team decided to submit that kernel. The 6×16 study (milestone) and this OpenMP study are presented as the 1×1 investigation (step 152).

`code/team_kernels/` is an independent reconstruction of the team's kernels from the report text. It has its own tests, and its numbers are kept separate from the team's (`docs/team_kernels_ROUNDS.md`).

### 11.14 Future directions

- **A measured planner.** Calibrate the packing, per-item and cross-socket costs on ECE. Cap the team size for small problems (C80 at most 10 threads). Add a per-block cost.
- **NUMA-aware placement.** One packed-weight copy per socket, and each thread first-touching its own scratch.
- **A shared layout with the 3×3 producer.** If the preceding 3×3+SiLU wrote the 16-position block layout directly, the 1×1 would not need to pack its input (about 4% of its call).
- **Zero-copy concat.** Packing could read concatenated inputs in place.
- **A different SiLU fusion.** A cheaper exponential, or activating a cache-hot block right after its tile.

---

## 12. How everything was measured and tested

### 12.1 Milestone timing protocol (sequential)

- **Hardware cycle counters**: user-mode core cycles from `perf_event`, so percentages do not depend on the clock (§2.3).
- **Three independent processes** per measurement, run **one after another, never at the same time**. Each pins itself to one core (CPU 4) with `sched_setaffinity` before allocating, runs seven batches of at least 50 ms (calibrated to 75 ms), and exits. Separate processes expose effects that repetition inside one process cannot, such as where memory gets allocated and how pages are mapped.
- **Two aligned input allocations** ("backings") per process, plus a separate input shifted by 16 bytes as a reference. That gives six process/backing medians per condition, and **every reported range contains all six.**
- **Seven rounds, with the order of implementations rotated or reversed**, so no variant always runs first or last.
- **"Original" anchor runs** before and after, to detect drift. **A/A tests** (the same code timed twice) showed run-to-run noise of about ±0.3%.
- **Quiet-core checks** and descheduling flags; any batch shorter than its target is rejected.
- Every run's outputs, hashes and raw records were preserved and **independently recomputed** before any claim was made.

### 12.2 Correctness gates (before any timing)

| Gate | What it checks |
|---|---|
| Guard pages | Inaccessible pages around every buffer; read-only inputs; ownership of weight copies. 24,432 calls, 3,053 shapes |
| ASan + UBSan (Clang) | Out-of-bounds, use-after-free, undefined behaviour, same coverage |
| Numerical | 280–560 checks over the 35 captured layers, against FP64 and **bitwise** against the ordered reference; bias on/off; changed inputs |
| Lean 4 proofs | Address mapping, bounds, coverage, buffer lifetime and ordered reduction of the layout models (not of the compiled code) |
| Assembly inspection | On ECE only: FMA, load and broadcast counts, register use, no spills |

### 12.3 Project rules that shaped the work

- **Assembly is generated and inspected only on ECE.** Never on the Mac, and that includes downloaded ECE assembly. Only ECE-produced summaries come back.
- **Target kernels are not run locally** to refresh documentation.
- **Frozen evidence is never overwritten**; new runs are added alongside.
- **`status.md`** distinguishes *calculated*, *implemented*, *tested*, *measured*, *analyzed*, *written* and *submitted*.

---

## 13. Glossary

| Term | Meaning |
|---|---|
| **1×1 / pointwise convolution** | Convolution with a single-pixel window; mixes channels at each position. Equal to a matrix multiply |
| **Accumulator** | A register holding a running sum of FMAs for some outputs |
| **Alignment** | Whether an address is a multiple of 32 or 64 bytes. Aligned vectors never straddle cache lines |
| **Arithmetic intensity** | FLOP per byte of memory traffic. High means compute-bound |
| **ASan / UBSan** | Compiler instrumentation that catches memory errors and undefined behaviour at run time |
| **AVX2 / FMA3** | x86 vector instruction sets: 256-bit registers and fused multiply-add |
| **Backing** | One allocation of the input buffer. Different backings sit at different physical addresses |
| **Barrier** | A point where every thread waits until all have arrived. The end of an `omp parallel` block has one |
| **Bitwise identical** | Exactly the same bits in every output float; stronger than "close" |
| **Block-major** | Input layout `[block of 16 positions][C][16]`: each block is contiguous |
| **Broadcast** | Load one scalar and copy it into all 8 lanes (`vbroadcastss`) |
| **Cache line** | The 64-byte unit in which caches move data |
| **Cleanup / tail** | Code for leftover outputs or positions that do not fill a full tile |
| **Compiler barrier** | `asm volatile("" : "+x"(…))`: stops the compiler from reordering across it; emits no instruction |
| **Compute-bound** | Limited by arithmetic throughput rather than memory bandwidth |
| **Cost model / planner** | Code that estimates each item's cost and assigns items to threads to minimize the makespan |
| **Denormal** | A tiny float that some CPUs process very slowly. None occur here |
| **FLOP** | Floating-point operation. One FMA lane = 2 FLOP |
| **FMA** | Fused multiply-add `a = x·w + a` with one rounding. 5-cycle latency, 2 per cycle |
| **False sharing** | Threads writing different data in the same cache line, causing the line to bounce between cores |
| **First touch** | Linux places a memory page on the NUMA node of the thread that first writes it |
| **Fork/join** | OpenMP model: start a team, run in parallel, wait for all at the end |
| **Fusion** | Merging two operations (for example conv + SiLU) into one pass to avoid a memory round trip |
| **GEMM** | General matrix–matrix multiply |
| **Hardware prefetcher** | CPU logic that detects sequential or strided access and fetches lines early |
| **Hyper-threading (SMT)** | Two hardware threads sharing one core's execution units |
| **im2col** | Rearranging image patches into a matrix for k×k convolutions. Not needed for 1×1 |
| **KC / reduction chunk** | Splitting the `k` loop into chunks, carrying partial sums in the output |
| **L1D / L2 / L3** | Cache levels: 32 KiB and 256 KiB per core; 25 MiB per socket |
| **Lane** | One of the 8 FP32 slots in a 256-bit register |
| **Latency vs throughput** | Cycles until a result is ready, versus how many can start per cycle |
| **Load imbalance** | Some threads have more work than others, so the rest wait at the barrier |
| **Makespan** | Time until the last thread finishes |
| **Masked load/store** | Vector access that touches only selected lanes |
| **MCA (llvm-mca)** | Static model of how a loop issues on a given CPU |
| **Microkernel / register tile** | The innermost block of outputs held in registers (6×16 here) |
| **NCHW** | Tensor order: batch, channel, height, width (positions contiguous) |
| **NCHW8c-style blocked layout** | Channels grouped in 8s, with the 8 channels contiguous (the team's layout) |
| **Newton–Raphson step** | One refinement iteration that roughly doubles the correct bits of an approximate reciprocal |
| **Non-temporal (streaming) store** | Store that bypasses the cache and skips the read-for-ownership |
| **NUMA** | Non-uniform memory access: each socket has its own, faster local memory |
| **`OMP_PLACES`, `OMP_PROC_BIND`** | Which CPUs threads may run on, and how threads are mapped to them (`close` or `spread`) |
| **`OMP_WAIT_POLICY=active`** | Idle threads spin instead of sleeping, for lower wake-up latency |
| **Outer product** | Column × row → matrix; one `k` step of the tile update |
| **Packing** | Copying data into a kernel-friendly layout |
| **Panel** | A group of 64 spatial positions (all channels) packed together |
| **Peak** | Maximum arithmetic rate: 32 FLOP/cycle per core here |
| **Pitch / stride** | Distance in floats between consecutive rows (80 in the padded scratch, 16 in block-major, S in NCHW) |
| **Port** | Execution unit the scheduler sends µops to (FMA on 0/1, loads on 2/3) |
| **Prefetch (software)** | Explicit instruction to fetch a line early. Tried; not kept |
| **Range reduction** | Rewriting `e^z = 2^n · e^q` so a polynomial only needs to handle a small `q` |
| **Register spill** | When values do not fit in registers and go to the stack. None in the retained loops |
| **RFO** | Read-for-ownership: a normal store first reads the line it writes |
| **`__restrict__`** | Promise that pointers do not alias, enabling more optimization |
| **SFENCE** | Instruction that orders earlier non-temporal stores before later stores |
| **SiLU** | `x · sigmoid(x)`, YOLOv8n's activation |
| **SIMD** | Single instruction, multiple data: one instruction operates on 8 lanes |
| **Turbo Boost** | Opportunistic clock increase above nominal; depends on how many cores are active |
| **Unroll (U)** | Doing several loop iterations per pass to cut loop overhead |
| **Work item** | Unit of parallel work: spatial block × output-group range |
| **YMM register** | 256-bit AVX register; 16 available |

---

## 14. Where things live

| What | Path |
|---|---|
| Sequential operator (packing, dispatch, drivers) | [code/optimized/candidate.cpp](../code/optimized/candidate.cpp) |
| 5×16 / 6×16 compute template | [code/optimized/fixed_tiles.h](../code/optimized/fixed_tiles.h) |
| General tiles and masked tails | [code/optimized/tuned_tiles.h](../code/optimized/tuned_tiles.h) |
| S100 output-channel tail | [code/optimized/tail_tiles.h](../code/optimized/tail_tiles.h) |
| Input packing (four-row and block-major) | [code/optimized/pack_tiles.h](../code/optimized/pack_tiles.h) |
| OpenMP driver and planner | [code/openmp/pointwise_omp.cpp](../code/openmp/pointwise_omp.cpp) |
| Bitwise check, benchmark, OpenCV baseline, run script | [code/openmp/](../code/openmp/README.md) |
| Original milestone API and 35-shape implementation | [code/reference/](../code/reference/README.md) |
| Team-design reconstruction | [code/team_kernels/](../code/team_kernels/README.md) |
| Milestone report (sequential) | [report/report.tex](../report/report.tex) |
| Project 4 report (OpenMP) | [report/project4_final/final_1x1.tex](../report/project4_final/final_1x1.tex) |
| Every experiment, with evidence | [docs/findings.md](findings.md) |
| Timeline (steps 1–167) | [status.md](../status.md) |
| Raw ECE runs | [ece_results/](../ece_results/) |

---

## 15. Next steps, and what more time would buy

This section is a plan, not a result. Expected gains below are calculated upper bounds or untested hypotheses, labelled as such.

### 15.1 Next steps to finish (from `status.md` Steps 152–153 and `docs/PROJECT4_STATUS.md`)

No submission is recorded yet. In order:

1. **Agree the team package.**
   - Confirm the authorship and joint-work line.
   - Send Junhao the seven items only his data can settle (`docs/project4/TECHNICAL_FIXES_2026-12-05.md` §3).
   - Apply the ten must-fix wording corrections to the team report, slides and script. One example: cycle ratios are currently worded as time speedups.
2. **One identical code zip for all three members.** Base it on Junhao's integrated tree at the commit that produced the reported numbers. Optionally add this OpenMP study under `studies/1x1_openmp/` (built with `code/openmp/package_zip.sh`), stored as a real folder, not a symlink. Write one top-level README with the machine, compiler, flags and the command behind every table and figure.
3. **Clean-unzip test on ece006**, ideally by someone who did not build the zip: unzip into an empty folder, build, and expect the guard, bitwise and sanitizer checks to pass.
4. **Report and figures.** The refreshed standalone report uses run C figures with `--seq-label spread`. Make the 1×1 part of the team report say plainly that the final network uses the row kernel, and that the 6×16 tile and the OpenMP planner are the 1×1 study.
5. **Video:** the 2–3 minute 1×1 segment (problem → 6×16 at 91% → parallel split → ours vs OpenCV), recorded and merged.
6. **Submit** the PDF and zip individually on Canvas; the team submits the video. Record "submitted" in `status.md` only after confirmation.

### 15.2 OpenMP team size and concurrent calls

- **Smaller actual team: fixed in Step 170; native validation pending.** `run()` used to assume OpenMP really starts `p.team` threads. When fewer were granted (nested region, `OMP_THREAD_LIMIT`, dynamic adjustment), the ranges of the missing threads were skipped and part of `y` was never written. Now each granted thread `t` of `n` runs ranges `t, t+n, t+2n, …`, so every planned range is computed exactly once and the output stays bitwise identical. `check_all` adds a deterministic case: it calls `run()` inside an active parallel region with `max-active-levels = 1`, which forces a team of one.
- **Reentrancy.** Per-thread scratch belongs to the object, so two concurrent `run()` calls on one object would overwrite each other's scratch. Each ParallelConv instance owns reusable scratch. Serialize calls on one instance, or give each concurrent caller its own instance.
- **Provenance.** The latest run came from an unpacked folder, not a Git checkout. Record source hashes in every run.

### 15.3 If we had more time: sequential kernel (91% → 95%)

The hot loop already runs at 97.6–98.5%. The remaining ~9% is outside it (§9.4), so any further gain has to come from the parts around the loop.

| Idea | Expected upside | Why it might work / risk |
|---|---|---|
| **Producer writes the block layout.** The preceding 3×3+SiLU stores its output as `[block16][C][16]`, so the 1×1 skips packing | Up to about the copy cost, 77–80 k cycles (~4.3%): roughly the whole 91→95% gap | Ten direct 3×3→1×1 edges exist in YOLOv8n (step 102). It moves work to the producer, whose cost must be measured too. Direct NCHW reads lost 3%, so the layout, not just "no copy", is what matters |
| **Better 4-channel cleanup** (256 = 42×6 + 4) | About 0.2–0.7% of the call (calculated). The cleanup is 4/256 = 1.6% of the FLOP and was sampled at 1.8–2.3% of cycles, so only the difference is recoverable | The 4×16 tile has 8 chains (latency-bound). Options: a 4-channel tile with 3 spatial vectors (12 chains), or computing the 4 channels with output-channel lanes. 246+5+5 already lost |
| **One automatic dispatcher** for all 35 shapes, choosing the best measured variant per shape | Up to ~4% on the other four shapes; more on odd shapes | Never built: the milestone selections were descriptive, chosen after the run (§9). Needs a held-out validation run |
| **SiLU fused differently** | Keeps the −30% store µops without the constant loads | A lower-degree exponential needing fewer constants, or activating each cache-hot 16-position block right after its 42 tiles instead of inside the tile |
| **Zero-copy concat** | Removes a read and write of 13 concat outputs | Packing reads each concat segment in place |
| **Overlap copy with compute on the sibling hyper-thread** | Unknown | The single-thread overlap lost 0.2–0.6%. A helper hyper-thread packing the next panel is a different, untested design |

Three of these ideas already exist in the team's final design (`code/team_kernels/` reconstructs it from the report text):
- one activation layout, `[C/8][H+2][W+2][8]`, shared by every kernel, so no layer packs its input;
- SiLU applied to each finished row while it is still in L1;
- each concat as one buffer that every producer writes into in place.

They would matter only if the standalone 6×16 path were brought into the network.

### 15.4 If we had more time: OpenMP

| Idea | Evidence that it matters |
|---|---|
| **Cap the team for small problems** | C80: 9.6–9.9 µs at 10 threads vs 13.8–14.4 µs at 20 (runs A/B/C). Latest run 12.2 vs 14.6 µs |
| **Calibrate the planner from measurements** (packing, per-item and per-block costs, cross-socket penalty) instead of the constants 22 and 2000 | C256@20: `auto64` 66.6 µs beat `auto` 71.4 µs in the latest run. C192@20: panels-only sometimes beat the planner |
| **NUMA-aware memory.** One packed-weight copy per socket; each thread first-touches its own scratch | The second socket adds only 0.99–1.10×. Every buffer currently lives on socket 0 |
| **Persistent thread team and fewer fork/joins.** Keep workers spinning across layers; run several layers in one parallel region | Fork/join is a large share of a 10–15 µs call. The team's final design uses a persistent team |
| **Measure what limits scaling.** Record actual frequency (turbo) per thread count; time the empty parallel region; compare `close` and `spread` with first-touch fixed | Today the reasons for the second-socket plateau are hypotheses (§11.12) |
| **Repeatability.** Book a quiet window or nodes, run more repeats, and report confidence intervals | 45–70 of 155 cells differ by more than 5% between runs on the shared ECE006 |

### 15.5 If we had more time: network level (proposed in `docs/experiment_review_20261205.json`)

- **Final network vs OpenCV, directly:** all 30 images at 320 and 640, the final tensor plus selected layers, under the declared tolerance (P1). Detection accuracy (mAP) is a separate, larger evaluation.
- **Input-size sweep** (256–800 where supported) at 1 and 10 cores. Compare against OpenCV both with fusion/Winograd off (same algorithm) and at default settings, kept clearly separate (P2).
- **A tile-vs-row-kernel crossover map:** for which C/S/O, and with which layout costs, each 1×1 design wins (P4). In the team run, all 1×1 layers were 61.3 M of 309.1 M cycles, so even a perfect 1×1 kernel saves at most about 4.5% per image (Amdahl's law). The 3×3 layers, 66% of the FLOP, are where network-level time is.

