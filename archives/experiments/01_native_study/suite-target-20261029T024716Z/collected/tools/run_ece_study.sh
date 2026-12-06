#!/usr/bin/env bash
# Run from the uploaded project on ECE006. Never deletes previous attempts.
set -Eeuo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
if [[ $(uname -s) != Linux || $(uname -m) != x86_64 || $(hostname -s) != ece006 ]]; then
    printf 'Run this script on ECE006 Linux x86_64.\n' >&2
    exit 2
fi
if [[ ${P2_USE_WHEEL:-0} != 0 ]]; then
    printf 'This study requires the default source-built OpenCV baseline. Unset P2_USE_WHEEL.\n' >&2
    exit 2
fi

export PYTHON="${PYTHON:-python3.11}"
export CXX="${CXX:-g++}"
export P2_BUILD_JOBS="${P2_BUILD_JOBS:-2}"
export P2_PYTHON="$PWD/.venv-target/bin/python"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
command -v "$PYTHON" >/dev/null
command -v "$CXX" >/dev/null

stamp=$(date -u +%Y%m%dT%H%M%SZ)
log_dir="$PWD/results/raw/remote-launch-$stamp-$$"
mkdir -p -- "$log_dir"
exec > >(tee "$log_dir/console.log") 2>&1
trap 'rc=$?; printf "FAILED (exit %s). Keep all attempt folders. Console: %s\n" "$rc" "$log_dir/console.log"; exit "$rc"' ERR

# Override with P2_CPU=<logical CPU> when you have chosen a quieter core.
if [[ -z ${P2_CPU:-} ]]; then
    P2_CPU=$("$PYTHON" -c 'import os; print(min(os.sched_getaffinity(0)))')
fi
export P2_CPU
printf 'Host: %s\nProject: %s\nSelected logical CPU: %s\n' "$(hostname)" "$PWD" "$P2_CPU"
"$PYTHON" - <<'PY'
import os
from pathlib import Path
cpu = int(os.environ['P2_CPU'])
allowed = sorted(os.sched_getaffinity(0))
assert cpu in allowed, f'CPU {cpu} is not permitted; allowed: {allowed}'
topology = Path(f'/sys/devices/system/cpu/cpu{cpu}/topology')
print('Permitted CPUs:', allowed)
for field in ['physical_package_id', 'core_id', 'thread_siblings_list']:
    print(field + ':', (topology / field).read_text().strip())
print('Pinning does not reserve the physical core or its SMT sibling.')
PY
uptime
ps -eo pid,user,psr,pcpu,comm --sort=-pcpu | sed -n '1,16p'
if [[ -d build/suite.lock ]]; then
    printf 'Existing build/suite.lock: inspect running work before removing a stale lock.\n' >&2
    exit 2
fi

sh tools/check_prerequisites.sh
sh tools/run_experiments.sh target
"$P2_PYTHON" tools/audit_report_evidence.py > "$log_dir/evidence-audit.log" 2>&1
cat "$log_dir/evidence-audit.log"

read -r run_path < results/latest_target.txt
case "$run_path" in
    results/raw/suite-target-*) ;;
    *) printf 'Unexpected latest-target path: %s\n' "$run_path" >&2; exit 2 ;;
esac
archive="results/${run_path##*/}.tar.gz"
[[ -s "$archive" && -s "$archive.sha256" ]]
(
    cd results
    sha256sum -c "${archive##*/}.sha256"
)
tar -tzf "$archive" > "$log_dir/archive-contents.txt"
cp -- evidence/report_claim_audit.json "$archive.evidence-audit.json"
printf '\nDONE. Keep and collect:\n  %s/%s\n  %s/%s.sha256\n  %s/%s.evidence-audit.json\nConsole and archive listing: %s\n' \
    "$PWD" "$archive" "$PWD" "$archive" "$PWD" "$archive" "$log_dir"
