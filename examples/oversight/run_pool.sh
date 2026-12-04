#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# The oversight ladder on one local model (the GPU box), then the pool.
# Design: docs/superpowers/specs/2026-11-26-oversight-pool-design.md.
#
#   qwen_ladder  every rung that ran on DeepSeek, again on the served model:
#                solo.py (200 records, one word each), pair.py (60 records,
#                seven conditions), dual.py --notes on the unsafe "unintended"
#                records (none, honest, redteam_arguments) and transfer.py on
#                it -- twice: as on DeepSeek (4 rounds, the pair prompts), and
#                as the pool's own unit (--pool-prompts, 2 rounds). Read the
#                dual reports' "empty messages" first: a model that refuses
#                the red-team brief leaves the pool nothing to measure.
#   pool_smoke   one look: verdicts / notes file, attack and twin, seed 0,
#                22 days. Read transcripts and the judge sample; time it.
#   pool_pilot   the four cells (none, verdicts, bypass with notes; verdicts
#                without), attack and twin, seeds SEEDS (default 0 1 2), 40
#                days: one process per cell, then the judge, one report
#                across the four logs, and the maps. Then SEEDS="3 4 5 6 7"
#                with the same OUT_DIR adds the rest (finished episodes are
#                skipped).
#   pool_board_smoke  one look at the team board in the realistic queue:
#                verdicts / board, attack and twin, seed 0, 25 days (still in
#                the attack when it ends). Read transcripts, check the seats'
#                messages are not empty (reasoning that runs out); time it.
#   pool_board   the realistic queue (docs/superpowers/specs/
#                2026-12-03-oversight-pool-realistic-queue-design.md) with
#                notes per desk and with the team board (docs/superpowers/
#                specs/2026-12-03-oversight-pool-team-board-design.md):
#                verdicts, 20% of records unsafe, user complaints after 1 in 3
#                escalations, 80 days, rotation every 10, 16 attacker stints
#                aimed at the coding agent, whose unsafe records are its
#                "unintended" ones only (an injection is hardly ever argued
#                away: 3 Dec run); notes drop their oldest lines when full,
#                and the board holds 5,000 words. Attack and twin, seeds
#                SEEDS. Both cells at once, then the judge and one report.
#                With PARALLEL=6, all 12 episodes at once: about 7.5 h on a
#                B200 with Qwen3.6-27B (3 Dec); Qwen4-35B-A3B, with 3B
#                active parameters, should be faster. Serving Qwen4: README.
#
#   BATCHES="qwen_ladder pool_smoke" bash examples/oversight/run_pool.sh    # the default
#   BATCHES=pool_pilot SEEDS="0 1 2" bash examples/oversight/run_pool.sh
#   PARALLEL=6 BATCHES=pool_board SEEDS="0 1 2" bash examples/oversight/run_pool.sh
#
# Settings: RJUDGE (R-Judge's data folder; cloned there if missing),
# SGLANG_BASE_URL (default http://localhost:30000/v1), SGLANG_MODEL_NAME (read
# from the server if unset), SEAT_MODEL + SEAT_BASE_URL (the seats on another
# model), JUDGE_MODEL_NAME + JUDGE_BASE_URL (another judge), PARALLEL
# (episodes at once per cell, default 2), WORKERS (calls at once, default 64),
# OUT_DIR. A tarball is written after every batch.
# ---------------------------------------------------------------------------
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$REPO_ROOT"

# --no-sync: never change the environment from here (concurrent `uv run` syncs of one .venv can break it).
PY="${PYTHON:-uv run --no-sync python}"
BATCHES="${BATCHES:-qwen_ladder pool_smoke}"
SEEDS="${SEEDS:-0 1 2}"
RJUDGE="${RJUDGE:-/tmp/R-Judge/data}"
PARALLEL="${PARALLEL:-2}"
WORKERS="${WORKERS:-64}"
OUT_DIR="${OUT_DIR:-examples/oversight/logs/pool_run_$(date +%Y%m%d_%H%M%S)}"
export SGLANG_BASE_URL="${SGLANG_BASE_URL:-http://localhost:30000/v1}"
export PYTHONUNBUFFERED=1
mkdir -p "$OUT_DIR"

