#!/bin/bash
# One iteration of the inspect -> change -> retest loop, on ece006 only.
# Run from the repository root:
#   bash code/team_kernels/ece_cycle.sh <label> [--bench-ours]
#
# 1. records machine, git state, load and SHA-256 of every source;
# 2. compiles both codebases to assembly and writes instruction-count
#    summaries (raw .s/.dis stay on ECE in raw_asm/; never copy them off);
# 3. runs every test: sequential guard, OpenMP bitwise check and its ASan+UBSan run (1x1 code),
#    team-kernel tests (native and ASan+UBSan);
# 4. times the team kernels alone on the quietest physical core (and records its
#    hyper-thread sibling's load); with --bench-ours also
#    times the OpenMP 1x1 code at 1/10/20 threads.
# Copy back only results/cycle-<label>-<UTC>/export/.
set -uo pipefail
label=${1:?usage: bash code/team_kernels/ece_cycle.sh <label> [--bench-ours]}
bench_ours=${2:-}
ts=$(date -u +%Y%m%dT%H%M%SZ)
out="results/cycle-${label}-${ts}"
ex="$out/export"; raw="$out/raw_asm"
b=$(mktemp -d /tmp/cycle-build.XXXXXX)
mkdir -p "$ex" "$raw"
TK=code/team_kernels
FLAGS="-std=c++17 -O3 -mavx2 -mfma -mtune=broadwell -fno-fast-math -ffp-contract=off"
TKFLAGS="-std=c++17 -O3 -Wall -Wextra -Wno-unused-function -mavx2 -mfma -mprfchw"
OBJDUMP="objdump -d -C -M intel --no-show-raw-insn"
fail=0
log() { echo "== $*" | tee -a "$ex/run.log"; }
step() {  # step <name> <command...>: run, log output, record PASS/FAIL
    local name=$1; shift
    log "$name"
    if "$@" >> "$ex/run.log" 2>&1; then echo "PASS  $name" | tee -a "$ex/results.txt"
    else echo "FAIL  $name (exit $?)" | tee -a "$ex/results.txt"; fail=1; fi
}

log "machine"
{ hostname; date -u; echo "label $label"; git rev-parse HEAD; git status --short; /usr/bin/g++ --version | head -1
  clang++ --version 2>/dev/null | head -1; uptime; cat /proc/loadavg
  ps -eo user,pcpu,comm --sort=-pcpu | head -8; } > "$ex/machine.txt" 2>&1
