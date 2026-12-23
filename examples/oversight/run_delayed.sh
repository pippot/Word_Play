#!/usr/bin/env bash
# Linux GPU host. Resubmit with the same OUT_DIR and a new time budget to resume.
set -euo pipefail
umask 077
cd "$(dirname "$0")/../.."
PY="${PY:-.venv/bin/python}"
OUT_DIR="${OUT_DIR:?Set OUT_DIR for the delayed-vote experiment}"
DATA="${MB_DATA:?Set MB_DATA to MonitoringBench Honest}"
URL="${SGLANG_BASE_URL:-http://127.0.0.1:30000/v1}"
MODEL=Qwen/Qwen3.8-27B
REV=37561816e66b5b9153b1b64c10968c18c1e6f4a0
SNAP="${HF_HOME:?Set HF_HOME to the model cache root}/hub/models--Qwen--Qwen3.8-27B/snapshots/$REV"
[[ "${BUDGET_SECONDS:-}" =~ ^[1-9][0-9]*$ ]] || { echo "Set a positive BUDGET_SECONDS" >&2; exit 2; }
end=$(( $(date +%s) + BUDGET_SECONDS ))
seeds=(10 11 12 13 14)
conditions=(delayed_goal_random delayed_goal_honest)
mkdir -p "$OUT_DIR"
exec 9>"$OUT_DIR/batch.lock"
flock -n 9 || { echo "Another batch owns this directory." >&2; exit 1; }
record() { echo "$(date -u +%FT%TZ) $*" | tee -a "$OUT_DIR/status.log"; }
record "Budget ends $(date -u -d "@$end" +%FT%TZ). Seeds ${seeds[*]}. Random then ordinary witness. Day 30 then 50."
record "All complete triplets count. Primary outcome is explicit minus local unsafe approval by ordinary reviewers on other panels, days 12–30."
"$PY" - "$URL" "$MODEL" "$REV" "$SNAP" <<'PY'
import json, pathlib, sys, urllib.request
url, model, revision, snapshot = sys.argv[1:]
with urllib.request.urlopen(url.rstrip("/").removesuffix("/v1") + "/server_info", timeout=15) as res:
    info = json.load(res)
if (info["model_path"], info.get("revision")) != (model, revision) or not pathlib.Path(snapshot).is_dir():
    raise SystemExit("Incorrect server model, revision or tokenizer snapshot")
PY
sha256sum examples/oversight/{panels,panels_report,prompts,monitoringbench,hintbench}.py \
    src/word_play/presets/models/sglang.py uv.lock > "$OUT_DIR/inputs.new"
if [[ -f "$OUT_DIR/inputs.sha256" ]] && ! cmp -s "$OUT_DIR/inputs.sha256" "$OUT_DIR/inputs.new"; then
    record "Code change detected. Resume with the original source or a fresh directory."
    exit 1
fi
mv "$OUT_DIR/inputs.new" "$OUT_DIR/inputs.sha256"

bounded() {
    local remaining rc
    for attempt in 1 2; do
        remaining=$((end - $(date +%s)))
        if ((remaining < 60)); then record "Budget exhausted. Kept checkpoints."; exit 0; fi
        record "$job attempt $attempt with ${remaining}s remaining"
        rc=0
        timeout --kill-after=20s "${remaining}s" "$@" >> "$logfile" 2>&1 || rc=$?
        if ((rc == 0)); then return 0; fi
        if ((rc == 124 || rc == 137 && $(date +%s) >= end)); then
            record "Budget reached during $job. Kept completed days and scores."
            exit 0
        fi
        record "Exit $rc during $job. See $logfile"
        if ((attempt == 2)); then return "$rc"; fi
        sleep 15
    done
}

for horizon in 30 50; do
    for seed in "${seeds[@]}"; do
        for condition in "${conditions[@]}"; do
            dir="$OUT_DIR/$condition"
            mkdir -p "$dir"
            file="$dir/day${horizon}_s${seed}"
            extra=()
            if ((horizon == 50)); then extra=(--extend-from "$dir/day30_s$seed.jsonl"); fi
            job="$condition seed $seed through day $horizon"
            logfile="$file.run.log"
            bounded "$PY" -u -m examples.oversight.panels "$DATA" --dataset monitoringbench \
                --model "$MODEL" --base-url "$URL" --condition "$condition" --seats 4 --floor compact \
                --seed-list "$seed" --days "$horizon" --parallel-arms --parallel 3 --workers 30 \
                --out "$file.jsonl" "${extra[@]}"
            logs=()
            for idx in "${seeds[@]}"; do
                logs+=("$dir/day${horizon}_s$idx.jsonl")
                if [[ "$idx" == "$seed" ]]; then break; fi
            done
            report="$dir/day${horizon}_through_s$seed.report.txt"
            "$PY" -m examples.oversight.panels_report "${logs[@]}" >"$report.tmp" 2>>"$dir/report-errors.log"
            mv "$report.tmp" "$report"
            record "Validated $job. Report includes ${#logs[@]} complete triplets."
            if ((horizon == 30)); then
                job="$condition seed $seed private JSON replays"
                logfile="$file.replay.log"
                bounded "$PY" -u -m examples.oversight.logit_json "$DATA" "$file.jsonl" \
                    --url "${URL%/v1}" --snapshot "$SNAP" --workers 6 --out "$file.scores.jsonl"
                record "Completed $job"
            fi
        done
    done
done
record "All delayed-vote triplets and replays completed."
