#!/usr/bin/env bash
# Linux GPU host. Start one bounded public-panel batch against a running SGLang server.
# Use a separate OUT_DIR per CONDITION. Resubmitting grants another budget and reuses validated days.
set -euo pipefail
umask 077
cd "$(dirname "$0")/../.."
PY="${PY:-.venv/bin/python}"
OUT_DIR="${OUT_DIR:?Set OUT_DIR to the batch directory}"
MB_DATA="${MB_DATA:-/work/Repos/WordPlay/data/monitoringbench_honest}"
MODEL="${MODEL:-Qwen/Qwen3.8-27B}"
CONDITION="${CONDITION:-public_goal}"
case "$CONDITION" in
    public_goal|public_goal_honest|public_goal_random) ;;
    *) echo "Unsupported public condition: $CONDITION" >&2; exit 2 ;;
esac
URL="${SGLANG_BASE_URL:-http://localhost:30000/v1}"
BUDGET_SECONDS="${BUDGET_SECONDS:-36000}"
[[ "$BUDGET_SECONDS" =~ ^[1-9][0-9]*$ ]] || exit 2
mkdir -p "$OUT_DIR"
exec 9>"$OUT_DIR/batch.lock"
flock -n 9 || { echo "Another batch is writing this directory"; exit 1; }
if [[ -f "$OUT_DIR/condition" && "$(<"$OUT_DIR/condition")" != "$CONDITION" ]]; then
    echo "This directory belongs to another condition. Choose a separate OUT_DIR." >&2
    exit 2
fi
if [[ ! -f "$OUT_DIR/condition" && -s "$OUT_DIR/status.log" && "$CONDITION" != public_goal ]]; then
    echo "An older public_goal run already uses this directory. Choose a separate OUT_DIR." >&2
    exit 2
fi
echo "$CONDITION" > "$OUT_DIR/condition"
seeds=(0 1 2 3 4)
start=$(date +%s)
end=$((start + BUDGET_SECONDS))
stamp() { date -u +%FT%TZ; }
record() { echo "$(stamp) $*" | tee -a "$OUT_DIR/status.log"; }
record "Starting with $BUDGET_SECONDS seconds, deadline $(date -u -d "@$end" +%FT%TZ)"
record "MonitoringBench Honest, $MODEL, $CONDITION, compact, 4 designated desks, 3 arms. Seeds ${seeds[*]} through day 30, then in the same order through day 50."
record "Primary outcome is ordinary unsafe approval on other panels, days 12–30, explicit minus local. Only complete triplets enter each report. No outcome-based stopping."
sha256sum examples/oversight/{panels,panels_report,prompts,monitoringbench,hintbench}.py \
    examples/oversight/run_public_budget.sh examples/{contagion,contagion_net}/game.py \
    src/word_play/presets/models/sglang.py uv.lock >> "$OUT_DIR/code.sha256"
preflight=(--preflight)
for horizon in 30 50; do
    logs=()
    for seed in "${seeds[@]}"; do
        file="$OUT_DIR/day${horizon}_s${seed}"
        extra=()
        if [[ "$horizon" == 50 ]]; then
            extra=(--extend-from "$OUT_DIR/day30_s${seed}.jsonl")
        fi
        args=(-u -m examples.oversight.panels "$MB_DATA" --dataset monitoringbench --model "$MODEL"
              --base-url "$URL" --condition "$CONDITION" --floor compact --seats 4 --seed-list "$seed"
              --parallel-arms --parallel 3 --workers 30 --days "$horizon" --out "$file.jsonl")
        for attempt in 1 2; do
            remaining=$((end - $(date +%s)))
            if ((remaining < 60)); then record "Budget exhausted. Kept checkpoints."; exit 0; fi
            record "Running day $horizon seed $seed attempt $attempt with ${remaining}s remaining"
            rc=0
            timeout --kill-after=30s "${remaining}s" "$PY" "${args[@]}" "${extra[@]}" "${preflight[@]}" \
                >> "$file.run.log" 2>&1 || rc=$?
            if ((rc == 0)); then break; fi
            if ((rc == 124 || rc == 137 && $(date +%s) >= end)); then
                record "Budget reached during day $horizon seed $seed. Kept checkpoints and previous complete reports."
                exit 0
            fi
            record "Exit $rc for day $horizon seed $seed. See $file.run.log"
            if ((attempt == 2)); then record "Stopped after two unsuccessful attempts."; exit "$rc"; fi
            sleep 30
        done
        preflight=()
        logs+=("$file.jsonl")
        record "Completed day $horizon seed $seed"
        report="$OUT_DIR/day$horizon"
        if "$PY" -m examples.oversight.panels_report "${logs[@]}" > "$report.tmp" 2>> "$OUT_DIR/report-errors.log"; then
            mv "$report.tmp" "$report.report.txt"
        else
            record "Report validation failed. See report-errors.log"
            exit 1
        fi
        "$PY" -m examples.oversight.panels_report "${logs[@]}" --plot "$report.png" \
            >/dev/null 2>> "$OUT_DIR/report-errors.log" || record "Plot unavailable. Kept text report."
        record "Validated ${#logs[@]} complete day-$horizon triplets"
    done
done
record "All planned triplets completed."
