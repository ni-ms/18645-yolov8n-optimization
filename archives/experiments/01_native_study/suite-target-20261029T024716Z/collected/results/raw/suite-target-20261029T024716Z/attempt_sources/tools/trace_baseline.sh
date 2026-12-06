#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
: "${P2_CPU:=0}"
: "${P2_PYTHON:=.venv-target/bin/python}"
: "${1:?usage: tools/trace_baseline.sh OUTPUT_DIRECTORY}"
mkdir -p "$1"
if command -v perf >/dev/null 2>&1; then
 if taskset -c "$P2_CPU" perf record -e cycles:u --call-graph dwarf -o "$1/perf.data" -- "$P2_PYTHON" tools/probe_baseline.py --seconds 2 --out "$1/baseline.json" > "$1/perf-record.log" 2>&1; then
  if perf report --stdio -i "$1/perf.data" > "$1/perf-report.txt" 2>&1 && \
     perf script -i "$1/perf.data" > "$1/perf-script.txt" 2>&1; then
   printf 'Trace captured; inner-path attribution requires symbol/address review.\n' > "$1/status.txt"
   exit 0
  fi
 fi
fi
printf 'Execution-path trace unavailable. Inner CPU path: _____ <to do>\n' > "$1/status.txt"
"$P2_PYTHON" tools/probe_baseline.py --seconds .1 --out "$1/baseline.json"
"$P2_PYTHON" tools/trace_baseline_gdb.py "$1"
