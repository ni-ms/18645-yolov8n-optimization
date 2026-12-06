#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
[ "$(uname -s)" = Linux ] && [ "$(uname -m)" = x86_64 ] || { echo 'ECE Linux x86_64 is required.' >&2; exit 2; }
mkdir -p build
: "${CXX:=g++}"
: "${PYTHON:=python3.11}"
"$PYTHON" tools/generate_tiles.py
SIMD='-mavx2 -mfma -mtune=broadwell'
"$CXX" -std=c++17 -O3 -fno-fast-math -ffp-contract=off $SIMD -fPIC -shared -Iinclude src/p2.cpp src/perf_counter.cpp -o build/libp2.so
"$CXX" --version > build/compiler.txt
printf '%s\n' "$CXX -std=c++17 -O3 -fno-fast-math -ffp-contract=off $SIMD -fPIC -shared -Iinclude src/p2.cpp src/perf_counter.cpp -o build/libp2.so" > build/command.txt
"$CXX" -std=c++17 -O3 -fno-fast-math -ffp-contract=off $SIMD -fPIC -S -masm=intel -Iinclude src/p2.cpp -o build/p2.intel.s
objdump -d -M intel --no-show-raw-insn build/libp2.so > build/libp2.disassembly.txt
