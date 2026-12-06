#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
[ "$(uname -s)" = Linux ] && [ "$(uname -m)" = x86_64 ] || { echo 'Run this on ECE Linux x86_64.' >&2; exit 2; }
: "${PYTHON:=python3.11}"
: "${CXX:=g++}"
command -v "$PYTHON" >/dev/null
command -v "$CXX" >/dev/null
command -v objdump >/dev/null
if [ "${P2_USE_WHEEL:-0}" != 1 ]; then
 command -v cmake >/dev/null
 command -v make >/dev/null
fi
"$PYTHON" - <<'CHECK'
import os,platform,sys,sysconfig,venv
from pathlib import Path
assert sys.version_info >= (3,11),'Python 3.11 or newer is required'
cpu=Path('/proc/cpuinfo').read_text()
assert 'E5-2640 v4' in cpu and ' avx2 ' in cpu and ' fma ' in cpu,'Declared Broadwell CPU/ISA required'
core=int(os.environ.get('P2_CPU','0'));assert core in os.sched_getaffinity(0),'Choose a permitted P2_CPU'
if os.environ.get('P2_USE_WHEEL')!='1':assert (Path(sysconfig.get_path('include'))/'Python.h').exists(),'Python development headers are required for the source reference'
print('CPU/ISA and selected affinity match the study.')
print('Optional tracing tools are perf and gdb; unavailable trace evidence stays blank.')
CHECK
"$PYTHON" tools/verify_assets.py
printf 'Prerequisites are present. No kernel timing has been performed by this check.\n'
