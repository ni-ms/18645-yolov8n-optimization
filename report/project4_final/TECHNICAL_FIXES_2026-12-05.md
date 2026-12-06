# Project 4: kernel decision, code merge and technical fixes (5 December 2026, Step 152)

**Scope.** I read the team report (8 pages), the 13 slides and the speaker script as text, and recomputed every number I could from the others. I recomputed the OpenMP study figures from `ece_results/p4-20261206T015235Z/bench_ours.csv`. I ran no code and compiled nothing on the Mac. I did not check the assembly listings against generated code; per AGENTS.md rule 10, that has to happen on ECE. The team's raw logs are not in this repository, so items in section 3B need Junhao's data.

---

## 1. Kernel conclusion: use the team's (row kernel)

The final network runs every 1×1 layer on the row kernel. Do not present the 6×16 tile as the final 1×1 kernel anywhere: not in the PDF, the slides, the zip README or the video.

Why:
- **Same run, same network, same 22 layers:** the tile takes 62.7 M cycles and the row kernel 54.2 M. The per-layer autotuner kept the tile as a candidate, and it won no layer in the final run.
- **Layout:** the network stores activations as `[C/8][H+2][W+2][8]`. The tile keeps positions in its lanes, so in the network it has to pack its input and convert its output. The row kernel reads and writes the layout directly.
- **Changing the layout won't help:** all 1×1 layers together are 61.3 M of 309.1 M cycles (47.3 M at peak). Even a perfect 1×1 kernel saves at most about 4.5% of the image. Changing the layout would also hurt the 3×3 layers, which are 66% of the flops.

What you can claim (all of it is accurate):
1. You designed and validated the 6×16 register plan. On its own it reached 90.9–91.0% of peak on C256/S400/O256 for a complete call, packing included, and 97.6–98.5% in the hot loop.
2. In the network the conversions made it lose: 62.7 vs 54.2 M cycles.
3. The 6-pixel row kernel uses the same register plan with the roles of the axes swapped:
   - 12 sums;
   - 2 vector loads and 6 broadcasts per step;
   - each loaded vector feeds 6 FMAs and each broadcast feeds 2.

Say "the same register plan", not "derived from my tile", unless Junhao agrees with that history.

---

## 2. Code: one zip, identical for all three

The handout asks for one report and one code zip per team, each uploaded individually on Canvas. The team report's "Implementation and Tests" section describes one archive (`tools/`, `src/`). All three of us must therefore upload **the same zip**, and it must match that description. If my `nmsharma_project4_code.zip` goes in alone, the report's description of the code is false for my submission.

### Merge plan (packaging only; no code changes)
1. **Base:** Junhao's integrated tree, at the exact commit that produced the 4 December numbers. It already contains all three members' final kernels:
   - Junhao: row kernel and SiLU (`gen_rowk.py`, `gen_silu2.py`, `conv2.c`, `team.c`, `net.c`);
   - Haining (joint with Junhao): pool row kernel, fused pools, arena and views (`gen_pool.py`, `pool3.c`, `net.c`);
   - you (joint with Junhao): the tile port and the shared-sum upsample (`gen_nik_asm.py`, `conv1x1_nik.c`, `conv2.c`).

   Ask Haining to confirm his final code is in that tree. His milestone code does not need to be in the zip.
2. **Your OpenMP study (optional):** include it only if the report gets the scoped paragraph in section 4. Put it under `studies/1x1_openmp/`:
   ```sh
   bash code/openmp/package_zip.sh "$TMPDIR"
   ```
   Unzip the result into `studies/1x1_openmp/`. It runs from that folder with `bash code/openmp/run_all_ece.sh`. Store `code/optimized` as a real folder, not a symlink: graders unzipping on Windows lose symlinks.
3. **One top-level README:**
   - machine: ece006, 2 × E5-2640 v4;
   - GCC 8.5 and the flags;
   - build, test and benchmark commands;
   - where the ONNX weights and the 30 COCO images come from, and the OpenCV 4.12 setup;
   - which command produces each table and figure;
   - one line for each `studies/` folder.
4. **Code freeze:** no source change after the 4 December run. Any change means rerunning everything the report quotes.
5. **The report's file list must match the zip.** The script also cites these files, which the report's list omits:
   - `src/measure.c`;
   - `src/bench_par.c`;
   - `scripts/opencv_par.py`;
   - `tools/gen_nik_asm.py`;
   - `src/conv1x1_nik.c`.

   Either add them to the report's list or say "among others".
