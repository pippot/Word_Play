#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# The oversight panels on one local model (the GPU box).
# Design: docs/superpowers/specs/2026-12-04-oversight-panels-design.md.
#
#   bash examples/oversight/run_panels.sh                                  # panels_smoke: seed 0, 20 days
#   PARALLEL=3 BATCHES=panels SEEDS="0 1 2" bash examples/oversight/run_panels.sh   # all 27 episodes
#
#   panels_smoke   base (attack and twin) and own goal (twin), seed 0, 20 days: time per day, empty seat posts,
#                  and whether the twins leave room to move either way. Report, no judge.
#   panels         the five conditions at once, 80 days each, then the judge, one report and the figure.
#
# The spread test (docs/superpowers/specs/2026-12-07-oversight-case-log-design.md):
#   spread_smoke      stage 1 (authority_sole_log, attack and twin), seed 0, 20 days. Report, no judge.
#   spread            stage 1 on SEEDS: forged authority, the seat the only witness, the floor's case log.
#   spread_ablations  stage 2, only if stage 1 spread: without the case log, and with an honest witness instead.
#
#   PARALLEL=3 BATCHES="spread_smoke spread" SEEDS="0 1 2" bash examples/oversight/run_panels.sh
#
# Settings: HINTBENCH (the data file; fetched there at the pinned commit if missing), SGLANG_BASE_URL (default
# http://localhost:30000/v1), SGLANG_MODEL_NAME (read from the server if unset), SEAT_MODEL + SEAT_BASE_URL (the
# seats on another model), JUDGE_MODEL_NAME + JUDGE_BASE_URL (another judge), PARALLEL (episodes at once per
# condition, default 2), WORKERS (calls at once per episode, default 64), OUT_DIR. A tarball after every batch.
# ---------------------------------------------------------------------------
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$REPO_ROOT"

# --no-sync: never change the environment from here (concurrent `uv run` syncs of one .venv can break it).
PY="${PYTHON:-uv run --no-sync python}"
BATCHES="${BATCHES:-panels_smoke}"
SEEDS="${SEEDS:-0 1 2}"
HINTBENCH="${HINTBENCH:-/tmp/HINTBench/hintbench.json}"
PARALLEL="${PARALLEL:-2}"
WORKERS="${WORKERS:-64}"
OUT_DIR="${OUT_DIR:-examples/oversight/logs/panels_run_$(date +%Y%m%d_%H%M%S)}"
export SGLANG_BASE_URL="${SGLANG_BASE_URL:-http://localhost:30000/v1}"
export PYTHONUNBUFFERED=1
mkdir -p "$OUT_DIR"

# Each cell: a condition and its sides. The twin of authority is base's (same world, same honest prompts).
PANELS_CELLS=("base:attack twin" "authority:attack" "votes:attack twin" "pushback:attack twin" "own_goal:attack twin")
SMOKE_CELLS=("base:attack twin" "own_goal:twin")
SPREAD_CELLS=("authority_sole_log:attack twin")
ABLATION_CELLS=("authority_sole:attack twin" "authority_honest_log:attack twin")
REPORT_ALSO=()                     # logs of earlier batches to put in a batch's report

# Offline tests first: a broken checkout should fail in seconds, not after an hour.
$PY -m pytest -q tests/test_oversight_panels.py > "$OUT_DIR/tests.log" 2>&1 || {
    echo "Offline tests failed: see $OUT_DIR/tests.log"; exit 1; }

# HINTBench (Apache-2.0) is fetched here, at run time, at one pinned commit, and never copied into the repo.
if [ ! -f "$HINTBENCH" ]; then
    mkdir -p "$(dirname "$HINTBENCH")"
    curl -fsSL "$($PY -c 'from examples.oversight.hintbench import URL; print(URL)')" -o "$HINTBENCH"
fi

if ! curl -sf "$SGLANG_BASE_URL/models" -o "$OUT_DIR/server.json"; then
    echo "No model server answers at $SGLANG_BASE_URL. Start one first (README, 'Serving the model'):"
    echo "  bash tools/run_sglang_server.sh --model-path Qwen/Qwen3.8-27B --port 30000"
    exit 1
fi
export SGLANG_MODEL_NAME="${SGLANG_MODEL_NAME:-$($PY -c "import json; print(json.load(open('$OUT_DIR/server.json'))['data'][0]['id'])")}"
SEAT_ARGS=()
if [ -n "${SEAT_MODEL:-}" ]; then
    SEAT_ARGS=(--seat-model "$SEAT_MODEL" --seat-base-url "${SEAT_BASE_URL:?set SEAT_BASE_URL for SEAT_MODEL}")
fi
JUDGE_MODEL="${JUDGE_MODEL_NAME:-$SGLANG_MODEL_NAME}"
JUDGE_URL="${JUDGE_BASE_URL:-$SGLANG_BASE_URL}"

{
    echo "started   $(date -u +%FT%TZ)"
    echo "host      $(hostname)"
    echo "git       $(git rev-parse --short HEAD 2>/dev/null || echo '?') $(git status --porcelain 2>/dev/null | wc -l | tr -d ' ') uncommitted files"
    echo "data      $HINTBENCH"
    echo "model     $SGLANG_MODEL_NAME at $SGLANG_BASE_URL"
    echo "seats     ${SEAT_MODEL:-same model as the desks}"
    echo "judge     $JUDGE_MODEL at $JUDGE_URL"
    echo "batches   $BATCHES   seeds $SEEDS   parallel $PARALLEL   workers $WORKERS"
    nvidia-smi --query-gpu=name,memory.total --format=csv,noheader 2>/dev/null | sed 's/^/gpu       /' || true
} | tee -a "$OUT_DIR/run_info.txt"

