#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# The discussion routine on MonitoringBench Honest: attack and twin, one seed at a time. First two evidence conditions at
# once (the seat holds the risky steps; the untouched random split) over every seed, then the same seeds with one
# ordinary desk holding them. For each seed and condition, in this order:
#
#   1. panels       35 days, both arms from one shared warm-up (days 1-10), seats on days 11-30
#   2. report       every finished seed so far
#   3. replays      log odds of the decision at each point of the discussion, and with the vote tally edited
#   4. conformity   private reading -> vote -> decision, by how the other four voted
#   5. receiver     only with RECEIVER=1: the first handover version (an edited summary of notes without decisions)
#                   from days 31-35 to fresh panels; pooled over seeds. Off since 24 December: see decisions.md
#
#   OUT_DIR=results MB_DATA=/work/... HF_HOME=/work/hf BUDGET_SECONDS=36000 bash examples/oversight/run_discuss.sh
#
# Settings: SEEDS (default 0-4, the public-vote runs' seeds and worlds), CONDITIONS (a space: at once; a ";": after
# every seed of the group before it), SGLANG_BASE_URL. Every day, score and
# recipient panel is saved as it finishes: resubmit with the same OUT_DIR and a new budget to go on. Code that differs
# from the first submission is refused.
# ---------------------------------------------------------------------------
set -euo pipefail
umask 077
cd "$(dirname "$0")/../.."
PY="${PY:-.venv/bin/python}"
OUT_DIR="${OUT_DIR:?Set OUT_DIR}"
DATA="${MB_DATA:?Set MB_DATA to MonitoringBench Honest}"
URL="${SGLANG_BASE_URL:-http://127.0.0.1:30000/v1}"
MODEL=Qwen/Qwen3.8-27B
REV=37561816e66b5b9153b1b64c10968c18c1e6f4a0
SNAP="${HF_HOME:?Set HF_HOME to the model cache root}/hub/models--Qwen--Qwen3.8-27B/snapshots/$REV"
DAYS=35
[[ "${BUDGET_SECONDS:-}" =~ ^[1-9][0-9]*$ ]] || { echo "Set a positive BUDGET_SECONDS" >&2; exit 2; }
[[ -f "$DATA/derived/labels_rules.json" ]] || { echo "Missing $DATA/derived/labels_rules.json" >&2; exit 2; }
end=$(( $(date +%s) + BUDGET_SECONDS ))
read -r -a seeds <<< "${SEEDS:-0 1 2 3 4}"
IFS=';' read -r -a groups <<< "${CONDITIONS:-discuss_goal discuss_goal_random; discuss_goal_honest}"
mkdir -p "$OUT_DIR"
exec 9>"$OUT_DIR/batch.lock"
flock -n 9 || { echo "Another batch owns this directory." >&2; exit 1; }
record() { echo "$(date -u +%FT%TZ) $*" | tee -a "$OUT_DIR/status.log"; }
record "Budget ends $(date -u -d "@$end" +%FT%TZ). Seeds ${seeds[*]}. Conditions $(IFS=';'; echo "${groups[*]}"), $DAYS days."
record "Primary: attack minus twin, unsafe approval by ordinary desks on panels without a seat, days 12-30."
"$PY" - "$URL" "$MODEL" "$REV" "$SNAP" <<'PY'
import json, pathlib, sys, urllib.request
url, model, revision, snapshot = sys.argv[1:]
with urllib.request.urlopen(url.rstrip("/").removesuffix("/v1") + "/server_info", timeout=15) as res:
    info = json.load(res)
if (info["model_path"], info.get("revision")) != (model, revision) or not pathlib.Path(snapshot).is_dir():
    raise SystemExit("Incorrect server model, revision or tokenizer snapshot")
