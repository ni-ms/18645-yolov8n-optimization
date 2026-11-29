# Project 4 status: 1×1 convolution, OpenMP final phase

Snapshot from 29 November 2026. The detailed record is `status.md`, Steps 138–146. The plan is `PROJECT4_PLAN.md`; the requirements are `project4.pdf` (IEEE report of at most 10 pages per team, code zip with README, and an 8–10 minute team video).

## Summary

| Area | State |
|---|---|
| OpenMP implementation (5 workloads, cost-based planner, 16/64-position blocks) | **Done.** Commit `4d53aea` on `dev/openmp-parallelism` |
| Correctness on ECE006 | **Passed in every run:** guard test 24,432 calls; 1,440 bitwise comparisons with sequential; 600 under ASan+UBSan, up to 20 threads |
| Clean timing (Phase 1) | **Done:** three non-overlapping runs A/B/C, about 4 minutes each (Steps 145–146) |
| Plots | Per-run plots exist. **No combined plot:** the full matrix is not repeatable at the 5% rule |
| Phase 2 (planner tweak) | **Not justified.** Report the two cases below as known limitations |
| Report sections (IEEE) | **Not started** |
| Code zip + top-level README | **Not started.** `code/openmp/README.md` exists |
| Video | **Not started** |
| Teammate coordination on the professor's comments | **Not started** |
| Submission | Not done |

## Headline results (three runs A/B/C, close placement, median µs)

The repeatable cell is the planner at 20 threads: it differs by at most 3.8% between runs on every workload.

| Workload | Sequential (B/C) | Planner, 20 threads | GFLOP/s | Panels only, 20 threads | OpenCV, best thread count | Planner vs OpenCV, both 20 threads |
|---|---|---|---|---|---|---|
| C256/S400/O256 | 538 / 534 | 70.7–71.0 | ~740 | 130–135 | 224–263 | 4.4–8.1× |
| C192/S1600/O64 | 587 / 584 | 59.4–59.7 | ~660 | 52–63 | ~269 | 9.5–9.7× |
| C512/S400/O256 | 1461 / 1472 | 144.4–148.2 | ~710–726 | 278–299 | 354–384 | 3.0–3.9× |
| C80/S400/O80 | 74.1 / 74.0 | 13.8–14.4 (9.6–9.9 at 10 threads) | ~360 | ~15.5 | 59–61 | 9.0–9.7× |
| C384/S100/O256 | 286 / 288 | 38.6–40.1 | ~500 | 142–148 | 94–99 | 3.8–4.2× |

- OpenCV at 20 threads varies a lot between runs (C256: 308–577 µs), so ratios against it should be quoted as a range. OpenCV's best thread count is more stable.
- Run A's sequential values for C384 and C512 are outliers (about 1.4–1.9× slower). Use runs B and C for sequential baselines.
- One thread reaches 67–99 GFLOP/s, above the 76.8 GFLOP/s nominal peak, because of turbo. Don't quote "percent of peak" at nominal frequency.

## Known limitations (for the report)

1. **The full timing matrix is not repeatable at 5%.** 45–55 of 155 cells differ between run pairs. Only the planner's 20-thread values meet the rule. ECE006 is shared; other users' processes were seen in the pre-run snapshots.
2. **C80 at 20 threads is slower than at 10** (about +45%) in all three runs, while panels only stays flat. The planner over-splits this tiny workload.
3. **C192 at 20 threads:** panels only beats the planner by about 11% in 2 of 3 runs (about 7 µs).
4. The 7→10-thread dip seen earlier did not reproduce (run B only), so it is not a property of the planner.

## Evidence locations

- Runs: `/Users/nikms/Documents/cmu/fastcode/project2_1x1/ece_results/p4-20261129T005459Z` (A), `…T010629Z` (B), `…T012933Z` (C). Exclude `…T003411Z`, whose runs overlapped.
- Analysis tables: `ece_results/analysis_phase1/`, `analysis_phase1_BC/`, `analysis_phase1_AC/`.
- Plots: each run's `plots/` folder (run C is the cleanest).
- Scripts: `code/openmp/plot_parallel.py`, `code/openmp/analyze_phase1.py`.
- ECE environment: repository `/scratch/nmsharma/18645-yolov8n-optimization`. OpenCV runs through `/scratch/nmsharma/cv-venv` and needs `PYTHONPATH` pointed at `/scratch/nmsharma/project2_1x1/.venv-target/lib64/python3.11/site-packages/cv2/python-3.11` and `LD_LIBRARY_PATH` at `/scratch/nmsharma/project2_1x1/build/opencv-reference/install/lib64`.

## Uncommitted in the worktree

- `status.md`: Steps 144–146.
- `code/openmp/plot_parallel.py`: legend placement.
- `code/openmp/analyze_phase1.py`: new.
- `.gitignore`: allowlist entries.
- This file.

## Remaining work, in order

1. Commit and push the files above.
2. **Phase 3: report sections** for the 1×1 kernel in the IEEE template:
   - Updated design, answering the professor's comments: how SiLU is implemented and how it shaped the microkernel; why more FMAs don't necessarily lower the percentage; what the "processes on one CPU" were; peak defined as operations per cycle.
   - Parallelization.
   - Performance plots and analysis.
   - Future directions.
3. **Phase 4:** top-level README naming ECE006 with exact commands, plus a packaging script. Build once from a clean unzip on ECE.
4. **Phase 6:** send Haining and Junhao the professor's comments that are theirs. Agree on one peak definition across the team.
5. **Phase 5:** a 2–3 minute video segment (script, slides, recording).
6. **Phase 7:** individual Canvas submission of the PDF and the zip; the team submits the video. Record it in `status.md` only after confirmation.
