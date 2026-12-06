#!/bin/bash
# Project 4 OpenMP correctness + timing on ECE006 (2 x Xeon E5-2640 v4, 20 cores,
# NUMA node0 = even CPUs, node1 = odd CPUs). Run from the repository root:
#   bash code/openmp/run_all_ece.sh
# Optional: P2_PYTHON=/path/to/python-with-cv2-4.12-and-onnx  (enables the OpenCV baseline)
#           THREADS=1,2,4,7,10,20  REPEATS=7  MIN_MS=50
# Results go to results/p4-<UTC timestamp>/ (CSV, logs, machine record).
set -euo pipefail
THREADS=${THREADS:-1,2,4,7,10,20}
REPEATS=${REPEATS:-7}
MIN_MS=${MIN_MS:-50}
FLAGS="-std=c++17 -O3 -mavx2 -mfma -mtune=broadwell -fno-fast-math -ffp-contract=off"
SRC="code/openmp/pointwise_omp.cpp code/optimized/candidate.cpp"
out="results/p4-$(date -u +%Y%m%dT%H%M%SZ)"
b=$(mktemp -d "${TMPDIR:-/tmp}/p4-build.XXXXXX")
mkdir -p "$out"
log() { echo "== $*" | tee -a "$out/run.log"; }

log "machine"
{ hostname; date; git rev-parse HEAD; git status --short; lscpu; /usr/bin/g++ --version | head -1;
  clang++ --version | head -1; uptime; } > "$out/machine.txt" 2>&1 || true

# Socket 0 cores first, then socket 1: threads <= 10 stay on one NUMA node.
export OMP_DYNAMIC=false OMP_WAIT_POLICY=active
export OMP_PLACES="{0}:10:2,{1}:10:2"
CPU_ORDER="0 2 4 6 8 10 12 14 16 18 1 3 5 7 9 11 13 15 17 19"

log "build"
/usr/bin/g++ $FLAGS code/optimized/guard.cpp code/optimized/candidate.cpp -o "$b/guard"
/usr/bin/g++ $FLAGS -fopenmp $SRC code/openmp/check_all.cpp -o "$b/check_all"
/usr/bin/g++ $FLAGS -fopenmp $SRC code/openmp/bench.cpp -o "$b/bench"
clang++ -std=c++17 -O1 -g -mavx2 -mfma -fno-fast-math -ffp-contract=off -fopenmp \
  -fsanitize=address,undefined -fno-omit-frame-pointer \
  $SRC code/openmp/check_all.cpp -o "$b/check_all_asan"

log "1. sequential guard"
"$b/guard" 2>&1 | tee -a "$out/run.log"

log "2. OpenMP bitwise check, all workloads, threads $THREADS"
OMP_PROC_BIND=close OMP_DISPLAY_ENV=true "$b/check_all" --threads "$THREADS" --osplit 1,2,3,0 --block 64,16,0 2>&1 | tee -a "$out/run.log"

log "2b. OpenMP partial-team fallback check (OMP_THREAD_LIMIT=3 < planned team)"
OMP_THREAD_LIMIT=3 OMP_PROC_BIND=close "$b/check_all" --allow-fewer-threads --threads 7,10,20 --osplit 1,3,0 --block 64,16,0 2>&1 | tee -a "$out/run.log"

log "3. sanitizer (clang ASan+UBSan) check"
OMP_PROC_BIND=close "$b/check_all_asan" --threads 1,2,4,7,20 --osplit 1,0 --block 64,16,0 2>&1 | tee -a "$out/run.log"

echo "load: $(cat /proc/loadavg)" | tee -a "$out/run.log"
log "4. timing: ours, close placement (fill socket 0 first)"
OMP_PROC_BIND=close "$b/bench" --threads "$THREADS" --repeats "$REPEATS" \
  --min-ms "$MIN_MS" --label close --out "$out/bench_ours.csv" 2>&1 | tee -a "$out/run.log"

echo "load: $(cat /proc/loadavg)" | tee -a "$out/run.log"
log "5. timing: ours, spread placement (both sockets)"
OMP_PROC_BIND=spread "$b/bench" --threads 2,4,10,20 --configs auto --repeats "$REPEATS" \
  --min-ms "$MIN_MS" --label spread --out "$out/bench_ours.csv" 2>&1 | tee -a "$out/run.log"

if [ -n "${P2_PYTHON:-}" ]; then
  echo "load: $(cat /proc/loadavg)" | tee -a "$out/run.log"
  log "6. timing: OpenCV, matched threads and CPUs"
  for t in $(echo "$THREADS" | tr ',' ' '); do
    cpus=$(echo $CPU_ORDER | tr ' ' '\n' | head -n "$t" | paste -sd, -)
    taskset -c "$cpus" "$P2_PYTHON" code/openmp/bench_opencv.py --threads "$t" --repeats "$REPEATS" \
      --min-ms "$MIN_MS" --label close --out "$out/bench_opencv.csv" 2>&1 | tee -a "$out/run.log"
  done
else
  log "6. skipped OpenCV: set P2_PYTHON to a python with cv2 4.12 + onnx"
fi

log "done: $out"
echo "Copy $out back and run: python3 code/openmp/plot_parallel.py $out/bench_*.csv -o $out/plots"