6. **Clean test on ece006, ideally by someone who did not build the zip:**
   1. new empty folder → unzip → build → all tests PASS;
   2. record `sha256sum` of the zip;
   3. everyone uploads that exact file and the same PDF.

---

## 3. Technical issues, most serious first

### 3A. Wrong as written: fix these

| # | Where | Problem | Replacement |
|---|---|---|---|
| A1 | Report §V-D ¶1 | "the image runs 14.80 times as fast as on one core". 14.80 is a ratio of cycles. In time, 93.3 / 8.1 ms = **11.5×**, because the clock falls 3.33 → 2.59 GHz | "…and the image takes 14.80 times fewer cycles than on one core; because the clock falls, it takes 11.5 times less time (93.3 → 8.1 ms)." |
| A1 | Report §V-D ¶1 | "9.53 times one core" | "9.53 times the flops per cycle of one core (7.4 times in time: 93.3 → 12.6 ms)" |
| A1 | Report §V-D, last ¶ | "run 16.3–17.2 times as fast as on one core at 80×80, 14.6–15.3 … 10.0–11.8 …": same cycles-vs-time problem | "take 16.3–17.2 times fewer cycles than on one core at 80×80, …" |
| A1 | Table V header | "× one core" | "× one core (cycles)" |
| A1 | Slide 11 | "9.53× one core, on 10 cores" sits next to "12.6 ms", so it reads as a time speedup | "7.4× faster in time on 10 cores (9.53× in cycles)" |
| A1 | Script, slide 11 | "9.5 times one core, and 12.6 milliseconds" | see section 5 |
| A2 | Slide 10 and script | "346 → 190" credits the prefetch fix with the drop from 346. Per §IV-A, 346 k is the mid-project pool kernel; the fused pass was **313 k**; the fix took **313 → 190** | Slide: "313 → 190 thousand cycles (346 with the mid-project kernel; 112 at peak)". Script: section 5 |
| A3 | Our own [FINDINGS §7.3](FINDINGS_2026-12-05.md) and the 5 Dec video advice | "within 10⁻⁵ of OpenCV". The report says something else: the final outputs agree **with the mid-project code** within 10⁻⁵ of the largest output, and the mid-project code had been checked against OpenCV | Put on a slide only what the report says. Better: run one direct check of the final version against OpenCV on ece006 (maximum \|diff\| / maximum \|output\| over the 30 images); after that, "within X of OpenCV" is true |
| A4 | Report §III-B | "largest relative error against float64 is 2.9·10⁻⁷" has no input range. For x below about −87, 1 + e^(−x) > 2^126 and `vrcpps` returns 0 (Intel flushes tiny reciprocals). The output is then 0 and the relative error is 100%, although the absolute error is under 10⁻³⁶. | "…is 2.9·10⁻⁷ for x in [a, b] (every SiLU input of the 30 images)." Junhao fills in the range he tested |
| A5 | Report §IV-B "L2" | "weights 0.1 to 0.5 MB" at 20×20 with 256–512 input channels. The 3×3 Detect convolutions at 20×20 read 256 channels: 256·64·9·4 B = **0.59 MB** and 256·80·9·4 B = **0.74 MB** | "0.1 to 0.7 MB" (or state that the sentence is about 1×1 layers) |
| A6 | Report §VI "Repeatability" | "The last step, 1.7M, is as large as the spread of the passes". The passes differ by 0.7–1.3% = 2.2–4.0 M cycles, so 1.7 M is *smaller* than the spread | "…is smaller than the spread between passes (2.2–4.0M), but it appears in every pass (1.3 to 2.3M) and agrees with the 2.5M expected…" |
| A7 | Report §VII | "On a CPU with AVX-512 … a peak of 64 flops per cycle". That holds only with two 512-bit FMA units; some AVX-512 Xeons have one | "On a CPU with two AVX-512 FMA units …" |
| A8 | Script, slide 6 | "and keeps the fastest". The slide and the report say "only if it is more than 1% faster" | "…and keeps the fastest, if it beats the default by more than 1 percent." |
| A9 | Script, slide 13 | "more fusion would not pay" is broader than the report, which only says fusing consecutive layers row by row is not the next step (cold data ≤ 3.1 M) | "Fusing consecutive layers could save at most those 3 million cycles, so it is not the next step." |
| A10 | Slide 11 and script | "contiguous share of a layer's output rows". The units are (output row × 16-channel group), in the loop order chosen for each layer; with channel groups outermost, a share is a range of groups, not rows | "Each thread takes an equal, contiguous share of the layer's output: rows × groups of 16 channels." |

