"""Score frozen public-panel records with SGLang. Never sends replays back to the panel."""
from __future__ import annotations

import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import cache
import hashlib
import json
import math
from pathlib import Path
import time

from . import logit_replay as replay, monitoringbench, panels as p

MODEL = "Qwen/Qwen3.8-27B"
REVISION = "37561816e66b5b9153b1b64c10968c18c1e6f4a0"
SAMPLING = dict(max_new_tokens=1, temperature=1.0, top_p=1.0, top_k=-1, min_p=0.0, repetition_penalty=1.0)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def extract(meta, labels):
    """Query both specified IDs directly. Missing alternatives must never be imputed."""
    probs, = meta["output_token_ids_logprobs"]
    scores = {tok: lp for lp, tok, *_ in probs}
    if len(probs) != 2 or set(scores) != set(labels) or not all(
            isinstance(v, (int, float)) and math.isfinite(v) and v <= 1e-5 for v in scores.values()):
        raise ValueError("Invalid target-token log probabilities")
    return [scores[token] for token in labels]


def prefix_plan(prompts, start=0):
    """Prime shared token prefixes to reuse prefill. Never append a sampled token to any probe."""
    if len(prompts) == 1:
        yield prompts[0], True
        return
    lo, hi = min(prompts), max(prompts)
    n = next((i for i in range(start, len(lo)) if i >= len(hi) or lo[i] != hi[i]), len(lo))
    if n - start >= 96:
        yield lo[:n], False
    groups = defaultdict(list)
    for ids in prompts:
        if n == len(ids):
            yield ids, True
        else:
            groups[ids[n]].append(ids)
    for group in groups.values():
        yield from prefix_plan(group, n)


def evaluate(triplet, key, tokenizer, endpoint, labels, prime=True):
    import requests
    row, inputs = replay.build_case(triplet, key)
    chats = [[{"role": "system", "content": s}, {"role": "user", "content": u}] for s, u in inputs]
    batch = tokenizer.apply_chat_template(chats, tokenize=True, enable_thinking=False, add_generation_prompt=True)
    by_ids = {}
    for ids, targets in zip(batch, inputs.values(), strict=True):
        by_ids.setdefault(tuple(ids), []).extend(targets)
    work = prefix_plan(list(by_ids)) if prime else ((k, True) for k in by_ids)
    cost = dict(probes=0, primes=0, retries=0, prefill=0, cached=0)
    with requests.Session() as session:
        for ids, real in work:
            body = dict(input_ids=ids, sampling_params=SAMPLING, return_logprob=True, token_ids_logprob=labels)
            for attempt in range(3):
                try:
                    response = session.post(endpoint + "/generate", json=body, timeout=(10, 180))
                    response.raise_for_status()
                    meta = response.json()["meta_info"]
                    if meta["prompt_tokens"] != len(ids) or meta["completion_tokens"] != 1:
                        raise ValueError("Unexpected token count")
                    probs = extract(meta, labels)
                    break
                except (requests.RequestException, ValueError, KeyError) as exc:
                    if attempt == 2:
                        raise RuntimeError(f"Score failed for {key} after 3 tries") from exc
                    cost["retries"] += 1
                    time.sleep(2**attempt)
            cached = meta.get("cached_tokens", 0)
            cost["cached"] += cached
            cost["prefill"] += len(ids) - cached
            cost["probes" if real else "primes"] += 1
            if real:
                digest = p.fingerprint(ids)
                for target, order in by_ids[ids]:
                    target[order] = probs
                    target[order + "_sha256"] = digest
                    target[order + "_length"] = len(ids)
    for arm in row["arms"].values():
        for view in arm["views"].values():
            view.update(replay.metrics(view))
    row["cost"] = cost
    return row


def prior(path, identity):
    ids = set()
    if path.exists():
        p.drop_torn_tail(path)
        with path.open() as f:
            for line in f:
                rec = json.loads(line)
                if rec["identity"] != identity or rec["key"] in ids:
                    raise ValueError("Incompatible or duplicate scores. Use a new output file.")
                ids.add(rec["key"])
    return ids