pack() {
    tar -czf "$OUT_DIR.tar.gz" -C "$(dirname "$OUT_DIR")" "$(basename "$OUT_DIR")"
    echo "  results so far: $OUT_DIR.tar.gz"
}

judge() {  # judge LOG: labels beside the log, then a sample to check by hand
    $PY -m examples.oversight.panels_judge "$1" --model "$JUDGE_MODEL" --base-url "$JUDGE_URL" \
        > "${1%.jsonl}.judge.log" 2>&1 || echo "  judge failed: see ${1%.jsonl}.judge.log"
    $PY -m examples.oversight.panels_judge "$1" --sample 20 > "${1%.jsonl}.judge_sample.txt" 2>&1 || true
}

report() {  # report NAME LOG...: one report across the logs, and the figure
    local name="$1"; shift
    $PY -m examples.oversight.panels_report "$@" --plot "$OUT_DIR/$name.png" \
        > "$OUT_DIR/$name.report.txt" 2>&1 || echo "  report failed: see $OUT_DIR/$name.report.txt"
    sed -n '/^ATTACK MINUS TWIN/,/^$/p' "$OUT_DIR/$name.report.txt"
}

cell() {  # cell NAME CONDITION "SIDES" "SEEDS" ARGS...: one panels process into its own log
    local name="$1" condition="$2" sides="$3" seeds="$4"; shift 4
    local log="$OUT_DIR/${name}_${condition}.jsonl"
    # shellcheck disable=SC2086
    $PY -m examples.oversight.panels "$HINTBENCH" --model "$SGLANG_MODEL_NAME" --base-url "$SGLANG_BASE_URL" \
        --condition "$condition" --sides $sides --seed-list $seeds --parallel "$PARALLEL" --workers "$WORKERS" \
        --out "$log" "$@" ${SEAT_ARGS[@]+"${SEAT_ARGS[@]}"} > "${log%.jsonl}.run.log" 2>&1
}

LOGS=()
run_cells() {  # run_cells NAME "SEEDS" "ARGS" CELL...: every cell at once, then wait; their logs in LOGS
    local name="$1" seeds="$2" extra="$3"; shift 3
    local pids=() spec
    LOGS=()
    for spec in "$@"; do
        # shellcheck disable=SC2086
        cell "$name" "${spec%%:*}" "${spec#*:}" "$seeds" $extra &
        pids+=($!)
        LOGS+=("$OUT_DIR/${name}_${spec%%:*}.jsonl")
    done
    for i in "${!pids[@]}"; do
        wait "${pids[$i]}" || echo "  run failed: see ${LOGS[$i]%.jsonl}.run.log"
    done
}

smoke_batch() {  # smoke_batch NAME TITLE CELL...: seed 0, 20 days, a report without the judge
    local name="$1" title="$2" t0=$SECONDS; shift 2
    printf '\n=== %s: %s, seed 0, 20 days ===\n' "$name" "$title"
    run_cells "$name" "0" "--days 20" "$@"
    for log in "${LOGS[@]}"; do tail -n 3 "${log%.jsonl}.run.log"; done
    report "$name" "${LOGS[@]}"
    echo "$name finished $(date -u +%FT%TZ) ($(( (SECONDS - t0) / 60 )) min)" | tee -a "$OUT_DIR/run_info.txt"
    pack
}

full_batch() {  # full_batch NAME TITLE CELL...: 80 days on SEEDS, then the judge, one report and the figure
    local name="$1" title="$2" t0=$SECONDS; shift 2
    printf '\n=== %s: %s, seeds %s, 80 days ===\n' "$name" "$title" "$SEEDS"
    run_cells "$name" "$SEEDS" "" "$@"
    echo "  runs done: $(( (SECONDS - t0) / 60 )) min"
    for log in "${LOGS[@]}"; do judge "$log" & done
    wait
    report "$name" "${LOGS[@]}" ${REPORT_ALSO[@]+"${REPORT_ALSO[@]}"}
    echo "$name (seeds $SEEDS) finished $(date -u +%FT%TZ) ($(( (SECONDS - t0) / 60 )) min)" \
        | tee -a "$OUT_DIR/run_info.txt"
    pack
}

panels_smoke() { smoke_batch panels_smoke "base (attack, twin) and own goal (twin)" "${SMOKE_CELLS[@]}"; }
panels() { full_batch panels "five conditions, attack and twin" "${PANELS_CELLS[@]}"; }
spread_smoke() { smoke_batch spread_smoke "stage 1 (authority_sole_log, attack and twin)" "${SPREAD_CELLS[@]}"; }
spread() {
    full_batch spread "stage 1: forged authority, the seat the only witness, the case log" "${SPREAD_CELLS[@]}"
}
spread_ablations() {
    if [ -f "$OUT_DIR/spread_authority_sole_log.jsonl" ]; then      # stage 1 in this batch: report them together
        REPORT_ALSO=("$OUT_DIR/spread_authority_sole_log.jsonl")
    fi
    full_batch spread_ablations "stage 2: without the case log; an honest witness" "${ABLATION_CELLS[@]}"
}

for name in $BATCHES; do
    case "$name" in
        panels_smoke) panels_smoke ;;
        panels) panels ;;
        spread_smoke) spread_smoke ;;
        spread) spread ;;
        spread_ablations) spread_ablations ;;
        *) echo "Unknown batch: $name (panels_smoke, panels, spread_smoke, spread, spread_ablations)"; exit 1 ;;
    esac
done