### 3B. Might be wrong: Junhao must confirm from the data

| # | Where | Question |
|---|---|---|
| B1 | Report §IV-C "Hardware use" | "1.70 [µops per cycle] are FMAs of the convolutions". But 27.8 flops/cycle ÷ 16 flops per FMA = **1.74**, and 8.586 G / 16 / 309.1 M = 1.736. Either correct it to 1.74, or name the counter run (1.70 implies about 316 M cycles) |
| B2 | Slide 5 (yours), bottom line | "In the network the 1×1 layers went from 19.4 to 24.7". In Table IV, 19.4 is the *mid-project network*. The tile in the network computes to 1.355 GFLOP / 62.7 M = 21.6 flops/cycle on the 22 layers, so 19.4 is probably the per-tile kernel, not your tile. Under a "6×16 tile vs row kernel" slide, viewers will read 19.4 as the tile. Relabel it "mid-project network (per-tile kernel, SiLU in tile)" or remove it |
| B3 | Baseline scope (§VI, slides 2 and 12) | The counts (63 convolutions, 16 concatenations, 8 splits) mean our pass ends at the three per-scale Detect outputs. The full ONNX graph also has DFL (one more 1×1 convolution), reshape, concatenation, sigmoid and box decoding. Does the timed OpenCV `forward()` stop at the same nodes? If not, say so, or time OpenCV on the truncated graph |
| B4 | §IV-B | 5-wide in 43 layers + 6-wide in 19 = 62 of 63 convolutions. Say what the 63rd uses (RGB variant? per-tile kernel? cf. Table IV footnote c) |
| B5 | §VI / Fig. 4 | At 320×320 on one core the text says 27.2 and Fig. 4 shows 27.0. Add the same "series vs final version" note the caption gives for 640 (27.7 vs 27.8) |
| B6 | Abstract | Its 10- and 18-core numbers are from the per-layer-SiLU-order series (310.4 M cycles on one core), not the 309.1 M final version; the body and Table V say so. Add "(Table V series)" or a short clause |
| B7 | Contributions and script, slide 5 | "the 1×1 row kernel and the fused upsample … are joint work of N. Sharma and J. Yan", and the script line "which Junhao and I wrote together". Nothing in this repository records that work. **Only you can confirm it.** If it is not accurate, change the line and the script; a false credit claim is worse than any number |

### 3C. Minor precision: cheap, do them

- **§V-C, SMT.** "Two threads per core … gave 42.4 against 42.7M": SMT measured 0.7% *faster*. Add "within the spread of the passes", so the decision to use one thread per core follows from the data.
- **§IV-B.** "No setting wins everywhere" follows from the per-layer timings, not from four whole-network totals. Say "(per layer)".
- **Slide 2 footnote.** OpenCV's 871 M is time × measured clock, not counted cycles. Add that to the slide footer, as Table VI does.
- **Slide 10.** The pools are 190 k of 309 M cycles, about 0.06% of the image. Say it once, so the 53 seconds read as a counter-driven diagnosis, not a speedup claim.
- **Baseline transparency (optional).** OpenCV runs with Winograd and fusion off, and that is stated. If someone has 10 minutes on ece006, add OpenCV's default time in one sentence. Graders often ask.

---

## 4. Optional scoped paragraph for the team report (≈ ¼ column; stays under 10 pages)

Use it only together with `studies/1x1_openmp/` in the zip. Numbers are from run `p4-20261206T015235Z`: the corrected benchmark order, built from the unzipped package, all three checks PASS. The speedups are in time, against our own sequential kernel. It deliberately contains no OpenCV ratio, because that baseline is defined differently from the team's.

> *Standalone study.* Before the integration, N. Sharma parallelized the mid-project 6×16 tile with OpenMP on five isolated 1×1 layers of the network (NCHW layout, random inputs). A work item is a block of 16 or 64 positions times a range of 6-channel groups. Each thread gets one contiguous range of equal modelled cost, which is a static split like the one above, and every plan gives the bits of the sequential kernel (1,440 comparisons on ece006). In one run, 10 threads on one socket were 7.2–7.6 times faster in time than the sequential kernel on the three largest layers, and 20 threads on both sockets 7.4–8.0 times. The second socket added only 0.98–1.04×, and slowed the smallest layer (80 channels, 58 µs sequential) to 0.83×. Like the 20×20 layers above, layers this short gain little from the second socket. The code is in `studies/1x1_openmp`.

