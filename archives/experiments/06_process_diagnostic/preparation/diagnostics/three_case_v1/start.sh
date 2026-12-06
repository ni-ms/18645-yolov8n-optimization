#!/usr/bin/env bash
# Start independently of the SSH connection; following the log is optional.
set -Eeuo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.."
[[ $(uname -s) == Linux && $(uname -m) == x86_64 && $(hostname -s) == ece006 ]] || {
    echo 'Run on ECE006 Linux x86_64.' >&2; exit 2;
}
mkdir -p results
p2_diag_log=$(mktemp "$PWD/results/process-shift-launch-log.XXXXXXXX")
nohup bash diagnostics/three_case_v1/run.sh > "$p2_diag_log" 2>&1 < /dev/null &
p2_diag_pid=$!
(set -C; printf '%s\n' "$p2_diag_pid" > "$p2_diag_log.pid")
printf 'PID: %s\nLAUNCH_LOG: %s\n' "$p2_diag_pid" "$p2_diag_log"
printf 'The diagnostic continues if SSH disconnects or you stop following this log.\n'
tail --pid="$p2_diag_pid" -n +1 -f "$p2_diag_log"
