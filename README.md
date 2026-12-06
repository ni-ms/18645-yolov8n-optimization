# YOLOv8n 1×1 convolution: AVX2/FMA kernel and OpenMP parallelization

18-645 course project. An FP32 AVX2/FMA 1×1 convolution (Conv+bias) for five YOLOv8n workloads: a sequential kernel at about 91% of peak (milestone), then parallelized with OpenMP (Project 4).

**Open:** [Project 4 report (1×1 sections)](report/project4_final/final_1x1.pdf) · [milestone report](resources/submission/report.pdf) · [OpenMP code](code/openmp/) · [status](docs/PROJECT4_STATUS.md)

**Project 4 video:** [revised editable deck](resources/project4/team_video.pptx) · [speaker script](report/project4_final/video_script.md). The integrated team archive is a separate deliverable from the standalone OpenMP package.

**All documentation:** [docs/INDEX.md](docs/INDEX.md).

## Contents

| Path | What it holds |
|---|---|
| [code/openmp/](code/openmp/README.md) | OpenMP driver and work planner, bitwise checks, benchmark, OpenCV baseline, plots, and `run_all_ece.sh` |
| [code/optimized/](code/README.md) | Sequential 6×16 kernel (`candidate.cpp`, `fixed_tiles.h`) and its guard test |
| [code/reference/](code/reference/README.md) | Original milestone API and reference implementation |
| [ece_results/](ece_results/) | Raw ECE006 runs (`p4-<timestamp>/`) and their analyses |
| [report/](report/README.md) | Project 4 report (`project4_final/`) and milestone report sources |
| [docs/](docs/) | [Milestone details](docs/MILESTONE.md) and [workspace and Git rules](docs/WORKSPACE.md) |

## Reproduce

Requirements: ECE006 or another x86-64 machine with AVX2 and FMA, GCC 8.5 with OpenMP, and Clang for the sanitizer check. The OpenCV baseline also needs Python with OpenCV 4.12 and onnx.

```sh
git clone https://github.com/ni-ms/18645-yolov8n-optimization.git
cd 18645-yolov8n-optimization

# Build, guard test, bitwise check, sanitizer check and timing (about 4 minutes).
# Omit P2_PYTHON to skip the OpenCV baseline. Output: results/p4-<timestamp>/
P2_PYTHON=/path/to/python-with-opencv bash code/openmp/run_all_ece.sh

# Plots (any machine with pandas and matplotlib)
python3 code/openmp/plot_parallel.py results/p4-<run>/bench_*.csv -o results/p4-<run>/plots
```

The same plot command works on the recorded runs in `ece_results/`; add `--seq-label spread` for the 29 November runs (see the guide). The [OpenMP guide](code/openmp/README.md) lists the individual build commands, thread placement and options.

To build the Project 4 report, run `pdflatex final_1x1` in `report/project4_final/` (needs `IEEEtran.cls`). [status.md](status.md) is the full progress timeline.
