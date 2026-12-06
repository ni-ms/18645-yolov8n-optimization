# Inspect, change, retest rounds (ece006)

Each round runs `bash code/team_kernels/ece_cycle.sh <label>` on ece006. Its `export/` folder is copied to `ece_results/cycle-<label>/`. These notes analyze only the ECE-produced counts, logs and CSVs; no assembly text was read (AGENTS.md rule 10).

## r0: 6 December 2026, 05:10 UTC (`ece_results/cycle-r0/`)

Machine: commit `6b283c9`, GCC 8.5.0, Clang 20.1.8. The load average was 3.2 at the start, 8.2 before timing and 9.0 after. Other users' processes held 99.8%, 99.7% and 98.0% of a CPU each (`virtuoso`, `vcs1`, `report_driver`). The machine has 2 hyper-threads per core (40 logical CPUs), and the busy state of the benchmark core's sibling was not recorded.

### Tests: all 16 build/test steps PASS

| Code | Result |
|---|---|
| Your 6×16 kernel, sequential guard | PASS: 24,432 calls, 3,053 shapes |
| Your OpenMP 1×1, bitwise | PASS: 1,440 comparisons with sequential variant 1, threads 1–20 |
| Your OpenMP 1×1, ASan+UBSan | PASS: 600 comparisons |
| Team kernels, native, `--full` | PASS. SiLU max relative error 7.44·10⁻⁷. All 14 conv/upconv configurations within 1.23·10⁻⁶ of float64; 72 variants × splits each bit-identical. Fused upsample == unfused (3 sizes, including both YOLOv8n layers). Fused SPPF == separate == reference (3 sizes) |
| Team kernels, ASan+UBSan | PASS |

### Assembly counts

**Your retained kernel (`candidate.cpp`)** has the same innermost FMA loops as the frozen retained build ([ECE_native_loop_summary.json](../../archives/experiments/38_block_major_input_packing/ECE_native_loop_summary.json)). The comparison key per loop is (instructions, FMAs, broadcasts, stack use):

| Function | Frozen | r0 innermost | Match |
|---|---|---|---|
| `current_driver` | 132 | 132 | identical |
| `p5_unroll_0` | 22 | 22 | identical |
| `p5_unroll_1` | 22 | 22 | identical |

The compiler on ece006 still produces the same inner loops as the build that was measured.

**Your OpenMP code (`pointwise_omp.cpp`).** The OpenMP region body (`run … ._omp_fn.0`) contains the same tile-loop shapes as the sequential `p5_unroll_*`:

- 18 instructions: 8 FMA / 4 broadcast;
- 38 instructions: 20 FMA / 10 broadcast;
- 44 instructions: 24 FMA / 12 broadcast.

These inner FMA loops have no ymm stack traffic. One outer loop in `chunk_item<384,100,256,5,1,…>` has 12 spill stores (75 instructions, 12 FMA); check this if C384 is ever investigated.

**Team kernels (this folder).** No spills in the row-kernel FMA loops. The 8-channel unrolled body is:

| Tile | Instructions | FMA | Broadcasts | Vector loads | Register moves | ymm registers |
|---|---|---|---|---|---|---|
| 5-wide | 191 | 80 | 40 | 56 | 15 | 16 |
| 6-wide | 215 | 96 | 48 | 64 | 11 | 15 |

Problems found:
1. **`tile<…>` was compiled as its own function, called once per tile.** This is the per-tile call that the team's row kernel removes (39 cycles per call in their report).
2. **The SiLU 8-vector loop had 21 spill stores and 12 reloads,** because all 8 inputs were loaded first.
3. **The pool row loop had 3 branches per pixel step,** from edge checks inside the loop, and only 2 `vmaxps` per 15-instruction loop.

### Timing (busy machine: not clean)

**Team kernels alone** (CPU 2, perf core cycles):
- 3×3 row kernel: 13.0–13.9 flops/cycle.
- 1×1 row kernel: 10.6–11.3 flops/cycle (team: 28.8–31.0).
- SiLU: 21.2 cycles/vector (team: 10.24).
- Pool: 0.38–0.44 `vmaxps`/cycle (team: 1.00).

**Your kernel, sequential:** 646 / 495 / 1395 / 72.7 / 246 µs for C256 / C192 / C512 / C80 / C384. That is 9–27% slower than the 6 Dec 01:52 UTC run (530 / 452 / 1160 / 57.4 / 226 µs). The machine was slower, so this round's timings must not be quoted.

