#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
[ "${1:-target}" = target ] || { echo 'Only the ECE target study is supported.' >&2; exit 2; }
[ "$(uname -s)" = Linux ] && [ "$(uname -m)" = x86_64 ] || { echo 'Run this on ECE Linux x86_64.' >&2; exit 2; }
P2_LAUNCH_LOG_DIR="$PWD/results/raw/launch-target-$(date -u +%Y%m%dT%H%M%SZ)-$$"
export P2_LAUNCH_LOG_DIR
mkdir -p "$P2_LAUNCH_LOG_DIR"
run_stage() {
 p2_stage_name=$1
 shift
 if "$@" > "$P2_LAUNCH_LOG_DIR/$p2_stage_name.log" 2>&1; then
  cat "$P2_LAUNCH_LOG_DIR/$p2_stage_name.log"
 else
  p2_stage_rc=$?
  cat "$P2_LAUNCH_LOG_DIR/$p2_stage_name.log"
  printf '%s failed (exit %s); logs: %s\n' "$p2_stage_name" "$p2_stage_rc" "$P2_LAUNCH_LOG_DIR" >&2
  return "$p2_stage_rc"
 fi
}
run_stage prerequisites sh tools/check_prerequisites.sh
P2_PYTHON=${P2_PYTHON:-.venv-target/bin/python}
if [ ! -x "$P2_PYTHON" ]; then
 run_stage venv "${PYTHON:-python3.11}" -m venv .venv-target
fi
# Retry an interrupted dependency install even if its venv already exists.
case "$P2_PYTHON" in
 .venv-target/bin/python|"$PWD/.venv-target/bin/python")
  run_stage dependencies "$P2_PYTHON" -m pip install -r requirements-target.txt
  run_stage dependency_check "$P2_PYTHON" -m pip check
 ;;
esac
run_stage python_version "$P2_PYTHON" --version
run_stage compiler_version "${CXX:-g++}" --version
printf 'Launch logs: %s\n' "$P2_LAUNCH_LOG_DIR"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
exec "$P2_PYTHON" tools/run_suite.py
