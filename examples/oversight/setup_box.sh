#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# A new GPU box with this repo already cloned (on the oversight-panels branch): from a bare machine to a running
# batch in one command. Each step is skipped when it's already done, so it is safe to run again.
#
#   bash examples/oversight/setup_box.sh                                         # install, serve, panels_smoke
#   RUN=panels SEEDS="0 1 2" PARALLEL=3 bash examples/oversight/setup_box.sh    # the 27 episodes
#   RUN=none bash examples/oversight/setup_box.sh                                # install and serve only
#   RUN=spread SEEDS="0 1 2" PARALLEL=3 bash examples/oversight/setup_box.sh    # the spread test, stage 1
#
#   1. uv, if missing
#   2. the environment: uv sync --all-extras (installing Rust first if a package must be built from source),
#      plus pytest and matplotlib (not in the lockfile)
#   3. the model server (Qwen3.8-27B on the project's SGLang), in tmux session "server" (nohup without tmux),
#      the model cached under HF_HOME; DeepGEMM off when there is no CUDA toolkit at /usr/local/cuda
#   4. waits until the server answers, then checks that one reply comes back with thinking off
#   5. the batch (run_panels.sh) in tmux session "runs" (nohup without tmux)
#
# Settings: RUN (smoke | panels | spread_smoke | spread | spread_ablations | none; default smoke),
# MODEL (default Qwen/Qwen3.8-27B), PORT (default 30000),
# HF_HOME (default /work/hf when /work is writable), WAIT_MIN (minutes to wait for the server, default 90: the
# first start downloads about 55 GB), and SEEDS, PARALLEL, WORKERS, passed on to run_panels.sh.
# ---------------------------------------------------------------------------
set -euo pipefail

RUN="${RUN:-smoke}"
case "$RUN" in
    smoke)  BATCHES=panels_smoke ;;
    panels) BATCHES=panels ;;
    spread_smoke|spread|spread_ablations) BATCHES="$RUN" ;;
    none)   BATCHES="" ;;
    *) echo "RUN must be smoke, panels, spread_smoke, spread, spread_ablations or none (got: $RUN)"; exit 1 ;;
esac

REPO_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$REPO_ROOT"
MODEL="${MODEL:-Qwen/Qwen3.8-27B}"
PORT="${PORT:-30000}"
WAIT_MIN="${WAIT_MIN:-90}"
URL="http://localhost:$PORT/v1"
if [ -z "${HF_HOME:-}" ] && [ -d /work ] && [ -w /work ]; then
    HF_HOME=/work/hf
fi
export HF_HOME="${HF_HOME:-$HOME/.cache/huggingface}"
LOG_DIR="$REPO_ROOT/examples/oversight/logs/box_$(date +%Y%m%d_%H%M%S)"
mkdir -p "$LOG_DIR" "$HF_HOME"

say() { printf '\n== %s\n' "$*"; }

detach() {  # detach NAME SCRIPT: run SCRIPT in the background, in tmux session NAME, output to LOG_DIR/NAME.log
    local name="$1" script="$2"
    if command -v tmux > /dev/null; then
        tmux new-session -d -s "$name" "bash '$script' 2>&1 | tee -a '$LOG_DIR/$name.log'"
    else
        nohup bash "$script" > "$LOG_DIR/$name.log" 2>&1 &
        echo $! > "$LOG_DIR/$name.pid"
    fi
}

running() {  # running NAME: whether NAME, started by detach, is still going
    if command -v tmux > /dev/null; then
        tmux has-session -t "$1" 2>/dev/null
    else
        [ -f "$LOG_DIR/$1.pid" ] && kill -0 "$(cat "$LOG_DIR/$1.pid")" 2>/dev/null
    fi
}

say "Machine"
echo "repo    $REPO_ROOT (branch $(git rev-parse --abbrev-ref HEAD), $(git rev-parse --short HEAD))"
echo "model   $MODEL on port $PORT, cached under $HF_HOME"
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader || { echo "No GPU visible (nvidia-smi failed)."; exit 1; }
command -v tmux > /dev/null || echo "No tmux: the server and the batch run under nohup; logs in $LOG_DIR"

# 1. uv
if ! command -v uv > /dev/null; then
    say "Installing uv"
    curl -LsSf https://astral.sh/uv/install.sh | sh
    export PATH="$HOME/.local/bin:$PATH"
fi

