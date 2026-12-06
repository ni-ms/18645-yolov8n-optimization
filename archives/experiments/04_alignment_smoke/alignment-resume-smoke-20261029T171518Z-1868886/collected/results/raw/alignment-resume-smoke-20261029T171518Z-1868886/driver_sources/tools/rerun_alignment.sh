#!/usr/bin/env bash
# A separate alignment-controlled study on the existing ECE binary.
set -Eeuo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
[[ $(uname -s) == Linux && $(uname -m) == x86_64 && $(hostname -s) == ece006 ]] || {
    echo 'Run on ECE006 Linux x86_64.' >&2; exit 2;
}
[[ ${P2_USE_WHEEL:-0} == 0 ]] || { echo 'Source baseline required.' >&2; exit 2; }
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export P2_BASELINE_CONFIGURATION=verified-source-matched-compiler
export P2_CPU="${P2_CPU:-4}" PYTHONDONTWRITEBYTECODE=1
export TMPDIR="${TMPDIR:-/scratch/nmsharma/tmp}"
mkdir -p -- "$TMPDIR"
[[ -x .venv-target/bin/python ]] || { echo 'Existing target venv missing.' >&2; exit 2; }
exec .venv-target/bin/python -u tools/rerun_alignment.py "$@"