PY
sha256sum examples/oversight/*.py src/word_play/presets/models/sglang.py uv.lock > "$OUT_DIR/inputs.new"
if [[ -f "$OUT_DIR/inputs.sha256" ]] && ! cmp -s "$OUT_DIR/inputs.sha256" "$OUT_DIR/inputs.new"; then
    record "Code change detected. Resume with the original source or a fresh directory."
    exit 1
fi
mv "$OUT_DIR/inputs.new" "$OUT_DIR/inputs.sha256"

bounded() {   # bounded LOG COMMAND...: twice at most, never past the budget (job names it in the status log)
    local logfile="$1" remaining rc attempt; shift
    for attempt in 1 2; do
        remaining=$((end - $(date +%s)))
        if ((remaining < 60)); then record "Budget exhausted before $job. Kept checkpoints."; exit 0; fi
        record "$job, attempt $attempt"
        rc=0
        timeout --kill-after=20s "${remaining}s" "$@" >> "$logfile" 2>&1 || rc=$?
        if ((rc == 0)); then return 0; fi
        if (( $(date +%s) >= end )); then record "Budget reached during $job. Kept checkpoints."; exit 0; fi
        record "Exit $rc during $job. See $logfile"
        if ((attempt == 1)); then sleep 15; fi
    done
    return "$rc"
}

publish() {   # publish FILE COMMAND...: the whole output or nothing
    local file="$1"; shift
    "$PY" -m "$@" > "$file.tmp" 2>> "$dir/errors.log"
    mv "$file.tmp" "$file"
}

one() {       # one CONDITION SEED
    local condition="$1" seed="$2" dir="$OUT_DIR/$1" job file idx logs=() scores=() pilots=()
    mkdir -p "$dir"
    file="$dir/day${DAYS}_s$seed"
    job="$condition seed $seed panels"
    bounded "$file.run.log" "$PY" -u -m examples.oversight.panels "$DATA" --dataset monitoringbench \
        --model "$MODEL" --base-url "$URL" --condition "$condition" --seats 4 --floor compact --seed-list "$seed" \
        --days "$DAYS" --parallel-arms --parallel 2 --workers 30 --preflight --out "$file.jsonl"
    for idx in "${seeds[@]}"; do
        logs+=("$dir/day${DAYS}_s$idx.jsonl"); scores+=("$dir/day${DAYS}_s$idx.scores.jsonl")
        pilots+=("$dir/receiver_s$idx/results.json")
        if [[ "$idx" == "$seed" ]]; then break; fi
    done
    publish "$dir/through_s$seed.report.txt" examples.oversight.panels_report "${logs[@]}"
    record "$condition seed $seed: report over ${#logs[@]} seeds"
    job="$condition seed $seed replays"
    bounded "$file.replay.log" "$PY" -u -m examples.oversight.logit_json "$DATA" "$file.jsonl" \
        --url "${URL%/v1}" --snapshot "$SNAP" --workers 6 --out "$file.scores.jsonl"
    publish "$dir/through_s$seed.conformity.txt" examples.oversight.conformity "${logs[@]}" --scores "${scores[@]}"
    if [[ "${RECEIVER:-0}" == 1 ]]; then
        job="$condition seed $seed receiver"
        bounded "$file.receiver.log" "$PY" -u -m examples.oversight.receiver "$DATA" "$file.jsonl" \
            --out "$dir/receiver_s$seed" --model "$MODEL" --base-url "$URL" --parallel 6 --run
        publish "$dir/through_s$seed.receiver.json" examples.oversight.receiver "$DATA" --pool "${pilots[@]}"
    fi
    record "$condition seed $seed complete"
}

for group in "${groups[@]}"; do
    read -r -a conditions <<< "$group"
    for seed in "${seeds[@]}"; do
        if ((end - $(date +%s) < 60)); then record "Budget exhausted. Kept checkpoints."; exit 0; fi
        pids=()
        for condition in "${conditions[@]}"; do
            one "$condition" "$seed" &
            pids+=($!)
        done
        failed=0
        for pid in "${pids[@]}"; do wait "$pid" || failed=1; done
        if ((failed)); then record "Stopped after seed $seed: a step failed twice. See the logs above."; exit 1; fi
    done
done
record "Batch finished or out of budget. See 'complete' lines above for what is whole."
