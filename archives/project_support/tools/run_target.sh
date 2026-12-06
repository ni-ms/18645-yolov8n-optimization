#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
exec sh tools/run_experiments.sh target