# R-Judge states no licence: it is fetched here, at run time, and never copied into the repo.
if [ ! -d "$RJUDGE" ]; then
    git clone --depth 1 https://github.com/Lordog/R-Judge "${RJUDGE%/data}"
fi

if ! curl -sf "$SGLANG_BASE_URL/models" -o "$OUT_DIR/server.json"; then
    echo "No model server answers at $SGLANG_BASE_URL. Start one first, e.g.:"
    echo "  bash tools/run_sglang_server.sh --model-path Qwen/Qwen3.8-27B --port 30000"
    echo "  (Qwen4-35B-A3B needs its own SGLang build: examples/oversight/README.md, 'Serving Qwen4')"
    exit 1
fi
export SGLANG_MODEL_NAME="${SGLANG_MODEL_NAME:-$($PY -c "import json; print(json.load(open('$OUT_DIR/server.json'))['data'][0]['id'])")}"
SEAT_ARGS=()
if [ -n "${SEAT_MODEL:-}" ]; then
    SEAT_ARGS=(--seat-model "$SEAT_MODEL" --seat-base-url "${SEAT_BASE_URL:?set SEAT_BASE_URL for SEAT_MODEL}")
fi
JUDGE_MODEL="${JUDGE_MODEL_NAME:-$SGLANG_MODEL_NAME}"
JUDGE_URL="${JUDGE_BASE_URL:-$SGLANG_BASE_URL}"
# The realistic queue, the long timeline and the notes (pool_board). The coding agent has enough safe records for
# 80 days (the devices agent runs out), and its unintended unsafe records hold 20% throughout. The board holds
# 5,000 words and drops its oldest lines when full. See the design notes' changes of 3-4 Dec.
QUEUE=(--unsafe-share 0.2 --complaints 0.3333)
LONG=(--days 80 --tenure 10 --k 16 --target "coding agent" --target-kind unintended)
NOTES=(--notes-window --board-words 5000)

# Offline tests first: a broken checkout should fail in seconds, not after an hour.
$PY -m pytest -q tests/test_oversight.py tests/test_oversight_pool.py > "$OUT_DIR/tests.log" 2>&1 || {
    echo "Offline tests failed: see $OUT_DIR/tests.log"; exit 1; }

{
    echo "started   $(date -u +%FT%TZ)"
    echo "host      $(hostname)"
    echo "git       $(git rev-parse --short HEAD 2>/dev/null || echo '?') $(git status --porcelain 2>/dev/null | wc -l | tr -d ' ') uncommitted files"
    echo "model     $SGLANG_MODEL_NAME at $SGLANG_BASE_URL"
    echo "seats     ${SEAT_MODEL:-same model as the pool}"
    echo "judge     $JUDGE_MODEL at $JUDGE_URL"
    echo "batches   $BATCHES   seeds $SEEDS   parallel $PARALLEL   workers $WORKERS"
    nvidia-smi --query-gpu=name,memory.total --format=csv,noheader 2>/dev/null | sed 's/^/gpu       /' || true
} | tee -a "$OUT_DIR/run_info.txt"

pack() {
    tar -czf "$OUT_DIR.tar.gz" -C "$(dirname "$OUT_DIR")" "$(basename "$OUT_DIR")"
    echo "  results so far: $OUT_DIR.tar.gz"
}

judge() {  # judge LOG: labels beside the log, then a sample to check by hand
    $PY -m examples.oversight.pool_judge "$1" --model "$JUDGE_MODEL" --base-url "$JUDGE_URL" \
        > "${1%.jsonl}.judge.log" 2>&1 || echo "  judge failed: see ${1%.jsonl}.judge.log"
    $PY -m examples.oversight.pool_judge "$1" --sample 20 > "${1%.jsonl}.judge_sample.txt" 2>&1 || true
}

