# Project 4 final-phase plan (1×1 convolution, Nikhil)

Written 29 November 2026. Requirements: `project4.pdf` (an IEEE report of at most 10 double-column pages per team, a code zip with a README, and an 8–10 minute team video). Progress is tracked in `status.md` (Steps 138–142 and the 29 November correction).

## Where things stand

- **Implemented:** the OpenMP driver for all five workloads, with a cost-based work planner and 16- or 64-position blocks (`code/openmp/`). Also implemented: a bitwise check, a timing benchmark, a matched-thread OpenCV benchmark, a plot script and the one-shot `run_all_ece.sh`.
- **Tested on ECE006:** the parallel output matched sequential bit for bit in every comparison (1,440 normal and 600 under the sanitizers, up to 20 threads).
- **Measured, but not valid:** both 29 November runs overlapped on the same cores. Their timings can't support scaling, comparison or repeatability claims.
- **Not started:** the report sections, the code zip README, the video.

## Phase 1: Clean measurements (ECE006, about 1.5 hours, mostly waiting)

Every timing number so far was taken on a busy machine or with two runs overlapping.

1. Commit and push the plot-script fix and `status.md` (done as part of this handoff).
2. On ECE006, run **two non-overlapping** runs, A and then B, each started only after the previous one prints `== done`:
   ```sh
   cd /scratch/nmsharma/18645-yolov8n-optimization && git pull
   pgrep -u nmsharma -a -f "run_all_ece|bench" || echo clear
   export PYTHONPATH=/scratch/nmsharma/project2_1x1/.venv-target/lib64/python3.11/site-packages/cv2/python-3.11
   export LD_LIBRARY_PATH=/scratch/nmsharma/project2_1x1/build/opencv-reference/install/lib64
   uptime; top -bn1 | head -15 > results/top_before_$(date -u +%H%M).txt
   P2_PYTHON=/scratch/nmsharma/cv-venv/bin/python bash code/openmp/run_all_ece.sh
   ```
   Use one tmux session and never run two at once. A quiet time of day is best.
3. Copy both result folders to `~/Documents/cmu/fastcode/project2_1x1/ece_results/` on the Mac.
4. Analyze:
   - Check repeatability: medians within about 5% count as repeatable; flag any that differ more.
   - Make the final plots.
   - Record the results in `status.md`.

**Decision point:** if the runs still disagree on a quiet machine, report the range honestly rather than rerunning endlessly.

## Phase 2 (optional): Planner tweak (about 1 hour including a rerun)

The planner lost to panels only on C192 at 20 threads, but only in the contended data. Change the cost model, adding a per-block cost, only if clean runs confirm the loss. Otherwise, report it as a known limitation.

## Phase 3: Report, 1×1 sections (IEEE double-column, team total ≤ 10 pages)

| Section | Content | Source |
|---|---|---|
| Updated design | The final kernel, plus answers to the professor's comments listed below | Milestone report, Steps 107/108 |
| Parallelization | Pieces of work are spatial blocks × output-channel groups. Each thread packs its own input; weights are shared read-only. Output is bit-identical to sequential. The planner divides work by estimated cost. Why panels alone (7 pieces) failed. Thread placement and NUMA. | Steps 138–142, code |
| Performance plots | Ours vs OpenCV across 5 workloads and 1–20 threads; panels only vs planner. One thread exceeds the 2.4 GHz peak because of turbo. Why small workloads stop scaling. | Phase 1 data |
| Future directions | Layout shared with the 3×3 kernel, in-place concat, fused SiLU epilogue, a planner that measures instead of models, NUMA-aware weight copies, the 95% target | Existing findings |

The professor's comments that apply to the 1×1 kernel:

1. **How SiLU is implemented and how it affects the microkernel:** how `exp` is computed, the register cost, and why fusing it lost. Fusing saved about 30% of store operations but added about 5.6% more loads and repeated activation constants.
2. **"More FMAs does not necessarily mean a lower percentage":** give the measured reason, and say whether SiLU operations count toward peak.
3. **"Why several processes on one CPU?":** they are independent repeat launches of the single-threaded kernel, pinned to one core and run one after another. Check the recorded protocol before writing this.
4. **Peak as operations per cycle:** already 32 FLOP/cycle; state it explicitly.

Get the IEEE template, your page budget (probably 2.5–3.5 pages) and the editing setup from the team.

## Phase 4: Code zip and README (about 30 minutes)

- Write a top-level README naming ECE006 and the exact build and run commands, including the OpenCV environment setup, plus a packaging script.
- Package on ECE006, unzip in a clean directory, and build once from scratch to prove it works.

## Phase 5: Video (8–10 minutes per team; every member presents)

- Your segment, about 2–3 minutes: the problem, the 6×16 kernel at about 91% of peak, the parallel split, and the plot of ours vs OpenCV.
- Draft the script and 3–4 slides, then record with screen share. Agree with the team who edits the final video. A polished video earns up to 10% bonus.

## Phase 6: Team coordination (in parallel, start now)

- **Haining:** the "8 outputs" kernel; operations-per-cycle peaks for upsample and pool; fusing the last three kernels and in-place concat.
- **Junhao:** the 3×3 part of the SiLU comment.
- Agree on one peak definition and one measurement method across all sections.

## Phase 7: Submit

- Submit the report PDF and the code zip to Canvas **individually**.
- Submit the video through the separate team link.
- Record "submitted" in `status.md` only after the submission is confirmed.

**Order:** start Phase 1 now. While ECE runs, do Phases 3, 4 and 6. Then the final plots, the video, and submission.
