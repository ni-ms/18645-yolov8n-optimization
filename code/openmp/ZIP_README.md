# 18-645 Project 4: parallel 1×1 convolution (Nikhil Sharma, nmsharma)

This standalone study accompanies the separate integrated network implementation. This archive holds the FP32 AVX2/FMA 1×1 convolution (Conv+bias) for five YOLOv8n
workloads, parallelized with OpenMP, plus its correctness checks, benchmark and the
OpenCV 4.12 baseline script.

Each ParallelConv instance owns reusable scratch. Serialize calls on one instance, or give each concurrent caller its own instance.

## Machine and compilers

Tested only on **ECE006** (`ece006.ece.local.cmu.edu`): 2 × Intel Xeon E5-2640 v4
(Broadwell, 10 cores per socket, 2 NUMA nodes, node 0 = even CPUs), RHEL 8.

- GCC 8.5.0 at `/usr/bin/g++` builds the kernel, checks and benchmark (`-fopenmp`).
- Clang 20.1.8 (`clang++` on `PATH`) builds the ASan+UBSan check.
- The OpenCV baseline is optional (see below). Plots need Python 3 with pandas and
  matplotlib on any machine.

The code needs AVX2 and FMA. The ECE006 runs were timed with no other job of ours running;
the machine is shared, so timings vary between runs.

## Layout

| Path | Contents |
|---|---|
| `code/openmp/pointwise_omp.{h,cpp}` | `pointwise::ParallelConv`: OpenMP driver and cost-balanced work planner |
| `code/openmp/check_all.cpp` | Bitwise comparison of the requested split, block and thread settings with the sequential kernel |
| `code/openmp/bench.cpp` | Complete-call timing for sequential, panels-only and planner configurations |
| `code/openmp/bench_opencv.py` | OpenCV 4.12 DNN baseline at matched thread counts |
| `code/openmp/run_all_ece.sh` | One script: build, guard test, bitwise check, sanitizer check, timing, OpenCV |
| `code/openmp/plot_parallel.py` | Plots from the result CSVs |
| `code/openmp/README.md` | Design notes and individual commands |
| `code/optimized/` | Sequential 6×16 kernel (`candidate.cpp`, `fixed_tiles.h`) and its guard test. This is a symlink into `code/.workspace/`; keep both |
| `code/reference/` | Original milestone API and reference implementation |

## Run everything (about 4 minutes)

From the unzipped folder on ECE006:

```sh
bash code/openmp/run_all_ece.sh
```

This builds into a temporary directory and writes `results/p4-<UTC time>/`, which holds
`run.log`, `machine.txt` and `bench_ours.csv` (and `bench_opencv.csv` when OpenCV is
enabled). `THREADS` (default `1,2,4,7,10,20`), `REPEATS` (7) and `MIN_MS` (50) can be
overridden as environment variables.

The recorded full-team builds printed these correctness totals:

```
PASS: 24432 candidate-library calls across 3053 shapes; ...
PASS: 1440 bitwise comparisons with sequential variant 1 (threads 1 2 4 7 10 20; ...)
PASS: 600 bitwise comparisons with sequential variant 1 (threads 1 2 4 7 20; ...)
```

The merged checker also emits a separate `fallback comparisons` line for each native and sanitizer build. This regression forces an inner team of one. Confirm both passes on ECE006 before distributing that build.

Expected timing on a lightly loaded ECE006: C256/S400/O256 sequential median about
530–540 µs, and the planner at 20 threads about 71 µs. Our three runs
(`p4-20261129T005459Z`, `…T010629Z`, `…T012933Z`) gave 70.7–71.0 µs.

`bench` first times the sequential kernel of every workload, before any OpenMP team
exists, and then steps through the thread counts in ascending order, all workloads at each
count. The three runs above used the earlier workload-by-workload order. In runs B and C, in the `close`
stage, the sequential and 1-thread cells of C192, C512, C80 and C384 were 1.26–1.31× slower
than the same code in the `spread` stage, so the report takes the sequential baseline from
the `spread` stage. The separate reordered run `p4-20261206T015235Z` gave 527.7 µs sequential and 71.4 µs at 20 threads on C256.

## OpenCV baseline (optional)

The baseline uses OpenCV 4.12.0 built from source with the same GCC 8.5 (milestone build),
with fusion and Winograd disabled. It times Python setInput plus forward. The native driver writes into preallocated output. Use a Python environment with numpy and onnx. On ECE006 under the author's account:

```sh
export PYTHONPATH=/scratch/nmsharma/project2_1x1/.venv-target/lib64/python3.11/site-packages/cv2/python-3.11
export LD_LIBRARY_PATH=/scratch/nmsharma/project2_1x1/build/opencv-reference/install/lib64
P2_PYTHON=/scratch/nmsharma/cv-venv/bin/python bash code/openmp/run_all_ece.sh
```

To use another OpenCV 4.12 build, point `PYTHONPATH` and `LD_LIBRARY_PATH` at its `cv2`
module and libraries, and set `P2_PYTHON` to a Python with numpy and onnx. Without
`P2_PYTHON`, step 6 prints `skipped OpenCV` and everything else runs.

## Individual commands

```sh
FLAGS="-std=c++17 -O3 -mavx2 -mfma -mtune=broadwell -fno-fast-math -ffp-contract=off"
SRC="code/openmp/pointwise_omp.cpp code/optimized/candidate.cpp"
export OMP_DYNAMIC=false OMP_WAIT_POLICY=active OMP_PLACES="{0}:10:2,{1}:10:2" OMP_PROC_BIND=close
/usr/bin/g++ $FLAGS -fopenmp $SRC code/openmp/check_all.cpp -o check_all && ./check_all --threads 1,2,4,7,10,20
/usr/bin/g++ $FLAGS -fopenmp $SRC code/openmp/bench.cpp -o bench && ./bench --threads 1,2,4,7,10,20 --out bench_ours.csv --label close
```

`OMP_PLACES` lists socket 0's cores first, so up to 10 threads stay on one socket and 20
use both.

## Plots

```sh
python3 code/openmp/plot_parallel.py results/p4-<run>/bench_*.csv -o results/p4-<run>/plots
```

For the three runs above, add `--seq-label spread` to take the sequential baseline from the
`spread` stage (this is how the report figures were made). This writes `gflops_vs_threads`, `workloads_at_max` and `efficiency` (PNG and PDF), plus
`summary.csv`.
