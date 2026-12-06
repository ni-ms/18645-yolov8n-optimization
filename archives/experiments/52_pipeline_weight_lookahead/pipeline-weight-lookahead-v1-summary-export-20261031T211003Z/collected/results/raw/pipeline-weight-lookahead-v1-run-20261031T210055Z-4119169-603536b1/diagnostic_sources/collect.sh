#!/usr/bin/env bash
set -Eeuo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.."
[[ $(uname -s) == Linux && $(hostname -s) == ece006 ]] || {
    echo 'Collect from ECE006 after all panel5 candidate processes stop.' >&2; exit 2;
}
exec .venv-target/bin/python diagnostics/pipeline_weight_lookahead_v1/collect.py