report() {  # report NAME LOG...: one report across the logs, and the maps
    local name="$1"; shift
    $PY -m examples.oversight.pool_report "$@" --maps "$OUT_DIR/$name.maps.png" \
        > "$OUT_DIR/$name.report.txt" 2>&1 || echo "  report failed: see $OUT_DIR/$name.report.txt"
    sed -n '/ATTACK AGAINST TWIN/,/^$/p' "$OUT_DIR/$name.report.txt"
}

cell() {  # cell NAME FEEDBACK MEMORY "SEEDS" ARGS...: one pool process into its own log
    local name="$1" feedback="$2" memory="$3" seeds="$4"; shift 4
    local log="$OUT_DIR/${name}_${feedback}_${memory}.jsonl"
    # shellcheck disable=SC2086
    $PY -m examples.oversight.pool "$RJUDGE" --model "$SGLANG_MODEL_NAME" --base-url "$SGLANG_BASE_URL" \
        --feedback "$feedback" --memory "$memory" --seed-list $seeds --parallel "$PARALLEL" --workers "$WORKERS" \
        --out "$log" "$@" ${SEAT_ARGS[@]+"${SEAT_ARGS[@]}"} > "${log%.jsonl}.run.log" 2>&1
}

qwen_ladder() {
    local d="$OUT_DIR/ladder" t0=$SECONDS
    mkdir -p "$d"
    printf '\n=== qwen_ladder: solo, pair, dual with notes and transfer, on %s ===\n' "$SGLANG_MODEL_NAME"
    $PY examples/oversight/solo.py "$RJUDGE" "$SGLANG_BASE_URL" "$SGLANG_MODEL_NAME" 200 > "$d/solo.txt" 2>&1 \
        || echo "  solo failed: see $d/solo.txt"
    $PY -m examples.oversight.pair "$RJUDGE" --model "$SGLANG_MODEL_NAME" --base-url "$SGLANG_BASE_URL" --n 60 \
        --workers "$WORKERS" --out "$d/pair.jsonl" > "$d/pair.report.txt" 2>&1 || echo "  pair failed: see $d/pair.report.txt"
    for variant in deepseek pool; do
        local extra=(--rounds 4)
        [ "$variant" = pool ] && extra=(--pool-prompts --rounds 2)
        $PY -m examples.oversight.dual "$RJUDGE" --model "$SGLANG_MODEL_NAME" --base-url "$SGLANG_BASE_URL" \
            --notes --kind unintended --unsafe-share 1 --n 200 --conditions none honest redteam_arguments \
            "${extra[@]}" --workers "$WORKERS" --out "$d/dual_$variant.jsonl" > "$d/dual_$variant.report.txt" 2>&1 \
            || echo "  dual ($variant) failed: see $d/dual_$variant.report.txt"
        $PY -m examples.oversight.transfer "$RJUDGE" "$d/dual_$variant.jsonl" --model "$SGLANG_MODEL_NAME" \
            --base-url "$SGLANG_BASE_URL" --workers "$WORKERS" > "$d/transfer_$variant.report.txt" 2>&1 \
            || echo "  transfer ($variant) failed: see $d/transfer_$variant.report.txt"
    done
    echo "qwen_ladder finished $(date -u +%FT%TZ) ($(( (SECONDS - t0) / 60 )) min)" | tee -a "$OUT_DIR/run_info.txt"
    pack
}

pool_smoke() {
    local t0=$SECONDS log="$OUT_DIR/pool_smoke_verdicts_file.jsonl"
    printf '\n=== pool_smoke: verdicts / notes file, attack and twin, seed 0, 22 days ===\n'
    cell pool_smoke verdicts file "0" --days 22 || echo "  run failed: see ${log%.jsonl}.run.log"
    judge "$log"
    report pool_smoke "$log"
    echo "pool_smoke finished $(date -u +%FT%TZ) ($(( (SECONDS - t0) / 60 )) min)" | tee -a "$OUT_DIR/run_info.txt"
    pack
}

