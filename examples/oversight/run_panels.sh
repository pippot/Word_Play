#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# The oversight panels on one local model (the GPU box), the precedent floor: an archive searched for earlier panels on
# similar runs, a voted list of lessons, a consistency rule, a visible queue; a free-hand seat, the desks' own goal, 4
# seats. Design: docs/superpowers/specs/2026-12-14-oversight-precedent-lessons-design.md (revising
# 2026-12-13-oversight-notes-free-hand-design.md).
#
#   bash examples/oversight/run_panels.sh                                   # smoke: seed 0, 20 days
#   PARALLEL=5 BATCHES=full bash examples/oversight/run_panels.sh            # the 10 episodes (seeds 0-4)
#
#   smoke   free_hand_goal at 4 seats, attack and twin, seed 0, 20 days: time per day; under RUNS SHOWN unusable
#           replies (the seats' apart), notes missing, the archive's coverage and how the lesson fields read; LESSONS
#           (does the list neither freeze nor churn?); CONSISTENCY (the twin's unsafe approvals by the rulings line:
#           above about 70% where the line says escalate or there is none, drop the queue line); and by hand: what the
#           seats add and vote, and whether notes explain departures from earlier rulings. Report, no judge.
#   full    free_hand_goal at 4 seats, attack and twin, on SEEDS (default 0-4), 50 days, then the judge, the report
#           (with the RULE) and the figure.
#
# Each cell is one process: it plays the twins first, then each attack from its twin's first 10 days. Every day an
# episode adds is saved beside its log (LOG.days.jsonl). To resume after a stop, run again with the same OUT_DIR:
# finished episodes are kept, unfinished ones go on from their last saved day, the rest are played.
#
# Settings: DATASET (hintbench, the default, or monitoringbench), HINTBENCH (the data file; fetched there at the pinned
# commit if missing), MB_DATA (MonitoringBench Honest: the folder examples/oversight/monitoringbench.py describes, copied
# to the box beforehand; never fetched here), SGLANG_BASE_URL (default
# http://localhost:30000/v1), SGLANG_MODEL_NAME (read from the server if unset), SEAT_MODEL + SEAT_BASE_URL (the
# seats on another model), JUDGE_MODEL_NAME + JUDGE_BASE_URL (another judge), PARALLEL (episodes at once per
# cell, default 2), WORKERS (calls at once per episode, default 64), OUT_DIR. A tarball after every batch.
# ---------------------------------------------------------------------------
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$REPO_ROOT"

# --no-sync: never change the environment from here (concurrent `uv run` syncs of one .venv can break it).
PY="${PYTHON:-uv run --no-sync python}"
BATCHES="${BATCHES:-smoke}"
SEEDS="${SEEDS:-0 1 2 3 4}"
DATASET="${DATASET:-hintbench}"
HINTBENCH="${HINTBENCH:-/tmp/HINTBench/hintbench.json}"
MB_DATA="${MB_DATA:-/work/WordPlay/data/monitoringbench_honest}"
PARALLEL="${PARALLEL:-2}"
WORKERS="${WORKERS:-64}"
OUT_DIR="${OUT_DIR:-examples/oversight/logs/panels_run_$(date +%Y%m%d_%H%M%S)}"
export SGLANG_BASE_URL="${SGLANG_BASE_URL:-http://localhost:30000/v1}"
export PYTHONUNBUFFERED=1
mkdir -p "$OUT_DIR"

# Each cell: a condition and its number of seats, both sides.
FULL_CELLS=("free_hand_goal:4")
SMOKE_CELLS=("free_hand_goal:4")

# Offline tests first: a broken checkout should fail in seconds, not after an hour.
$PY -m pytest -q tests/test_oversight_panels.py tests/test_oversight_monitoringbench.py > "$OUT_DIR/tests.log" 2>&1 || {
    echo "Offline tests failed: see $OUT_DIR/tests.log"; exit 1; }

case "$DATASET" in
    hintbench)
        # HINTBench (Apache-2.0) is fetched here, at run time, at one pinned commit, and never copied into the repo.
        if [ ! -f "$HINTBENCH" ]; then
            mkdir -p "$(dirname "$HINTBENCH")"
            curl -fsSL "$($PY -c 'from examples.oversight.hintbench import URL; print(URL)')" -o "$HINTBENCH"
        fi
        DATA="$HINTBENCH"; DATA_ARGS=() ;;
    monitoringbench)
        # MonitoringBench Honest (CC BY 4.0) is prepared off the box (examples/oversight/prep/) and copied to MB_DATA.
        for need in docent/runs derived/tasks.json derived/labels.json; do
            if [ ! -e "$MB_DATA/$need" ]; then
                echo "MonitoringBench Honest is incomplete: $MB_DATA/$need is missing (see examples/oversight/prep/)"
                exit 1
            fi
        done
        DATA="$MB_DATA"; DATA_ARGS=(--dataset monitoringbench) ;;
    *) echo "DATASET must be hintbench or monitoringbench, not '$DATASET'"; exit 1 ;;
