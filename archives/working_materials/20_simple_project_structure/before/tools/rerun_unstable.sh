#!/usr/bin/env bash
# Native timing follow-up only; does not build, install, or change original results.
set -Eeuo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
[[ $(uname -s) == Linux && $(uname -m) == x86_64 && $(hostname -s) == ece006 ]] || {
    echo 'Run on ECE006 Linux x86_64.' >&2; exit 2;
}
[[ ${P2_USE_WHEEL:-0} == 0 ]] || { echo 'Wheel baseline is not permitted.' >&2; exit 2; }
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export P2_BASELINE_CONFIGURATION=verified-source-matched-compiler
export P2_CPU="${P2_CPU:-4}"
export PYTHONDONTWRITEBYTECODE=1
mkdir -p /scratch/nmsharma/tmp
export TMPDIR="${TMPDIR:-/scratch/nmsharma/tmp}"
[[ -x .venv-target/bin/python ]] || { echo 'Existing target venv is missing.' >&2; exit 2; }
exec .venv-target/bin/python -u tools/rerun_unstable.py
