#!/usr/bin/env bash
# A unique detached launch; following the log does not own the diagnostic process.
set -Eeuo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.."
[[ $(uname -s) == Linux && $(uname -m) == x86_64 && $(hostname -s) == ece006 ]] || {
    echo 'Run on ECE006 Linux x86_64.' >&2; exit 2;
}
mkdir -p results
p2_backing_log=$(mktemp "$PWD/results/pipeline-weight-lookahead-v1-launch-log.XXXXXXXX")
nohup bash -c '
    set +e
    bash diagnostics/pipeline_weight_lookahead_v1/run.sh
    p2_backing_status=$?
    (set -C; printf "%s\n" "$p2_backing_status" > "$1.exit")
    exit "$p2_backing_status"
' _ "$p2_backing_log" > "$p2_backing_log" 2>&1 < /dev/null &
p2_backing_pid=$!
(set -C; printf '%s\n' "$p2_backing_pid" > "$p2_backing_log.pid")
printf 'PID: %s\nLAUNCH_LOG: %s\n' "$p2_backing_pid" "$p2_backing_log"
printf 'The diagnostic continues if SSH disconnects or you stop following this log.\n'
tail --pid="$p2_backing_pid" -n +1 -f "$p2_backing_log"
printf 'Launch exit record: %s.exit\n' "$p2_backing_log"
