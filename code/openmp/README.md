# OpenMP 1×1 Conv+bias (Project 4)

Tested machine: **ECE006** (2 × Intel Xeon E5-2640 v4 @ 2.40 GHz, 10 cores per
socket, 2 NUMA nodes: node0 = even CPUs, node1 = odd CPUs), GCC 8.5
(`/usr/bin/g++`), Clang 20 for sanitizers. Run everything from the repository root.

Each ParallelConv instance owns reusable scratch. Serialize calls on one instance, or give each concurrent caller its own instance.

## Files

| File | Purpose |
|---|---|
| `pointwise_omp.h/.cpp` | `pointwise::ParallelConv`: all five workloads (C256/S400/O256, C192/S1600/O64, C512/S400/O256, C80/S400/O80, C384/S100/O256). |
| `check_all.cpp` | Bitwise comparison with sequential variant 1 for every workload, bias on/off, the requested thread counts and split settings, aligned and offset output. Also runs multi-thread plans with automatic output splitting with fewer granted threads (a nested region gives a team of one) and checks that every planned range is still computed. |
| `bench.cpp` | Complete-call timing (packing, compute, stores, join) for sequential and OpenMP; writes CSV. |
| `bench_opencv.py` | OpenCV 4.12 DNN baseline (same ONNX Conv as the milestone), `cv2.setNumThreads(n)`. |
| `plot_parallel.py` | GFLOP/s vs threads, all workloads at max threads, parallel efficiency, summary CSV. |
| `run_all_ece.sh` | One script: build, guard test, bitwise check, sanitizer check, timing, OpenCV. |
| `primary.h/.cpp`, `check.cpp` | Earlier primary-only driver and its check (kept for provenance). |

## Parallel scheme

A work item is one spatial block (64 or 16 positions) × a contiguous range of
output-channel groups (6 or 5 channels, as in the sequential tile). Every output
keeps the sequential bias-first, ascending-channel FMA order and the same tile
code, so results are bitwise identical to sequential variant 1 for any plan.
Weights are shared read-only; each thread owns its packing scratch and writes
disjoint outputs.

A planner picks the block width and output split for each thread count. It
minimizes a modelled makespan: useful FLOP, plus packing charged once per block
a thread touches, plus a per-item overhead. Items are then split into contiguous,
cost-balanced ranges, one per thread. Splitting by panels alone gives only 7 items
for S400 and 2 for S100. A first ECE006 run showed that this, plus uneven item
counts, capped scaling (status Step 140). Auto plans are precomputed when the
object is constructed. `run(x, y, plan(threads, osplit, block))` runs a fixed plan
without planning inside the timed call. `bench` times `panel64` (panels only),
`auto`, `auto64` and `auto16`. It times every workload's sequential baseline before any
OpenMP team exists, then steps through thread counts in ascending order (status Step 150).

## Run everything on ECE006

```sh
git clone -b dev/openmp-parallelism https://github.com/ni-ms/18645-yolov8n-optimization.git
cd 18645-yolov8n-optimization
P2_PYTHON=/path/to/python-with-opencv-4.12-and-onnx bash code/openmp/run_all_ece.sh
```

Omit `P2_PYTHON` to skip the OpenCV baseline. `THREADS`, `REPEATS` and `MIN_MS`
override the defaults (`1,2,4,7,10,20`, `7`, `50`). Results land in
`results/p4-<timestamp>/`: `run.log`, `machine.txt`, `bench_ours.csv`,
`bench_opencv.csv`.

Thread placement uses `OMP_PLACES="{0}:10:2,{1}:10:2"`, which lists the socket 0 cores
first and then socket 1. With `close`, up to 10 threads stay on one socket and 20
threads use both. A second `spread` run splits threads across both sockets. OpenCV
runs under `taskset` with the same CPU order.

## Individual commands

```sh
FLAGS="-std=c++17 -O3 -mavx2 -mfma -mtune=broadwell -fno-fast-math -ffp-contract=off"
SRC="code/openmp/pointwise_omp.cpp code/optimized/candidate.cpp"
b=$(mktemp -d /tmp/p4.XXXXXX)
export OMP_DYNAMIC=false OMP_PLACES="{0}:10:2,{1}:10:2" OMP_PROC_BIND=close
/usr/bin/g++ $FLAGS -fopenmp $SRC code/openmp/check_all.cpp -o "$b/check_all" && "$b/check_all" --threads 1,2,4,7,10,20
/usr/bin/g++ $FLAGS -fopenmp $SRC code/openmp/bench.cpp -o "$b/bench" && "$b/bench" --out bench_ours.csv --label close
```

## Plots (any machine with pandas + matplotlib)

```sh
python3 code/openmp/plot_parallel.py results/p4-<run>/bench_*.csv -o results/p4-<run>/plots [--seq-label spread]
```

`--seq-label spread` takes the sequential baseline from the `spread` stage. Use it for runs
made before Step 150, whose `close`-stage baselines for C192, C512, C80 and C384 were slow.

Notes: GFLOP/s counts the useful convolution FLOP, 2·C·S·O. The percentage of peak uses
the nominal 76.8 GFLOP/s per core (32 FLOP/cycle at 2.4 GHz). Turbo frequency is not
measured. Inputs are random uniform values in [-1, 1]. The FP32 kernel's timing does not
depend on the values, because no denormals occur.