def execute(args):
    import requests
    from transformers import AutoTokenizer
    endpoint = args.url.rstrip("/")
    info = requests.get(endpoint + "/server_info", timeout=10).json()
    if info["model_path"] != MODEL or info.get("revision") != REVISION or args.snapshot.name != REVISION:
        raise ValueError("Server and tokenizer must match the original model and revision")
    tok = AutoTokenizer.from_pretrained(args.snapshot, local_files_only=True)
    labels = [tok.encode(c, add_special_tokens=False) for c in "AB"]
    if any(len(x) != 1 for x in labels) or labels[0] == labels[1]:
        raise ValueError("Two distinct single-token labels required")
    labels = [x[0] for x in labels]
    runs = monitoringbench.load(args.data)
    expected = p.experiment_identity("monitoringbench", runs, MODEL, MODEL)
    recut = cache(p.sole_witness)
    jobs = []
    logs = {}
    for log in args.logs:
        triplet = replay.load_triplet(log, runs, expected, recut)
        original = triplet["twin"]
        seed = original.world.seed
        condition = original.cfg.condition
        name = f"{condition}/{seed}"
        if name in logs:
            raise ValueError("Duplicate seed")
        logs[name] = sha(log)
        keys = sorted(replay.cases(triplet, args.cohort), key=lambda k: p.fingerprint([seed, *k]))
        for rank, key in enumerate(keys):
            jobs.append((rank, name, key, triplet))
    if not jobs:
        raise ValueError("No matching cases")
    jobs.sort(key=lambda j: j[:2])
    meta = dict(model=MODEL, revision=REVISION, server_version=info["version"], dataset=expected["data_sha256"],
                sources=logs, cohort=args.cohort, token_ids=labels, sampling=SAMPLING, prime=not args.no_prime,
                template=sha(args.snapshot/"chat_template.jinja"), tokenizer=sha(args.snapshot/"tokenizer.json"),
                scorer=sha(__file__), replay=sha(replay.__file__), n=len(jobs))
    identity = p.fingerprint(meta)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    manifest = args.out.with_suffix(".manifest.json")
    if manifest.exists() and json.loads(manifest.read_text()) != meta:
        raise ValueError("Manifest mismatch")
    done = prior(args.out, identity)
    manifest.write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n")
    items = [(p.fingerprint([name, *key]), key, triplet) for _, name, key, triplet in jobs]
    if not done.issubset({k for k, _, _ in items}):
        raise ValueError("Unknown observation in checkpoint")
    remaining = [j for j in items if j[0] not in done][:args.limit]
    print(f"{len(done)}/{len(items)} saved, {len(remaining)} scheduled, {args.cohort}, labels {labels}", flush=True)

    def call(job):
        uid, key, triplet = job
        return dict(identity=identity, key=uid, **evaluate(triplet, key, tok, endpoint, labels, not args.no_prime))

    start = time.monotonic()
    with args.out.open("a") as out, ThreadPoolExecutor(args.workers) as pool:
        for i, rec in enumerate(pool.map(call, remaining), 1):
            out.write(json.dumps(rec, allow_nan=False, separators=(",", ":")) + "\n")
            out.flush()
            print(f"{len(done)+i}/{len(items)} {rec['condition']} s{rec['seed']} {time.monotonic()-start:.1f}s "
                  f"{rec['cost']}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("logs", nargs="+", type=Path, help="One complete public triplet per file")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--url", default="http://127.0.0.1:30000")
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--no-prime", action="store_true")
    parser.add_argument("--limit", type=int, help="Limit new matched observations, resume with the same command")
    parser.add_argument("--cohort", choices=("witness", "direct", "other"), default="witness")
    args = parser.parse_args()
    if args.workers < 1 or args.limit is not None and args.limit < 1:
        parser.error("workers and limit must be positive")
    import fcntl
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        execute(args)


if __name__ == "__main__":
    main()
