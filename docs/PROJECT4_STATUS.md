# Project 4 status: 1×1 convolution, OpenMP final phase

Updated 6 December 2026. The [team handout](../project4.pdf) requests a team IEEE report (10 pages maximum), an implementation ZIP with a README, and an 8–10 minute video featuring all team members. Each member submits the PDF and ZIP separately on Canvas.

The integrated network uses the one-tap row kernel and a persistent pinned team. The [standalone report](../report/project4_final/final_1x1.pdf) covers five isolated layers using the OpenMP planner. Its refreshed figures show run C with the spread-stage sequential baseline. The [reordered run](../ece_results/p4-20261206T015235Z/) supplies separate corroborating timings. All of those measurements precede the smaller-team fix on main. That fix has a nested-region regression test awaiting native execution.

## Headline results (three runs A/B/C, close placement, median µs)

The repeatable cell is the planner at 20 threads: it differs by at most 4.3% between runs on every workload (corrected in Step 147 from 3.8%).

| Workload | Sequential (`spread` stage, B/C) | Planner, 20 threads | GFLOP/s | Panels only, 20 threads | OpenCV, best thread count | Planner vs OpenCV, both 20 threads |
|---|---|---|---|---|---|---|
| C256/S400/O256 | 543 / 540 | 70.7–71.0 | ~740 | 130–135 | 224–263 | 4.4–8.1× |
| C192/S1600/O64 | 466 / 446 | 59.4–59.7 | ~660 | 52–63 | ~269 | 9.5–9.7× |
| C512/S400/O256 | 1164 / 1158 | 144.4–148.2 | ~710–726 | 278–299 | 354–384 | 3.0–3.9× |
| C80/S400/O80 | 57.4 / 56.9 | 13.8–14.4 (9.6–9.9 at 10 threads) | ~360 | ~15.5 | 59–61 | 9.0–9.7× |
| C384/S100/O256 | 228 / 223 | 38.6–40.1 | ~500 | 142–148 | 94–99 | 3.8–4.2× |

- OpenCV at 20 threads varies a lot between runs (C256: 308–577 µs), so ratios against it should be quoted as a range. OpenCV's best thread count is more stable.
- Run A's sequential values are outliers (two workloads in each stage are 1.7–1.9× slower). Use runs B and C for sequential baselines.
- **Sequential baseline (Step 150):** the `close`-stage sequential and 1-thread cells of C192, C512, C80 and C384 were 1.26–1.31× slow (timed after C256's 20-thread cells). The baseline above is from the `spread` stage. `bench.cpp` now times all sequential baselines before any OpenMP team; the reordered run measured close/spread sequential medians within 1.51% on every workload.
- One thread reaches 84–97 GFLOP/s (clean baseline), above the 76.8 GFLOP/s nominal peak, because of turbo. Don't quote "percent of peak" at nominal frequency.

## Known limitations (for the report)

1. **The full timing matrix is not repeatable at 5%.** 45–70 of 155 cells differ between run pairs. Only the planner's 20-thread values meet the rule. ECE006 is shared; other users' processes were seen in the pre-run snapshots.
2. **C80 at 20 threads is slower than at 10** (about +45%) in all three runs, while panels only stays flat. The planner over-splits this tiny workload.
3. **C192 at 20 threads:** panels only beats the planner by about 11% in 2 of 3 runs (about 7 µs).
4. The 7→10-thread dip seen earlier did not reproduce (run B only), so it is not a property of the planner.
5. **The second socket adds little:** 10→20 threads gives 0.99–1.10× on four workloads and 0.67–0.69× on C80 (runs A and C).

## Evidence locations

- Runs: `/Users/nikms/Documents/cmu/fastcode/project2_1x1/ece_results/p4-20261129T005459Z` (A), `…T010629Z` (B), `…T012933Z` (C). Exclude `…T003411Z`, whose runs overlapped.
- Analysis tables: `ece_results/analysis_phase1/`, `analysis_phase1_BC/`, `analysis_phase1_AC/`.
- Plots: each run's `plots/` folder (run C is the cleanest).
- Scripts: `code/openmp/plot_parallel.py`, `code/openmp/analyze_phase1.py`.
- ECE environment: repository `/scratch/nmsharma/18645-yolov8n-optimization`. OpenCV runs through `/scratch/nmsharma/cv-venv` and needs `PYTHONPATH` pointed at `/scratch/nmsharma/project2_1x1/.venv-target/lib64/python3.11/site-packages/cv2/python-3.11` and `LD_LIBRARY_PATH` at `/scratch/nmsharma/project2_1x1/build/opencv-reference/install/lib64`.

## Submission checks

Use the integrated team archive named by the team paper. From a clean extraction on ECE006, follow its top-level README, run the integrated correctness checks, and reproduce a reported end-to-end configuration. Record the archive SHA-256 and command with the result. The standalone ZIP covers the five-layer experiment. The team's recording, timed rehearsal and individual submissions require confirmation.