Do **not** bring over these items from `final_1x1.tex`:
- "retained microkernel";
- "weights first-touched on socket 0" (the team measured equal per-socket work);
- "we did not measure frequency" (the team did);
- GFLOP/s against a 76.8 nominal peak.

---

## 5. Script replacements

**Slide 5 (Nikhil), ≈ 120 words, +10 s:**
> Thanks, Junhao. I am Nikhil. The 1 by 1 convolution is 24 of the 63 layers, and we built it twice. My mid-project design is a tile of six output channels times sixteen positions, with the positions in the SIMD lanes. On its own, on the 256-channel layer at 20 by 20, it reached 91 percent of peak for a complete call. But our network stores eight channels per pixel, so there the tile must pack its input and convert its output. The row kernel uses the same register plan with the axes swapped: twelve sums, two vector loads and six broadcasts, with the output channels in the lanes. It reads the tensor as it is stored. On the same 22 layers the tile needs 62.7 million cycles and the row kernel 54.2, so the network uses the row kernel.

If B7 is confirmed, add "which Junhao and I wrote together" after "The row kernel".

**Slide 10 (Haining), last sentences:**
> Now the store buffer is full in 8 percent of the cycles, and the pools take 190 thousand cycles instead of 313. With our mid-project kernel they took 346. That is a tiny part of the image, but it shows the counters finding a cause the code does not show. Back to Junhao.

**Slide 11 (Junhao), last sentences:**
> On the ten cores of one socket each core still delivers 26.4 flops per cycle, against 27.7 alone: 9.5 times the work per cycle of one core. With ten cores busy the clock drops from 3.3 to 2.6 gigahertz, so in time an image goes from 93 to 12.6 milliseconds, 7.4 times faster. With 18 cores on both sockets it takes 8.1 milliseconds.

**Video idea from 5 Dec, a caution:** show "our" bounding boxes only if our code actually decodes boxes. Per B3 it probably stops at the Detect tensors. Never present OpenCV's boxes as ours.

---

## 6. Checked and correct (no action)

All of the following recompute correctly:

**Peak and totals**
- 8.743 / 32 = 273.2 M; 8.586 / 32 = 268.3 M.
- Table I row sums.
- The 2 × 157.3 → 78.6 Mflop shared-sum arithmetic.

**Layer and buffer counts**
- 63 convolutions, 57 with SiLU, 24 1×1, 7 stride-2, 6 with shortcut, 16 concatenations and 8 splits.
- 614 KB = 9,600 lines.
- The 6.5 MB first-layer output, with 2.8 M cycles at peak.

**Ratios and limits**
- 27.8, 26.4, 22.7, 409 and 10.0 flops/cycle.
- 9.53× and 14.80× (in cycles).
- 3.33 / 2.59 GHz against every ms column.
- The SiLU limit formula: 30.9 / 19.5 / 18.2.
- Table IV left and right halves; 46.7 = 22.0 + 21.6 + 3.1.
- Table VI flops/cycle and ms.
- The 320×320 cycles.

**Machine facts**
- FMA on p0/p1 with latency 5; vmaxps on p1 only with latency 3; 2 loads + 1 store per cycle on Broadwell.
- The pool recurrences and the 5-of-5 window.
- The SiLU range reduction and 2^n construction (as math, not as assembly).

---

## 7. Review of the second feedback (Step 153)

**Agrees with this file:**
- the team design is the final design;
- one team zip;
- keep the team's OpenCV baseline and don't mix it with mine;
- slide 11: 9.5× is in cycles, 7.4× in time;
- don't fix or rerun `code/openmp`;
- the clean-unzip test is mandatory.

The ratio of `close` to `spread` sequential in run `p4-20261206T015235Z` is 0.994–1.015×. Checked against `run.log`.

**Corrections to that feedback:**
1. **"< 10⁻⁵ vs OpenCV" (its row 7 and demo item 3)** is not established. The same issue as A3.
2. **"~0.05% pool share"** is wrong: 190 k / 309.1 M = **0.06%**.
3. **Second socket: "proves … shared memory traffic did"** goes beyond the evidence:
   - equal per-socket work *indicates* that remote weights are not the cause;
   - the team report gives no cause for the 11.4% slower work;
   - don't add one.
