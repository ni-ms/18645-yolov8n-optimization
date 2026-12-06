#!/usr/bin/env bash
set -Eeuo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.."
[[ $(uname -s) == Linux && $(uname -m) == x86_64 && $(hostname -s) == ece006 ]] || {
    echo 'Run on ECE006 Linux x86_64.' >&2; exit 2;
}
[[ ${P2_USE_WHEEL:-0} == 0 ]] || { echo 'The preserved source OpenCV baseline is required.' >&2; exit 2; }
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 BLIS_NUM_THREADS=1
export MKL_THREADING_LAYER=SEQUENTIAL MKL_INTERFACE_LAYER=LP64 MKL_DYNAMIC=FALSE
export P2_BASELINE_CONFIGURATION=verified-source-matched-compiler
export P2_CPU="${P2_CPU:-18}" PYTHONDONTWRITEBYTECODE=1
export TMPDIR="${TMPDIR:-/scratch/nmsharma/tmp}"
mkdir -p -- "$TMPDIR"
[[ -x .venv-target/bin/python ]] || { echo 'Existing target environment missing.' >&2; exit 2; }
exec .venv-target/bin/python -u diagnostics/external_blas_v1/runner.py "$@"