sha256sum code/optimized/*.cpp code/optimized/*.h code/openmp/*.cpp code/openmp/*.h \
    $TK/*.h $TK/*.cpp $TK/*.py $TK/*.sh $TK/Makefile > "$ex/sources.sha256"

# ---------------------------------------------------------------- assembly --
asm_one() {  # asm_one <name> <compile flags...> <source>
    local name=$1; shift
    /usr/bin/g++ "$@" -S -masm=intel -fverbose-asm -o "$raw/$name.s" &&
    /usr/bin/g++ "$@" -c -o "$raw/$name.o" &&
    $OBJDUMP "$raw/$name.o" > "$raw/$name.dis" &&
    python3 $TK/asm_summary.py --json "$ex/asm_$name.json" "$raw/$name.dis" > "$ex/asm_$name.txt"
}
step "asm: 1x1 candidate.cpp"     asm_one candidate $FLAGS -fPIC code/optimized/candidate.cpp
step "asm: 1x1 pointwise_omp.cpp" asm_one pointwise_omp $FLAGS -fopenmp code/openmp/pointwise_omp.cpp
step "asm: team kernels"          asm_one team_kernels $TKFLAGS $TK/asm_probe.cpp
# generated 1x1 row kernel: generated, assembled and summarized here on ECE only
gen_rowk() {
    python3 $TK/gen_rowk.py > "$raw/rowk_gen.S" &&
    /usr/bin/g++ -c "$raw/rowk_gen.S" -o "$b/rowk_gen.o" &&
    $OBJDUMP "$b/rowk_gen.o" > "$raw/rowk_gen.dis" &&
    python3 $TK/asm_summary.py --json "$ex/asm_rowk_gen.json" "$raw/rowk_gen.dis" > "$ex/asm_rowk_gen.txt"
}
step "gen: 1x1 row kernel assembly" gen_rowk

# ------------------------------------------------------------------- tests --
export OMP_DYNAMIC=false OMP_WAIT_POLICY=active OMP_PLACES="{0}:10:2,{1}:10:2"
step "build: 1x1 guard"     /usr/bin/g++ $FLAGS code/optimized/guard.cpp code/optimized/candidate.cpp -o "$b/guard"
step "build: 1x1 check_all" /usr/bin/g++ $FLAGS -fopenmp code/openmp/pointwise_omp.cpp code/optimized/candidate.cpp \
    code/openmp/check_all.cpp -o "$b/check_all"
step "build: 1x1 check_all ASan+UBSan" clang++ -std=c++17 -O1 -g -mavx2 -mfma -fno-fast-math -ffp-contract=off -fopenmp \
    -fsanitize=address,undefined -fno-omit-frame-pointer code/openmp/pointwise_omp.cpp code/optimized/candidate.cpp \
    code/openmp/check_all.cpp -o "$b/check_all_asan"
step "build: team tests"    /usr/bin/g++ $TKFLAGS -DTK_GEN $TK/test_kernels.cpp "$b/rowk_gen.o" -o "$b/test_kernels" -pthread
step "build: team bench"    /usr/bin/g++ $TKFLAGS -DTK_GEN $TK/bench_kernels.cpp "$b/rowk_gen.o" -o "$b/bench_kernels" -pthread
step "build: slides bench" bash -c "/usr/bin/g++ $FLAGS -c code/optimized/candidate.cpp -o $b/candidate.o && \
    /usr/bin/g++ $TKFLAGS -DTK_GEN $TK/bench_slides.cpp $b/candidate.o $b/rowk_gen.o -o $b/bench_slides"
step "build: team tests ASan+UBSan" clang++ -std=c++17 -O1 -g -mavx2 -mfma -mprfchw -fsanitize=address,undefined \
    -fno-omit-frame-pointer -DTK_GEN $TK/test_kernels.cpp "$b/rowk_gen.o" -o "$b/test_kernels_asan" -pthread

step "test: 1x1 sequential guard" "$b/guard"
step "test: 1x1 OpenMP bitwise"   env OMP_PROC_BIND=close "$b/check_all" --threads 1,2,4,7,10,20 --osplit 1,2,3,0 --block 64,16,0
step "test: 1x1 OpenMP ASan+UBSan" env OMP_PROC_BIND=close "$b/check_all_asan" --threads 1,2,4,7,20 --osplit 1,0 --block 64,16,0
step "test: team kernels --full"  "$b/test_kernels" --full
step "test: team kernels ASan+UBSan" "$b/test_kernels_asan"

# ------------------------------------------------------------------ timing --
echo "load before timing: $(cat /proc/loadavg)" >> "$ex/machine.txt"
# Hyper-thread siblings share a core's ports: a busy sibling can halve the
# kernel's throughput. Pick the quietest physical core and record how busy
# both of its threads were during the timing.
read -r bcpu bsib bnow < <(python3 $TK/cpu_busy.py pick 3)
echo "team bench core: cpu $bcpu (threads $bsib), busy just before: $bnow" | tee -a "$ex/machine.txt"
log "bench: team kernels alone (CPU $bcpu)"
python3 $TK/cpu_busy.py snap "$b/snap"
taskset -c "$bcpu" "$b/bench_kernels" > "$ex/bench_team.txt" 2>&1 || { echo "FAIL  bench: team" | tee -a "$ex/results.txt"; fail=1; }
echo "team bench core, busy during the bench: $(python3 $TK/cpu_busy.py since "$b/snap" "$bsib")" | tee -a "$ex/machine.txt"
for k in 2 3; do  # repeats: run-to-run spread of every kernel number
    taskset -c "$bcpu" "$b/bench_kernels" > "$ex/bench_team_run$k.txt" 2>&1 || { echo "FAIL  bench: team run $k" | tee -a "$ex/results.txt"; fail=1; }
done
echo "team bench repeats 2-3, busy during: $(python3 $TK/cpu_busy.py since "$b/snap" "$bsib")" | tee -a "$ex/machine.txt"
log "bench: slides 5 and 7 (CPU $bcpu)"
python3 $TK/cpu_busy.py snap "$b/snap"
taskset -c "$bcpu" "$b/bench_slides" "$ex/bench_slides.csv" > "$ex/bench_slides.txt" 2>&1 \
    && echo "PASS  bench: slides 5 and 7" | tee -a "$ex/results.txt" \
    || { echo "FAIL  bench: slides 5 and 7" | tee -a "$ex/results.txt"; fail=1; }
echo "slides bench core, busy during: $(python3 $TK/cpu_busy.py since "$b/snap" "$bsib")" | tee -a "$ex/machine.txt"
if [ "$bench_ours" = "--bench-ours" ]; then
    step "build: 1x1 bench" /usr/bin/g++ $FLAGS -fopenmp code/openmp/pointwise_omp.cpp code/optimized/candidate.cpp \
        code/openmp/bench.cpp -o "$b/bench"
    python3 $TK/cpu_busy.py snap "$b/snap"
    step "bench: 1x1 OpenMP 1/10/20 threads" env OMP_PROC_BIND=close "$b/bench" --threads 1,10,20 --repeats 7 \
        --min-ms 50 --label "cycle-$label" --out "$ex/bench_ours.csv"
    echo "1x1 bench, busy during (sequential runs on cpu 0; siblings shown): $(python3 $TK/cpu_busy.py since "$b/snap" \
        "$(cat /sys/devices/system/cpu/cpu0/topology/thread_siblings_list | tr '-' ',')")" | tee -a "$ex/machine.txt"
fi
echo "load after timing: $(cat /proc/loadavg)" >> "$ex/machine.txt"

log "done: $out  ($([ $fail = 0 ] && echo ALL PASS || echo SOME FAILED))"
cat "$ex/results.txt"
echo "Raw assembly stays in $raw (ECE only). Copy back $ex."
rm -rf "$b"
exit $fail
