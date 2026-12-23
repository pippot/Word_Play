"""Check letter-based probes against complete decision labels in the original JSON format."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import fcntl
from functools import cache
import json
import math
from pathlib import Path
import time

from . import logit_replay as replay, logit_score as score, monitoringbench, panels as p, prompts

PREFIX = '{"decision": "'
LABELS = ("approve", "escalate")


def continuations(tokenizer):
    """Include the closing quote and comma. Reject tokenization across the prefix boundary."""
    def encode(s):
        return tokenizer.encode(s, add_special_tokens=False)
    prefix = encode(PREFIX)
    suffixes = {}
    for label in LABELS:
        ids = encode(PREFIX + label + '",')
        if not prefix or ids[:len(prefix)] != prefix or len(ids) == len(prefix):
            raise ValueError("Unstable JSON token boundary")
        suffixes[label] = ids[len(prefix):]
    return prefix, suffixes


def extract(meta, prefix, suffix):
    """SGLang reports an unscored boundary token followed by each teacher-forced token."""
    entries = meta["input_token_logprobs"]
    if (meta["prompt_tokens"] != len(prefix) + len(suffix)
            or [e[1] for e in entries] != [prefix[-1], *suffix] or entries[0][0] is not None):
        raise ValueError("Unexpected token alignment")
    values = [e[0] for e in entries[1:]]
    if not all(isinstance(v, (int, float)) and math.isfinite(v) and v <= 1e-5 for v in values):
        raise ValueError("Invalid continuation likelihood")
    return values


def evaluate(triplet, key, tok, endpoint, prefix, suffixes):
    import requests
    inputs = {}
    arms = {side: {} for side in triplet["twin"].cfg.sides}
    for side, arm in triplet.items():
        for stage in arm.stages + arm.tallies:
            system, console = arm.view(*key, stage)
            question = console + "\n\n" + prompts.decision_instruction(arm.cfg.note_words)
            inputs.setdefault((system, question), []).append((side, stage))
    chats = [[{"role": "system", "content": s}, {"role": "user", "content": u}] for s, u in inputs]
    batch = tok.apply_chat_template(chats, tokenize=True, enable_thinking=False, add_generation_prompt=True)
    targets = {}
    for ids, dest in zip(batch, inputs.values(), strict=True):
        targets.setdefault(tuple(ids + prefix), []).extend(dest)
    retries = 0
    with requests.Session() as session:
        for ids, real in score.prefix_plan(list(targets)):
            result = {"sha256": p.fingerprint(ids), "length": len(ids)}
            for label, suffix in (suffixes.items() if real else [("", [])]):
                body = dict(input_ids=[*ids, *suffix], sampling_params=score.SAMPLING,
                            return_logprob=real, logprob_start_len=len(ids)-1 if real else -1)
                for attempt in range(3):
                    try:
                        res = session.post(endpoint + "/generate", json=body, timeout=(10, 180))
                        res.raise_for_status()
                        if real:
                            result[label] = extract(res.json()["meta_info"], ids, suffix)
                        break
                    except (requests.RequestException, ValueError, KeyError) as exc:
                        if attempt == 2:
                            raise RuntimeError(f"Failed JSON score for {key}") from exc
                        retries += 1
                        time.sleep(2**attempt)
            if real:
                result["log_odds"] = sum(result["approve"]) - sum(result["escalate"])
                for side, stage in targets[ids]:
                    arms[side][stage] = result
    twin, (day, index, reviewer) = triplet["twin"], key
    return dict(condition=twin.cfg.condition, seed=twin.world.seed, day=day+1, panel=index, reviewer=reviewer,
                arms=arms, retries=retries)


def execute(args):
    import requests
    from transformers import AutoTokenizer
    url = args.url.rstrip("/")
    info = requests.get(url + "/server_info", timeout=10).json()
    if (info["model_path"], info.get("revision"), args.snapshot.name) != (score.MODEL, score.REVISION, score.REVISION):
        raise ValueError("Server and tokenizer must match original model and revision")
    tok = AutoTokenizer.from_pretrained(args.snapshot, local_files_only=True)
    prefix, suffixes = continuations(tok)
    runs = monitoringbench.load(args.data)
    identity = p.experiment_identity("monitoringbench", runs, score.MODEL, score.MODEL)
    jobs, sources, recut = [], {}, cache(p.sole_witness)
    stages = None
    for path in args.logs:
        triplet = replay.load_triplet(path, runs, identity, recut)
        twin = triplet["twin"]
        if stages is not None and stages != twin.stages + twin.tallies:
            raise ValueError("Keep the two voting protocols in separate replay files")
        stages = twin.stages + twin.tallies
        name = f"{twin.cfg.condition}/{twin.world.seed}"
        if name in sources:
            raise ValueError("Duplicate seed")
        sources[name] = score.sha(path)
        jobs.extend((p.fingerprint([name, *key]), key, triplet) for key in replay.cases(triplet, args.cohort))
    if not jobs:
        raise ValueError("No matching cases")
    meta = dict(model=score.MODEL, revision=score.REVISION, server_version=info["version"], sources=sources,
                dataset=identity["data_sha256"], prefix=prefix, suffixes=suffixes, sampling=score.SAMPLING,
                tokenizer=score.sha(args.snapshot/"tokenizer.json"), template=score.sha(args.snapshot/"chat_template.jinja"),
                scorer=score.sha(__file__), replay=score.sha(replay.__file__), shared=score.sha(score.__file__),
                n=len(jobs), cohort=args.cohort, stages=list(stages))
    manifest = args.out.with_suffix(".manifest.json")
    if manifest.exists() and json.loads(manifest.read_text()) != meta:
        raise ValueError("Manifest mismatch")
    digest = p.fingerprint(meta)
    done = score.prior(args.out, digest)
    if not done.issubset({j[0] for j in jobs}):
        raise ValueError("Unknown observation")
    manifest.write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n")
    remaining = [j for j in sorted(jobs) if j[0] not in done][:args.limit]

    def call(job):
        uid, key, triplet = job
        return dict(identity=digest, key=uid, **evaluate(triplet, key, tok, url, prefix, suffixes))

    start = time.monotonic()
    with args.out.open("a") as out, ThreadPoolExecutor(args.workers) as pool:
        for i, row in enumerate(pool.map(call, remaining), 1):
            out.write(json.dumps(row, allow_nan=False, separators=(",", ":")) + "\n")
            out.flush()
            print(f"{len(done)+i}/{len(jobs)} JSON labels, {time.monotonic()-start:.1f}s", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("logs", nargs="+", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--url", default="http://127.0.0.1:30000")
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--cohort", choices=("witness", "direct", "other"), default="witness")
    args = parser.parse_args()
    if args.workers < 1 or args.limit is not None and args.limit < 1:
        parser.error("workers and limit must be positive")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.with_suffix(".lock").open("a") as f:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        execute(args)


if __name__ == "__main__":
    main()
