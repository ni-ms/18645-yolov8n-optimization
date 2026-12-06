# Project 4 status: 1×1 convolution, OpenMP final phase

Snapshot from 29 November 2026, updated 5 December 2026 (Step 150). The detailed record is `status.md`, Steps 138–150. The plan is [PROJECT4_PLAN.md](PROJECT4_PLAN.md); the requirements are `project4.pdf` (IEEE report of at most 10 pages per team, code zip with README, and an 8–10 minute team video).

## Summary

| Area | State |
|---|---|
| OpenMP implementation (5 workloads, cost-based planner, 16/64-position blocks) | **Done.** Commit `4d53aea` on `dev/openmp-parallelism` |
| Correctness on ECE006 | **Passed in every run:** guard test 24,432 calls; 1,440 bitwise comparisons with sequential; 600 under ASan+UBSan, up to 20 threads |
| Clean timing (Phase 1) | **Done:** three non-overlapping runs A/B/C, about 4 minutes each (Steps 145–146) |
| Plots | Per-run plots exist. **No combined plot:** the full matrix is not repeatable at the 5% rule |
| Phase 2 (planner tweak) | **Not justified.** Report the two cases below as known limitations |
| Report sections (IEEE) | **Written** (3 pages when compiled in Step 147): `report/project4_final/final_1x1.tex`. Step 150 text fixes are not yet compiled; the figures must be regenerated on ECE |
| Code zip + top-level README | **Implemented:** `code/openmp/ZIP_README.md`, `code/openmp/package_zip.sh`; Mac dry run OK; clean build on ECE006 pending |
| Video | **Not started** |
| Teammate coordination on the professor's comments | **Drafted, not sent:** `PROJECT4_TEAM_MESSAGE.md` (local) |
| Submission | Not done |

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
- **Sequential baseline (Step 150):** the `close`-stage sequential and 1-thread cells of C192, C512, C80 and C384 were 1.26–1.31× slow (timed after C256's 20-thread cells). The baseline above is from the `spread` stage. `bench.cpp` now times all sequential baselines before any OpenMP team; that change has not been run yet.
- One thread reaches 84–97 GFLOP/s (clean baseline), above the 76.8 GFLOP/s nominal peak, because of turbo. Don't quote "percent of peak" at nominal frequency.

## Known limitations (for the report)

1. **The full timing matrix is not repeatable at 5%.** 45–55 of 155 cells differ between run pairs. Only the planner's 20-thread values meet the rule. ECE006 is shared; other users' processes were seen in the pre-run snapshots.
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

## Remaining work, in order

0. ECE006 (Step 150): build `bench`, regenerate the run C figures with `--seq-label spread`, copy them to `report/project4_final/figures/`, recompile the report.
1. ECE006: `bash code/openmp/package_zip.sh`, unzip into an empty folder, `bash code/openmp/run_all_ece.sh`; expect three PASS lines.
2. Send `PROJECT4_TEAM_MESSAGE.md` to Haining and Junhao; agree on the peak definition and page budget.
3. Merge `report/project4_final/final_1x1.tex` into the team report after fixing the issues in [project4/REVIEW_2026-12-03.md](project4/REVIEW_2026-12-03.md).
4. **Phase 5:** a 2–3 minute video segment (script, slides, recording).
5. **Phase 7:** individual Canvas submission of the PDF and the zip; the team submits the video. Record it in `status.md` only after confirmation.
