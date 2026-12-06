# Team Project 4 materials review — 5 December 2026

Reviewed `teammate_slides/18645project4slidesscriptsandfinalreportforyour/`:
- `YOLOv8n_final_design_report.pdf` (8 pages)
- `YOLOv8n fast forward pass - final project video (18-645).pdf` (13 slides)
- `Speaker scripts - YOLOv8n final project video (18-645).pdf` (7 pages, dated 4 December 2026)

The review checked them against `project4.pdf` and against this repository's Project 4 work (`final_1x1.tex`, runs A/B/C). Only text was read. No code was run, and their raw measurement logs are not in this repository, so their numbers were checked only for internal arithmetic consistency.

## 1. Handout requirements

| Requirement | Team materials | State |
|---|---|---|
| IEEE double column, ≤10 pages per team | 8 pages | Met, but adding my 3-page section would make it 11 (see B1) |
| §1 Updated design, changes since the initial design, why it performs | Intro lists four changes; §III–IV; Table VI gives the steps; §IV-C explains why | Met |
| §2 Parallelization and why this scheme | §V, with measured alternatives (queue, stealing, thread count, SMT) | Met |
| §3 Plot with the baseline, across data sizes | Fig. 4 shows ours and OpenCV at 1–18 cores for 640×640 and 320×320; Fig. 2 covers every layer | Met. Only two input sizes, but the per-layer figure adds range |
| §4 Future directions | §VII | Met |
| Code and README naming the machine | "Implementation and Tests": archive layout, README for ece006 | Claimed. The zip itself was not checked here |
| Video 8–10 min, every member presents | 13 slides, 1,217 words ≈ 9:00. Junhao 4:37, Nikhil 2:09, Haining 2:15 | Met |

Internal checks that pass:
- 8.743 GFLOP / 32 = 273.2 M cycles, and 8.586 / 32 = 268.3.
- 309.1 M cycles corresponds to 27.8 flops/cycle; 871 M to 10.0; 21.0 M to 409.
- 310.4 / 32.6 = 9.52×; 310.4 / 21.0 = 14.8×.
- 309.1 − 268.3 = 40.8 M; 362.9 − 273.2 = 89.7 M; 3.1 / 46.7 ≈ 1/15.
- The script's word counts sum to 1,217. Every number in the slides and script matches the report.

## 2. Things the team materials do not account for

### B1. My Project 4 work is absent and contradicts the team's final design (decision needed)
- `final_1x1.tex` presents a different final design:
  - the 6×16 tile as "the retained microkernel";
  - my own OpenMP cost-balanced planner over five 1×1 workloads;
  - OpenCV single-Conv comparisons (7.5–8.0×, 2.4–4.5×).
- The team report never mentions any of this. In its final network:
  - 1×1 layers run on the row kernel; the 6×16 tile "wins only in a few layers at 20×20, in this run in none";
  - parallelization is Junhao's persistent pinned team with a static split, not my planner.
- Submitting both as "the final design" gives two incompatible answers for 1×1 and for parallelization.
- It would also exceed the 10-page limit (8 + 3).
- Options:
  - (a) Submit the team report as is, and treat `final_1x1.tex` as a standalone study that is not submitted.
  - (b) Add a short scoped paragraph to the team report: "standalone 1×1 study: the planner on isolated layers", with 1–2 sentences of results and a pointer to the code. Keep within 10 pages.
  - (c) If each member must submit an individual document, keep `final_1x1.tex`, but state explicitly that the network uses the row kernel and Junhao's team.
- The contributions line ("N. Sharma: 1×1 convolution (6×16 tile)") is accurate, but it credits a kernel that is not used in the final measured run.

### B2. Two different code zips
- The team report describes its archive as `tools/gen_*.py` and `src/conv2.c`, `net.c`, `team.c`, `conv1x1_nik.c`.
- My `package_zip.sh` builds `nmsharma_project4_code.zip` from `code/openmp`, which is different code.
- The team needs to agree on which zip is submitted.

### B3. Two different OpenCV baselines
| | Team | Mine |
|---|---|---|
| Model | Whole network | One Conv node per workload |
| OpenCV settings | Winograd and fusion off | Default |
| Inputs | 30 COCO images | Random [−1, 1] |
| Metric | Cycles (time × measured clock) | µs |

If both appear anywhere together, each needs its definition stated. The two sets of ratios (2.8× in the team report; 2.4–4.5× in mine) are not comparable.

### B4. Second-socket explanation conflicts
- The team measured equal working time on both sockets (7.88% vs 7.93%). They conclude the two-socket loss is waiting and region cost, not remote weights.
- `final_1x1.tex` lists "weights … first-touched on socket 0" as a likely contributor, labelled unmeasured.
- If merged or submitted together, drop that item from mine or cite their measurement.

### B5. The team's clock measurement supports my baseline finding
- The team measured 3.33 GHz with one core and 2.59 GHz with 10 cores. The ratio is 1.29, matching my 1.26–1.31× close-stage slowdown.
- My report says "we did not measure frequency". That is still true for my runs, but I can cite their measurement as supporting evidence.

### B6. Wording that could be misread (minor)
- Slide 11 and the script say "9.5 times one core, and 12.6 milliseconds". The 9.5× is in cycles. In wall time it is 93.3 / 12.6 = 7.4×, because the clock drops.
- The report explains this in "Time" (§VI), but the video does not. Suggest "9.5 times the work of one core per cycle", or quote 7.4× in time.

### B7. Small checks for the team
- **Layer count:** they say 24 1×1 convolutions. Our Step 105 fusion record counted 25 pointwise nodes per resolution, probably because of a different graph cut (detect head). Worth confirming the 24.
- **Rounding:** 10-core flops/cycle prints 264, but 8.586 / 32.6 = 263.4. This is a rounding or unrounded-cycles difference of about 1.
- **Input sizes:** only 640×640 and 320×320 are plotted. If the grader wants "a number of data sizes", Fig. 2 (every layer by FMAs per output) is the argument. Say so in the Fig. 4 text.

## 3. My parts in the video (slides 5–7)
- Every number on the slides matches the report:
  - 24 of 63 layers;
  - 62.7 vs 54.2 M cycles on 22 layers;
  - 333.2 / 330.3 / 330.9 / 334.5;
  - 43 / 19 / 16 / 34;
  - 17.1 → 12.3 → 6.9 M;
  - 78.6 vs 157.3 Mflop;
  - 19.4 → 24.7.
- I could not check any of these against raw data; the measurement logs are on the team's side.
- Slide 5 says the 6×16 tile "is fast by itself". If asked, the supporting number is my milestone's 90.9–91.0% of peak on C256 (complete call).
