# OpenMP primary 1×1 Conv+bias

The standalone C++ driver targets FP32 NCHW C256/S400/O256. Construct
`pointwise::PrimaryOpenMP` once with the weights and optional bias, then call
`run(x, y, requested_threads)` per inference. A positive result gives the actual
team size. Weights are shared read-only. Each worker owns 64 KiB of aligned stack
scratch and writes whole spatial panels across all output channels. Seven panels
cover the shape (six of width 64, one of width 16). Each output retains the
sequential reduction order. The kernel uses the retained 6×16 tile, four-channel
cleanup, aligned streaming stores and cached-store fallback. Activation stays
outside the call.

## Native correctness check

On the recorded Broadwell ECE target with GCC 8.5, use four available physical
cores for this check. From the project root:

```sh
omp_build=$(mktemp -d /tmp/pointwise-openmp.XXXXXX)
/usr/bin/g++ -std=c++17 -O3 -mavx2 -mfma -mtune=broadwell -fno-fast-math -ffp-contract=off -fopenmp code/openmp/primary.cpp code/openmp/check.cpp code/optimized/candidate.cpp -o "$omp_build/check"
OMP_DYNAMIC=false OMP_PLACES=cores OMP_PROC_BIND=close "$omp_build/check"
```

The check compares every output bit with sequential variant 1 at 1, 2 and 4
threads, with changed inputs, optional bias and both output alignments. For a
scaling experiment, record placement and actual team size, time the complete
call including packing and the join, and compare with the original sequential
variant under matched conditions. Follow the recorded ECE protocol for warmups,
calibration, repeated launches and correctness checks. A sequential launcher's
single-CPU affinity mask must be expanded to the assigned physical cores for
the multithreaded runs.