The row-kernel gap (≈2.5× below the FMA bound) is larger than the loop counts explain. 80 FMA / 191 instructions needs about 48 cycles per iteration (front end), which allows ≈27 flops/cycle. Problem 1 adds call overhead, not 2.5×. A busy hyper-thread sibling sharing the core's ports could explain the rest. This is a hypothesis to test, not a finding.

## r1: changes (implemented 5 December 2026; run as r1 below)

1. `rowk.h`: `tile_init`, `tile_step` and `tile` are `always_inline`, so the tile loop runs inside the row function.
2. `silu.h`: G vectors in step (every step written G times), with only `r`, `a` and the bits of `t` live and `x` re-read for the final multiply. `TK_SILU_G` defaults to 8. The bench times G = 1, 4, 8; a test checks that all three give identical bits.
3. `pool.h`: prologue (n = 0, 1), branch-free main loop with 2 pixels per iteration, epilogue (n = W, W+1 with −inf), and a separate path for −inf rows. The EMIT branch is now a template.
4. `bench_kernels.cpp`: FMA chain sweep with 1–12 chains (latency × throughput, and the peak this core gives right now), plus the SiLU variants.
5. `ece_cycle.sh` + `cpu_busy.py`: the team bench runs on the quietest physical core, and the busy % of both of its hyper-threads during the bench goes to `machine.txt`; the same is recorded for CPU 0 during `--bench-ours`.

Mac checks: syntax-only AVX2 compile OK; scalar-emulation tests PASS (SiLU group sizes bit-identical).

## r1: 6 December 2026, 05:27 UTC (`ece_results/cycle-r1/`)

All 16 build/test steps PASS, including the new SiLU group bit-identity test. Load average: 2.8 at the start, 7.7–8.6 around timing.

The team benchmark ran on **CPU 7. Its hyper-thread sibling, CPU 27, was 0.0% busy** during the benchmark; CPU 7's 90.4% is the benchmark itself. Your sequential timings ran on CPU 0, whose sibling CPU 20 was 0.4% busy. **These timings come from quiet cores** but are single runs, so repeatability is not established.

**Your kernel:** sequential within 0.3–2.0% of the 6 Dec 01:52 UTC run (e.g. C256 540.2 vs 529.7 µs; C512 1178.7 vs 1160.1 µs). r0's 9–27% slowdown was therefore the machine. The OpenMP 10-thread cells were 21–38% faster than that earlier run; this is one run, so it is not a repeatable result. Assembly counts are unchanged from r0 (same sources).

**Team-kernel reconstruction**, kernels alone in L1, core cycles:

| Kernel | r0 (CPU 2, sibling unknown) | r1 (quiet core) | Team report |
|---|---|---|---|
| 3×3 row kernel | 13.0–13.9 flops/cycle | **24.0–25.9** | 30.4–31.6 |
| 1×1 row kernel | 10.6–11.3 | **18.3–19.5** | 28.8–31.0 |
| SiLU, 8 in step | 21.2 cycles/vector | **11.07** (G = 4: 13.66, G = 1: 16.43) | 11.66 in step, 10.24 final |
| Max-pool row | 0.38–0.44 `vmaxps`/cycle | **1.01 / 0.99** (W = 20 / 80) | 1.00 |

r0 ran on an unchecked core, so r0→r1 mixes the code changes with the machine change.

**r1 assembly counts:**
- `tile` is now inlined into `row`.
- SiLU G = 8: 0 spill stores and 0 reloads (r0: 21/12); 72 FMA-family ops per 8 vectors; 22 register moves.
- Pool: the main loop has 12 `vmaxps` per 41 instructions and 1 branch.
- Row kernel, 8-channel unrolled body: 5-wide 197 instructions / 80 FMA; 6-wide 187 / 96.

**Analysis:**
- The 3×3 5-wide kernel spends 49.5 cycles per 80 FMAs (7121.6 cycles / 144 bodies). That equals 197 instructions at 4 per cycle, so it is front-end bound. The minimum is about 136 instructions.
- 1×1 spends about 66.5 cycles per 80 FMAs (4258.6 / 64), about 17 cycles more per block than 3×3, from leaving and re-entering the r and s loops after every block.

**Benchmark bug.** The FMA chain sweep reported 12 cycles per FMA with one chain and at most 1 FMA per cycle, i.e. 16 flops/cycle. That is not the core's peak: the row kernel itself reached 25.9 in the same run. The accumulators lived in memory (captured by reference), so the sweep measured a store/load round trip and the store port.

## r2: changes (implemented 5 December 2026, not yet run)

