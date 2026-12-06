# Team-design kernels: row kernel, SiLU, max-pool and the fused passes

This folder is a **C++/AVX2-intrinsics reconstruction** of the kernels and fused passes described in the team's final design report (`teammate_slides/…/YOLOv8n_final_design_report.pdf`, 4 December 2026, Sections III–V). It was written from the report text alone. Junhao's integrated tree, with `tools/gen_rowk.py`, `gen_silu2.py`, `gen_pool.py`, `src/conv2.c`, `net.c`, `team.c` and `conv1x1_nik.c`, is not in this repository. **This is not that code.** Its numbers in the report are not evidence for this folder, and the reverse holds too.

State on 5 December 2026: **implemented**. The AVX2 path passes a syntax-only compile; no code was generated. The scalar emulation passes the logic tests on the Mac. **Not yet built, tested or timed on ece006.**

## What is here

| File | Report | What it implements |
|---|---|---|
| [layout.h](layout.h) | IV-B | One layout `[C/8][H+2][W+2][8]` with a zero ring (3×3 padding); concatenation as channel views of one buffer |
| [rowk.h](rowk.h) | III-A, Listing 1 | The row kernel: a tile of 5 or 6 pixels × 16 output channels (10/12 sums, 2 weight vectors, 1 broadcast per pixel). The tile loop runs inside the kernel. Sums start from the bias, from stored partial sums or from `t[x/2]`. One kernel covers 3×3 s1, 3×3 s2, RGB (C=3) and **1×1 (one tap)**. Weights are packed `[K/16][C/8][taps][8][16]`, so one step reads one 64-byte line |
| [silu.h](silu.h) | III-B, Listing 3 | SiLU without a divide or a float-to-int conversion: `t = x·(−log2e)+M`, `r = −x − n ln2`, degree-4 `p(r)`, `2^n` from the bits of `t` (clamp, shift), `vrcpps` plus one Newton step. The shortcut variant does the last multiply as an FMA. 8 vectors per iteration |
| [conv.h](conv.h) `conv_layer` | IV-A, Listing 2, V-B | **Fused conv + bias + SiLU + shortcut pass.** SiLU runs on each finished row while it is in L1. Input channels are processed in chunks, and the chunk loop is outside the row loop. Loop order is groups-outer or rows-outer. Work is split statically: thread `t` of `p` takes units `[n·t/p, n·(t+1)/p)` of (row × 16-channel group) |
| [conv.h](conv.h) `upconv_layer` | IV-A, Listing 5 | **Fused 2× upsample + concat + 1×1 with sums shared per 2×2 block.** `t = bias + W_up·up[yh]` is computed once at half resolution (`rowk1`). Both full-resolution rows start from `t[x/2]` and add the other channels (`rowk1h`). The upsampled tensor is never written. The sum order is unchanged, so the output has the same bits |
| [pool.h](pool.h) `pool_row` | III-C, Listing 4 | Max-pool 5×5 row kernel: 3 `vmaxps` per pixel along the row (`p`, `q`, `h` carried in registers), 3 more across rows through line buffers, so 6 per output vector; −inf padding |
| [pool.h](pool.h) `sppf_fused` | IV-A | **The three SPPF pools as one pass.** Each row that pool 1 completes goes straight through pools 2 and 3, and each result is written into its channel range of the concat buffer. The next output row is requested with `prefetchw`. Work is split by 8-channel blocks |
| [test_kernels.cpp](test_kernels.cpp) | "Implementation and Tests" | float64 references; bit identity across variants, splits and fused/unfused |
| [bench_kernels.cpp](bench_kernels.cpp) | Tables II–III, Fig. 1 | Each kernel alone in L1: flops/cycle, SiLU cycles/vector, `vmaxps`/cycle (perf core cycles) |

Summation order of every convolution output: bias, then for each 8-channel block, each tap, each channel in the block. Tile width, prefetch, loop order, thread split and chunk size (whole blocks) therefore leave the bits unchanged. The fused upsample also matches the unfused layer bit for bit.

## Differences from the team's code (interpretations)