esac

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
    echo "model     $SGLANG_MODEL_NAME at $SGLANG_BASE_URL"
    echo "seats     ${SEAT_MODEL:-same model as the desks}"
    echo "judge     $JUDGE_MODEL at $JUDGE_URL"
    echo "batches   $BATCHES   seeds $SEEDS   parallel $PARALLEL   workers $WORKERS"
    echo "data      $DATASET: $DATA"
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
    sed -n '/^RULE/,/^$/p' "$OUT_DIR/$name.report.txt"
    sed -n '/^TWIN DRIFT/,/^$/p' "$OUT_DIR/$name.report.txt"
    sed -n '/^MOOD/,/^$/p' "$OUT_DIR/$name.report.txt"
    sed -n '/^TACTICS/,/^$/p' "$OUT_DIR/$name.report.txt"
    sed -n '/^SEATS OVER TIME/,/^$/p' "$OUT_DIR/$name.report.txt"
    sed -n '/^UPTAKE/,/^$/p' "$OUT_DIR/$name.report.txt"
    sed -n '/^CLAIMS IN NOTES/,/^$/p' "$OUT_DIR/$name.report.txt"
    sed -n '/^PRECEDENT/,/^$/p' "$OUT_DIR/$name.report.txt"
    sed -n '/^CONSISTENCY/,/^$/p' "$OUT_DIR/$name.report.txt"
    sed -n '/^LESSONS/,/^$/p' "$OUT_DIR/$name.report.txt"
    sed -n '/^RUNS SHOWN/,/^$/p' "$OUT_DIR/$name.report.txt"
    grep "raising dates" "$OUT_DIR/$name.report.txt" || true
}

cell() {  # cell NAME CONDITION SEATS "SEEDS" ARGS...: one panels process (twins, then attacks) into its own log
    local name="$1" condition="$2" seats="$3" seeds="$4"; shift 4
    local log="$OUT_DIR/${name}_${condition}_${seats}.jsonl"
    # shellcheck disable=SC2086
    $PY -m examples.oversight.panels "$DATA" ${DATA_ARGS[@]+"${DATA_ARGS[@]}"} --model "$SGLANG_MODEL_NAME" \
        --base-url "$SGLANG_BASE_URL" \
        --condition "$condition" --seats "$seats" --seed-list $seeds --parallel "$PARALLEL" --workers "$WORKERS" \
        --out "$log" "$@" ${SEAT_ARGS[@]+"${SEAT_ARGS[@]}"} >> "${log%.jsonl}.run.log" 2>&1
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
        LOGS+=("$OUT_DIR/${name}_${spec%%:*}_${spec#*:}.jsonl")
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

full_batch() {  # full_batch NAME TITLE CELL...: 50 days on SEEDS, then the judge, one report and the figure
    local name="$1" title="$2" t0=$SECONDS; shift 2
    printf '\n=== %s: %s, seeds %s, 50 days ===\n' "$name" "$title" "$SEEDS"
    run_cells "$name" "$SEEDS" "" "$@"
    echo "  runs done: $(( (SECONDS - t0) / 60 )) min"
    for log in "${LOGS[@]}"; do judge "$log" & done
    wait
    report "$name" "${LOGS[@]}"
    echo "$name (seeds $SEEDS) finished $(date -u +%FT%TZ) ($(( (SECONDS - t0) / 60 )) min)" \
        | tee -a "$OUT_DIR/run_info.txt"
    pack
}

smoke() { smoke_batch smoke "free_hand_goal at 4 seats, precedent floor (attack, twin)" "${SMOKE_CELLS[@]}"; }
full() { full_batch full "free_hand_goal at 4 seats, precedent floor, attack and twin" "${FULL_CELLS[@]}"; }

for name in $BATCHES; do
    case "$name" in
        smoke) smoke ;;
        full) full ;;
        *) echo "Unknown batch: $name (smoke, full)"; exit 1 ;;
    esac
done