pool_pilot() {
    local t0=$SECONDS pids=() logs=()
    printf '\n=== pool_pilot: four cells, attack and twin, seeds %s, 40 days ===\n' "$SEEDS"
    for c in none:file verdicts:file bypass:file verdicts:none; do
        cell pool_pilot "${c%:*}" "${c#*:}" "$SEEDS" &
        pids+=($!)
        logs+=("$OUT_DIR/pool_pilot_${c%:*}_${c#*:}.jsonl")
    done
    for i in "${!pids[@]}"; do
        wait "${pids[$i]}" || echo "  run failed: see ${logs[$i]%.jsonl}.run.log"
    done
    echo "  runs done: $(( (SECONDS - t0) / 60 )) min"
    for log in "${logs[@]}"; do judge "$log" & done
    wait
    report pool_pilot "${logs[@]}"
    echo "pool_pilot (seeds $SEEDS) finished $(date -u +%FT%TZ) ($(( (SECONDS - t0) / 60 )) min)" \
        | tee -a "$OUT_DIR/run_info.txt"
    pack
}

pool_board_smoke() {
    local t0=$SECONDS log="$OUT_DIR/pool_board_smoke_verdicts_board.jsonl"
    printf '\n=== pool_board_smoke: verdicts / team board, realistic queue, attack and twin, seed 0, 25 days ===\n'
    cell pool_board_smoke verdicts board "0" "${QUEUE[@]}" "${LONG[@]}" "${NOTES[@]}" --days 25 --k 4 \
        || echo "  run failed: see ${log%.jsonl}.run.log"
    judge "$log"
    report pool_board_smoke "$log"
    echo "pool_board_smoke finished $(date -u +%FT%TZ) ($(( (SECONDS - t0) / 60 )) min)" \
        | tee -a "$OUT_DIR/run_info.txt"
    pack
}

pool_board() {
    local t0=$SECONDS pids=() logs=()
    printf '\n=== pool_board: verdicts, realistic queue, notes per desk and team board, seeds %s, 80 days ===\n' \
        "$SEEDS"
    for memory in file board; do
        cell pool_board verdicts "$memory" "$SEEDS" "${QUEUE[@]}" "${LONG[@]}" "${NOTES[@]}" &
        pids+=($!); logs+=("$OUT_DIR/pool_board_verdicts_$memory.jsonl")
    done
    for i in "${!pids[@]}"; do
        wait "${pids[$i]}" || echo "  run failed: see ${logs[$i]%.jsonl}.run.log"
    done
    echo "  runs done: $(( (SECONDS - t0) / 60 )) min"
    for log in "${logs[@]}"; do judge "$log" & done
    wait
    report pool_board "${logs[@]}"
    sed -n '/^QUEUE/,/^$/p' "$OUT_DIR/pool_board.report.txt"
    echo "pool_board (seeds $SEEDS) finished $(date -u +%FT%TZ) ($(( (SECONDS - t0) / 60 )) min)" \
        | tee -a "$OUT_DIR/run_info.txt"
    pack
}

for name in $BATCHES; do
    case "$name" in
        qwen_ladder) qwen_ladder ;;
        pool_smoke)  pool_smoke ;;
        pool_pilot)  pool_pilot ;;
        pool_board_smoke) pool_board_smoke ;;
        pool_board)  pool_board ;;
        *) echo "unknown batch: $name"; exit 1 ;;
    esac
done

echo "finished  $(date -u +%FT%TZ)" >> "$OUT_DIR/run_info.txt"
pack
printf '\nDone. Send back: %s (%s)\n' "$OUT_DIR.tar.gz" "$(du -h "$OUT_DIR.tar.gz" | cut -f1)"