1. **Intrinsics, not generated assembly.** The register plan and loop nest follow the report, but the instruction order is the compiler's. So the SiLU kernel does **not** reproduce the eight-phase software pipeline `D = (0,3,5,8,11,14,16,19)`, which needs the generator, and is expected to be slower than 10.24 cycles/vector. The team's measured 1×1 and 3×3 flops/cycle do not carry over.
2. **SiLU coefficients.** The report gives no values. A Remez fit used here gives 4.3·10⁻⁷ relative error in `e^r`; the whole SiLU measures 7.5·10⁻⁷ in the emulation. The report quotes 2.9·10⁻⁷ for the team's kernel. Inputs must satisfy |x| < ~2.9·10⁶ (the rounding constant `M`).
3. **Prefetch variant.** The report does not say what the prefetch candidate fetches. Here it fetches the next tile's input lines.
4. **Per-layer selection by timing, the persistent spinning thread team, the arena and the network driver** are not included. `ConvVariant` holds one candidate. The `(tid, p)` arguments are the static split that a team would call.
5. **Not included:** the half-resolution-read variant without shared sums (12.3 M cycles in the report), and the mid-project 6×16 tile, which is `code/optimized/`.

## Build and run (ece006 only)

```sh
cd code/team_kernels
make                       # g++ -O3 -std=c++17 -mavx2 -mfma -mprfchw
./test_kernels --full      # expect "PASS (0 failures)"; --full adds YOLOv8n layer sizes
taskset -c 2 ./bench_kernels
```

`make check-logic` builds the scalar emulation (no AVX2). It checks indexing and fusion logic only. It is not the target kernel, and its results are not native evidence.

## Inspect the generated assembly (ece006 only)

Never generate or inspect this assembly on the Mac (AGENTS.md rule 10). On ece006, `make asm` compiles [asm_probe.cpp](asm_probe.cpp), which has one out-of-line `probe_*` function per kernel. It writes `asm_out/team_kernels.s` (Intel syntax), `.o` and `.dis`, and prints an instruction inventory using [asm_summary.py](asm_summary.py). What to look for:

| Probe | Expected in the innermost loop |
|---|---|
| `probe_rowk_5w_*` | per channel step: 2 weight loads, 5 `vbroadcastss`, 10 FMAs; the 8-channel unrolled body has 16 loads, 40 broadcasts, 80 FMAs; **0 ymm↔stack** |
| `probe_rowk_6w_*` | 2 loads, 6 broadcasts, 12 FMAs per step (all 16 ymm registers in use); **0 ymm↔stack** |
| `probe_rowk_5w_half` | the same loop; only the sum loads at the tile start use `t[x/2]` |
| `probe_silu*` | per 8 vectors: 8 `vrcpps`, about 72 FMA-family ops, 8 `vpmaxsd`/`vpminsd`/`vpslld`; check whether constants are memory operands or spilled |
| `probe_pool_row` | 6 `vmaxps` per pixel; `prefetchw` present (needs `-mprfchw`) |

## Iteration loop: inspect, change, retest (ece006)

Each round runs `bash code/team_kernels/ece_cycle.sh <label>` from the repository root on ece006. The script does four things:

1. Records the machine, git state, load and source SHA-256 hashes.
2. Writes instruction-count summaries for `candidate.cpp`, `pointwise_omp.cpp` and the team kernels.
3. Runs every test: the 1×1 guard, the 1×1 OpenMP bitwise check, and the team tests (native and ASan+UBSan).
4. Times the team kernels alone. Add `--bench-ours` to also time the 1×1 OpenMP code at 1, 10 and 20 threads.

Only `results/cycle-<label>-<UTC>/export/` is copied back. It holds counts, logs and CSVs, with no instruction text. The raw `.s`/`.dis` files stay on ECE.

## Mac logic check, 5 December 2026 (emulation, not evidence)

`clang++ -O2` scalar-emulation build: all tests PASS. The checks:

- SiLU: 7.49·10⁻⁷ max relative error.
- 7 convolution configurations: each within 5.6·10⁻⁷ of float64, and 72 variant × split combinations bit-identical.
- Fused upsample + 1×1: bit-identical to unfused in 72 combinations.
- Fused SPPF: equals three separate pools and the scalar reference.

AVX2 path: `clang++ -target x86_64-apple-macos13 -fsyntax-only -mavx2 -mfma -mprfchw`, no errors.