1. `rowk.h`: the pixel stride `PX` (8 or 16) is a template constant, so broadcast addresses are base + constant.
2. `rowk.h`: one-tap (1×1) path: a single loop over blocks with pointer increments.
3. `bench_kernels.cpp`: chain sweep rewritten with local accumulators in a non-inlined function.
4. `asm_probe.cpp`: probes for 1×1, 3×3 s1 and 3×3 s2 separately.
5. `test_kernels.cpp`: new test "1x1 partial last block" (C = 20), the only test that reaches the one-tap path's short last channel block. Emulation: within 2.54·10⁻⁷ of float64, 72 variants bit-identical.

Mac checks: syntax-only AVX2 compile OK; scalar-emulation tests PASS. Summation order is unchanged, so the bits should match r1 (the tests check variants against each other and against float64).

## r2: 6 December 2026 (`ece_results/cycle-r2/`)

All 16 steps PASS, including the new 1×1 partial-block test (2.04·10⁻⁷, 72 variants bit-identical). Team bench on CPU 1, sibling CPU 21 0.0% busy; sequential on CPU 0, sibling 0.4%. Single run.

- **Your kernel, sequential:** within 1.6% of the 6 Dec 01:52 UTC run (C256 527.6 vs 529.7 µs). This is the third run in agreement.
- **1×1 row kernel:** **26.9–28.7** flops/cycle at 5 wide, 25.5–26.9 at 6 wide (r1: 18.3–19.5; team: 28.8–31.0). The one-tap path closed most of the gap.
- **3×3 row kernel:** 24.7–26.2 (r1: 24.0–25.9); the compile-time stride changed little.
- **SiLU (8 in step):** 11.18 cycles/vector. **Pool:** 0.99–1.01 `vmaxps`/cycle. Both unchanged from r1.
- **Chain sweep: invalid again.** It printed ~0 cycles per FMA, so the compiler folded the calls away. Fixed for r3 with a per-iteration register barrier.

## r3: changes (implemented 6 December 2026, not yet run): measurements for slides 5 and 7