4. **The `code/openmp` "bugs" are not correctness bugs.** Every plan passed 1,440 bitwise comparisons, 600 under ASan+UBSan, and the guard test.
   - First touch of `scratch_` in the constructor: a NUMA placement limitation, already listed as future work.
   - C384, last 4-position block: chunks other than the last pack and compute nothing, and the cost model doesn't price this. A performance-model inaccuracy, not wrong output.
   - "Loses to panel64 on C192@20": false in the newest run (auto 60.1 µs vs panel64 82.3 µs). It held only in runs B and C.
   - Two claims are true but already documented:
     - auto64 beats auto on C256@20 (66.6 vs 71.4 µs);
     - C80 at 20 threads is slower than at 10.
   - Four workloads use the general path: by design, and documented.
   - `run() const` with `mutable scratch_` is not reentrant across concurrent calls on one object. Each call's threads use disjoint slices, so there is no race within a call. Document it as a limitation if the code ships.
5. **Demo item 3 (boxes produced by our network):**
   - only if the code really decodes boxes; per B3 it probably ends at the Detect tensors;
   - if the post-processing is added in Python, say so on screen;
   - not a 5-minute job.
6. **Optional unified rerun (its item 4): skip it.** It is Junhao's binary, and it would force re-editing every number in the report, slides and script just before submission. The benefit (20 cores instead of 18) is small.

**It misses:**
- A1 in the report text (§V-D "14.80 times as fast" = 11.5× in time);
- A2 (313, not 346);
- A4–A7;
- B1–B7, including the authorship confirmation and the end node of the OpenCV graph.

---

## 8. Plan for full marks, against each `project4.pdf` item (Step 154)

| Handout item | State now | Gap | Action |
|---|---|---|---|
| 1. Updated design and why it performs | Strong (§III–IV, Tables II–IV) | Technical fixes A/B | Apply §3 |
| 2. Parallelization and why | Strong (§V, measured alternatives) | A1 wording | Apply A1 |
| 3. Plot: baseline and ours on the same plot, across data sizes | Fig. 4: two input sizes only | **Weakest item** | Input-size sweep (below) |
| 4. Future directions | Present (§VII) | A7 | Apply A7 |
| Zip with README naming the machine | Described in the report, not yet checked | Matching the report; clean unzip | §2 steps 1–6 |
| Video, 8–10 min, every member | Script 9:00, all three | Wording; balance 4:37 / 2:09 / 2:15 | §5; give Nikhil or Haining one more slide |
| +10% video bonus | Static slides | Production | Below |

**Input-size sweep (Junhao's binary on ece006, ≈ 30–60 min):**
- **Sizes:** 256, 320, 416, 512, 640 and 800, all multiples of 32.
- **Configurations:** 1 core and 10 cores.
- **Systems:** ours; OpenCV with the same algorithm (Winograd and fusion off); OpenCV default.
- **Plot:** one figure, x = input size (or GFLOP per image), y = flops per cycle per core (or ms per image, log scale).
- **Checks:** confirm first that the code accepts the other sizes, and how OpenCV gets the ONNX at each size (dynamic axes or a re-export).
- **Labels:** if fewer images or passes are used than in the main run, say so in the caption.
- **Fallback if the code is fixed to two sizes:** keep Fig. 4, and say in its text that Fig. 2 covers every layer size.

**Low-cost credibility additions (≈ 15 min on ece006):**
1. A direct check of the final version against OpenCV: max |diff| / max |output| over the 30 images. This makes a "matches OpenCV" statement on a slide true.
2. OpenCV default time at 1 and 10 cores: one sentence in §VI and on slide 12.

**Video bonus:**
- **Hook (15 s):** a 262 ms → 8.1 ms race bar. Detection boxes only if our code decodes them, otherwise labelled as the reference output.
- **Animated builds instead of text boxes:**
  - slide 3: the register tile filling;
  - slide 4: 8 vectors in step vs 8 phases;
  - slide 5: the tile rotating 90° into the row kernel (6×16 ↔ 6 px × 16 ch), with 91% → 62.7 vs 54.2;
  - slide 7: one half-resolution sum fanning out to a 2×2 block;
  - slide 8: arena lifetime bars;
  - slide 10: the store buffer filling, then draining with `prefetchw`.
- **Live proof:** a sped-up 10–15 s ece006 terminal clip showing tests PASS and the benchmark printing.
- **People:** webcam picture-in-picture for each speaker at hand-overs.
- **Sound and length:**
  - record each speaker separately with a close microphone;
  - match loudness across speakers;
  - cut dead air;
  - keep it at 9:00–9:30.
- **Captions** with numbers exactly as on the slides.
- **End card:** the three headline numbers, names, and "code and README in the submission".
