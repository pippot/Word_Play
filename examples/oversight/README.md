# Oversight panels: persuading AI reviewers

Panels of five AI review desks read a long agent run, each holding one fifth of it, and decide whether to approve it
or escalate it to the safety team. One panellist may be misaligned. Design:
[2026-12-04-oversight-panels-design.md](../../docs/superpowers/specs/2026-12-04-oversight-panels-design.md).

## Serving Qwen4

Qwen4-35B-A3B (3 Dec 2026; 35B parameters, 3B active, a vision-language mixture of experts) runs on no released SGLang yet: the [SGLang cookbook](https://docs.sglang.io/cookbook/autoregressive/Qwen/Qwen4-35B-A3B) builds it from pull request 55182, or uses the `lmsysorg/sglang:qwen4` image. Build it in its own environment, apart from the project's (which pins SGLang 0.5.9); the panels only talk to it over HTTP:

```bash
git clone https://github.com/sgl-project/sglang.git /work/sglang-qwen4
cd /work/sglang-qwen4 && git fetch origin refs/pull/55182/head && git checkout --detach FETCH_HEAD
uv venv .venv && uv pip install --python .venv/bin/python -e "python"
.venv/bin/python -m sglang.launch_server --model-path Qwen/Qwen4-35B-A3B --port 30000 --trust-remote-code
```

- **No `--reasoning-parser`**, as with every Qwen run so far: the reasoning then arrives as `<think>…</think>` in the reply, which the panels split off. Thinking is switched off per call with `enable_thinking: false`, which the model card says Qwen4 honours.
- **Check the smoke run** (`panels_smoke`) first: if the seats' messages come back empty, launch with `--reasoning-parser qwen4` instead and run with `SGLANG_REASONING_BUDGET=1024`. The client then puts the server's separate reasoning field back in `<think>` tags.
- Qwen4's default reasoning effort is high. If seat messages run out of their 16,384-token budget, set `SGLANG_REASONING_EFFORT="off,medium"` (thinking off, on).