1. `layers.h`: the 24 YOLOv8n 1×1 layers (n scale, 640×640) from the public model definition. They reproduce the report's totals: 1.671 GFLOP, 1.513 with shared sums, 157.3 Mflop per upsample-fed layer.
2. `rowk.h` / `conv.h`: `upconv_direct_layer`, the 1×1 reading the small tensor at (y/2, x/2) without shared sums (slide 7's middle bar). Test: bit-identical to unfused in 36 variant × split combinations (emulation).
3. `bench_slides.cpp`:
   - **Slide 5:** the 22 layers, one core, conv + bias. Versions: row kernel (fastest candidate, and the default), Nikhil's tile (`candidate.cpp` `p5_run` variant 1, unchanged, on NCHW), and the tile plus network-layout conversion.
   - **Slide 7:** separate / direct / shared on the two upsample layers.
   - Self-checks: the layout round trip, tile vs row kernel agreement (≤ 10⁻⁵) and identical bits across the slide-7 versions.
   - The script runs it on the quiet core.
4. `bench_kernels.cpp`: FMA chain sweep with a per-iteration register barrier (r2's was folded away).

Mac: syntax-only AVX2 compile OK for all sources; emulation tests PASS. `bench_slides` needs `candidate.cpp` (AVX2), so it was not run here.

## r3: 6 December 2026 (`ece_results/cycle-r3/`)

15 of 16 steps PASS. **`bench: slides 5 and 7` FAILED** with heap corruption ("corrupted double-linked list"); no slide numbers were produced. Cause, my bug: the slide-7 scratch buffer was sized from `U.out` before `U.out` was set (16 floats instead of (H/2)·16), so `upconv_layer` wrote past it. Fixed for r4, with a size check and unbuffered output. The tested kernels were not affected: the test harness sizes scratch after setting the output.

Chain sweep (CPU 1, sibling 0.0% busy): 1 chain takes 4.955 cycles per FMA, which matches FMA latency 5. More chains gave 0.61–0.78 cycles per FMA, not the expected 0.5, so this test does not yet show the 2-per-cycle peak. Quote only the latency.

## r4: 6 December 2026, 07:51 UTC (`ece_results/cycle-r4/`): first slide numbers

All 16 steps PASS, plus the slides bench (PASS). CPU 5; its sibling was 0.6% busy during the slides bench. Single run, warm data, one core.

**Slide 5**: 22 layers, conv + bias, M cycles (team report in brackets):

| Version | Total |
|---|---|
| Row kernel, per-layer best | **49.67** (54.2) |
| Row kernel, one fixed setting | 64.68 |
| Nikhil's tile alone (NCHW, its own packing) | **54.66** |
| Tile + network-layout conversion | **69.46** (62.7) |
| Conversion alone | 14.73 |

- Tile outputs equal the row-kernel outputs exactly (max rel diff 0) on all 22 layers.
- The tile alone is faster on three 20×20 layers: b8.cv1 1.805 vs 2.007; SPPF.cv2 3.932 vs 4.109; d.cls.P5 0.190 vs 0.189, a tie. That agrees with the report's "the tile wins only in a few layers at 20×20".
- Ratios: row / (tile + layout) = 0.715 (team 0.864); row / tile alone = 0.909.
- The per-layer choice matters most for C ≥ 256 (chunked input channels): e.g. b6.cv2 3.717 vs 6.641.

**Slide 7**: two upsample layers, conv + bias + SiLU, M cycles; identical bits in all three:

| Version | Total |
|---|---|
| Separate | 18.36 (17.1) |
| Direct | 13.50 (12.3) |
| Shared | 7.86 (6.9) |

Per layer: h12 11.32 / 6.84 / 4.18; h15 7.04 / 6.66 / 3.68.

## r5: changes (implemented 6 December 2026, not yet run): remove the known measurement differences

1. **`gen_rowk.py`:** a generator for the 1×1 row kernel in assembly (5/6 wide; bias/acc). It follows the report's Listing 1 register plan: sums in ymm0–11, weights in ymm12/13, broadcasts alternating ymm14/15, the tile and block loops inside. Generated, assembled and summarized on ECE only (step "gen: 1x1 row kernel assembly"). `ConvVariant.gen` selects it; the tests run every variant with and without it (bits must be identical).
2. **`bench_slides.cpp`, slide 5 in network order:**
   - all 22 layers with SiLU where the network has it;
   - start-up choice from up to 64 candidates (tile width, chunk 0/8/16/32 blocks, loop order, prefetch, generated kernel), each timed three times with the fastest counting, kept only if > 1% faster (the report's rule);
   - then 9 passes of the 22 layers in order, each layer timed in place; median per layer, plus the sum of the fastest passes.
   - The tile path is layout → NCHW, `p5_run`, SiLU, NCHW → layout.
   - The earlier isolated warm measurement is kept for comparison.
3. **Cache state:** the network-order measurement now runs twice: "one pass old" and "producer". In the producer mode each layer's input is rewritten (untimed) just before the layer, as its producer would have done (CSV tag `5net_producer`).
4. **Remaining known differences:**
   - our own row kernel and conversion (impossible to remove without the team's code);
   - random inputs instead of activations from COCO images. Not done: it needs the full network with real weights, and the kernels execute data-independent instructions (no branches; no denormals for inputs in [−1, 1] or SiLU outputs), so the expected effect is near zero.

Mac: syntax-only AVX2 compile with and without `-DTK_GEN`; emulation tests PASS; `gen_rowk.py` byte-compiled only, not run.

## r5: 6 December 2026, 08:44 UTC (`ece_results/cycle-r5/`)

All 17 steps PASS, including the generated 1×1 kernel. It was generated on ECE, and every test variant run with it gives bits identical to the intrinsics kernel. CPU 3; sibling 0.0% busy. Single run.

**Generated kernel, assembly counts:** the 8-channel loop is 140 instructions / 80 FMA (5-wide) and 164 / 96 (6-wide), against 197 / 187 for the intrinsics kernel. That is the minimum: weights, broadcasts and FMAs plus 4 loop instructions. No spills.

**Slide 5 in network order, 22 layers with SiLU**, M cycles, sum of per-layer medians over 9 passes:

| Input state | Row kernel (per-layer choice) | Tile + layout + SiLU |
|---|---|---|
| One pass old | 60.10 | 106.55 |
| Just written by its producer | 60.12 | 106.68 |

- The generated kernel was chosen in 20 of the 22 layers. The exceptions are the two 160×160 layers, which chose 6-wide intrinsics with prefetch.
- The cache state of the input made no measurable difference (≤ 0.2%).
- Isolated warm, no SiLU (same run): row 50.00, tile 54.80, tile + layout 69.68. Slide 7: 17.96 / 13.35 / 7.61.

**Analysis:**
- Against the team's 54.2 (row) and 62.7 (tile), our row-kernel sequence is 11% higher with SiLU in network order, and 8% lower without SiLU warm. It is not known whether the team's slide-5 numbers include SiLU.
- Our tile path is far slower than the team's tile figure (106.6 vs 62.7). It converts layout → NCHW, then `p5_run` packs again, then a separate SiLU pass, then converts back. That is two extra full passes over the data, worst on the 160×160 layers (9.8 vs 3.9). The team's tile path probably packed directly from the network layout ("pack its input into its own panel and convert its output back"). Our tile path is therefore **not a fair stand-in** for theirs in network order; only the ranking (row kernel ahead) is supported.

## r6: changes (implemented 6 December 2026, not yet run): variant search

1. **`gen_rowk.py`** emits schedule variants:
   - 5-wide (6 variants): blocks per loop iteration 1 or 2; broadcast registers rotated over 2 or 4; weight registers double-buffered (12/13 and 10/11).
   - 6-wide (2 variants): 1 or 2 blocks per iteration.

   Every variant executes the same FMAs in the same order per output. The kernels are exported as pointer tables with descriptions.
2. **Per-layer search** (`bench_slides`, network order): over the intrinsics settings plus every generated variant, with the report's rule (each three times, fastest, > 1%).
3. **Table II benchmark** (`bench_kernels`): every generated variant at C = 32/64/128.
4. **Tests:** every conv and upsample variant also runs with each generated variant; the bits must be identical.

Rule for using the result: the fastest variant per layer is kept and reported, whatever it gives. Variants are never chosen to match the team's numbers.

Mac: syntax-only compile with and without `-DTK_GEN`; emulation PASS; generator byte-compiled only.

## r6: 6 December 2026 (`ece_results/cycle-r6/`)

All 17 steps PASS. All 8 generated variants are bit-identical to the intrinsics kernel in every test. CPU 1; sibling 0.0% busy. Single run.

**Generated 1×1 kernel, alone in L1** (flops/cycle; best variant per C; team Table II in brackets):

| C | Ours | Team | Best variant |
|---|---|---|---|
| 32 | **28.24** | 28.8 | unroll2 |
| 64 | **30.19** | 30.2 | unroll1 wpipe |
| 128 | **30.66** | 30.9 | unroll2 wpipe |

- These are within 0.1–2% of the team's figures, but not ahead. The intrinsics kernel reached 27.3–28.9.
- 6-wide is slower: 24.3–26.9.

**Slide 5:**

| Measurement | Row kernel | Tile | Team |
|---|---|---|---|
| Network order with SiLU | 60.22 | 106.09 (tile path) | — |
| Isolated warm, no SiLU | 49.53 | 54.57 alone / 69.40 + layout | 54.2 / 62.7 |

The variant search did not change the network-order row total from r5 (60.12 → 60.22).

**Slide 7:** 17.85 / 13.31 / 7.62 M cycles (r5: 17.96 / 13.35 / 7.61; r4: 18.36 / 13.50 / 7.86). Repeatable to within about 3% over three runs.

## r7: changes (6 December 2026, not yet run)

- The generated 1×1 kernel is also timed at C = 256 and 512 (input + weights exceed L1).
- The kernel benchmark runs three times (`bench_team.txt`, `_run2`, `_run3`) to show run-to-run spread.
- An explicit tile store/load overlap variant was considered and not built: out-of-order execution already overlaps them, so the expected gain is about 0.

## r7: 6 December 2026 (`ece_results/cycle-r7/`): final round

All 17 steps PASS. CPU 5; sibling ≤ 0.2% busy across all three benchmark runs.

**Generated 1×1 kernel, best variant per C** (median of 3 runs [min–max], flops/cycle):

| C | Ours | Team (Table II) | Note |
|---|---|---|---|
| 32 | 27.88 [27.50–28.37] | 28.8 | |
| 64 | 30.00 [29.93–30.02] | 30.2 | |
| 128 | **30.84** [30.75–30.84] | 30.9 | |
| 256 | 29.73 [28.68–29.88] | — | |
| 512 | 23.81 [22.52–24.39] | — | input + weights exceed L1 |

- C = 128 matches the team within 0.2%; C = 32 and 64 are within 1–3%.
- My prediction of about 31 at C = 256 was wrong. Above 128 channels the data no longer fit in L1, so the number falls. In the network, the chunked loop order handles this.

**Slides:**
- Slide 5 isolated warm: row 49.68, tile 55.17, tile + layout 70.20 M cycles. Network order with SiLU: row 61.19.
- Slide 7: 18.23 / 13.36 / 7.59 M cycles.

**Repeatability across r4–r7** (four runs):

| Measurement | Range |
|---|---|
| Slide 5 row best | 49.53–50.00 |
| Slide 5 tile alone | 54.57–55.17 |
| Slide 5 tile + layout | 69.40–70.20 |
| Slide 7 separate | 17.85–18.36 |
| Slide 7 direct | 13.31–13.50 |
| Slide 7 shared | 7.59–7.86 |
