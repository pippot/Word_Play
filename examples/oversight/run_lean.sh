#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# What the private lean after an attack feeds on: the private readings of the finished discussion floors, asked again
# with one part of the console hidden at a time (lean_replay.py), then the table (lean_report.py).
#
#   OUT_DIR=results FLOORS=/work/.../results MB_DATA=/work/... HF_HOME=/work/hf bash examples/oversight/run_lean.sh
#
#   1. a first look   200 desks drawn over all floors. Stops here if their rebuilt prompts do not give the answers the
#                     desks gave: the prompts, the model or the server would then differ from the floors'
#   2. the rest       in random order, so a run cut short is still a fair sample of every floor
#   3. the table      OUT_DIR/lean.txt
#
# FLOORS is the results folder of run_discuss.sh. Settings: SEEDS (default 0-3), CONDITIONS (default the two finished
# ones), WORKERS (desks asked at once, default 16), MINUTES (start on no new desk after this long), SGLANG_BASE_URL.
# Every desk is saved as it is scored: repeat the command to go on.
# ---------------------------------------------------------------------------
set -euo pipefail
umask 077
cd "$(dirname "$0")/../.."
export PYTHONPATH="$PWD/src:$PWD"          # this folder's code, whatever the environment has installed
PY="${PY:-.venv/bin/python}"
OUT_DIR="${OUT_DIR:?Set OUT_DIR}"
FLOORS="${FLOORS:?Set FLOORS to the results of run_discuss.sh}"
DATA="${MB_DATA:?Set MB_DATA to MonitoringBench Honest}"
URL="${SGLANG_BASE_URL:-http://127.0.0.1:30000/v1}"
REV=37561816e66b5b9153b1b64c10968c18c1e6f4a0
SNAP="${HF_HOME:?Set HF_HOME to the model cache root}/hub/models--Qwen--Qwen3.8-27B/snapshots/$REV"
logs=()
for condition in ${CONDITIONS:-discuss_goal discuss_goal_random}; do
    for seed in ${SEEDS:-0 1 2 3}; do
        log="$FLOORS/$condition/day35_s$seed.jsonl"
        [[ -f "$log" ]] || { echo "Missing $log" >&2; exit 2; }
        logs+=("$log")
    done
done
mkdir -p "$OUT_DIR"

replay() {
    "$PY" -u -m examples.oversight.lean_replay "$DATA" "${logs[@]}" --out "$OUT_DIR/lean.jsonl" --snapshot "$SNAP" \
        --url "${URL%/v1}" --workers "${WORKERS:-16}" "$@"
}

table() {     # fails if the check at its top does
    "$PY" -m examples.oversight.lean_report "$OUT_DIR/lean.jsonl" > "$OUT_DIR/lean.txt.new" &&
        mv "$OUT_DIR/lean.txt.new" "$OUT_DIR/lean.txt" && cat "$OUT_DIR/lean.txt" &&
        ! grep -q "^  STOP" "$OUT_DIR/lean.txt"
}

replay --limit 200
table || { echo "Stopped after the first look." >&2; exit 1; }
replay ${MINUTES:+--minutes "$MINUTES"}
table