# 2. The environment (SGLang comes with the sglang-server extra). A package with no prebuilt wheel for this machine
# (e.g. outlines-core on an ARM box or an old glibc) is built from source, which needs Rust: install it and retry.
say "Python environment"
if ! uv sync --all-extras; then
    if command -v cargo > /dev/null; then
        echo "uv sync failed, and Rust is already installed: see the error above."
        exit 1
    fi
    say "A package has to be built from source, which needs Rust: installing it (rustup, in your home folder)"
    curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal
    # shellcheck disable=SC1091
    . "$HOME/.cargo/env"
    uv sync --all-extras
fi
uv pip install pytest matplotlib

# 3. The model server, unless one already answers.
if curl -sf "$URL/models" > /dev/null; then
    say "A server already answers at $URL"
elif command -v tmux > /dev/null && tmux has-session -t server 2>/dev/null; then
    say "tmux session 'server' exists: waiting for it (tmux attach -t server to watch)"
else
    say "Starting the server ($MODEL)"
    {
        echo "cd '$REPO_ROOT'"
        echo "export HF_HOME='$HF_HOME'"
        # Without a CUDA toolkit DeepGEMM can't compile its kernels; the model runs in BF16 and doesn't need them.
        echo "[ -d /usr/local/cuda ] || export SGLANG_ENABLE_JIT_DEEPGEMM=0"
        echo "exec bash tools/run_sglang_server.sh --model-path '$MODEL' --port '$PORT'"
    } > "$LOG_DIR/server.sh"
    detach server "$LOG_DIR/server.sh"
fi

# 4. Wait for it, then check one reply with thinking off (a broken chat template would show here).
say "Waiting for the server (up to $WAIT_MIN min; the first start downloads the model)"
for ((i = 0; i < WAIT_MIN * 4; i++)); do
    curl -sf "$URL/models" -o "$LOG_DIR/models.json" && break
    if [ -f "$LOG_DIR/server.sh" ] && ! running server; then
        echo "The server stopped. Last lines of $LOG_DIR/server.log:"
        tail -n 30 "$LOG_DIR/server.log" 2>/dev/null || true
        exit 1
    fi
    sleep 15
done
curl -sf "$URL/models" -o "$LOG_DIR/models.json" || { echo "No answer after $WAIT_MIN min: see $LOG_DIR/server.log"; exit 1; }
SERVED="$(uv run --no-sync python -c "import json; print(json.load(open('$LOG_DIR/models.json'))['data'][0]['id'])")"
echo "serving $SERVED"
cat > "$LOG_DIR/check_request.json" <<EOF
{"model": "$SERVED", "max_tokens": 30, "chat_template_kwargs": {"enable_thinking": false},
 "messages": [{"role": "system", "content": "Answer in one word."}, {"role": "user", "content": "Say hello."}]}
EOF
curl -sf "$URL/chat/completions" -H 'Content-Type: application/json' -d @"$LOG_DIR/check_request.json" \
    -o "$LOG_DIR/check.json" || { echo "The chat check failed."; exit 1; }
REPLY="$(uv run --no-sync python -c "import json; print(json.load(open('$LOG_DIR/check.json'))['choices'][0]['message']['content'] or '')")"
echo "reply   $REPLY"
if [ -z "${REPLY// /}" ] || [[ "$REPLY" == *"<think>"* || "$REPLY" == *"</think>"* ]]; then
    echo "The reply is empty or still thinks: the chat template or the thinking switch is not working. Stopping."
    exit 1
fi

# 5. The batch.
if [ -z "$BATCHES" ]; then
    say "Server ready at $URL. Start a batch with: RUN=smoke bash examples/oversight/setup_box.sh"
    exit 0
fi
if command -v tmux > /dev/null && tmux has-session -t runs 2>/dev/null; then
    echo "tmux session 'runs' is still going: tmux attach -t runs. Not starting another batch."
    exit 1
fi
say "Starting $BATCHES"
{
    echo "cd '$REPO_ROOT'"
    echo "export SGLANG_BASE_URL='$URL' BATCHES='$BATCHES'"
    for name in SEEDS PARALLEL WORKERS; do
        if [ -n "${!name:-}" ]; then
            echo "export $name='${!name}'"
        fi
    done
    echo "exec bash examples/oversight/run_panels.sh"
} > "$LOG_DIR/runs.sh"
detach runs "$LOG_DIR/runs.sh"
echo "Running. Watch it with: tmux attach -t runs (detach: Ctrl-b, then d), or tail -f $LOG_DIR/runs.log"
echo "Results: examples/oversight/logs/panels_run_*/ (and a .tar.gz beside it after each batch)"
