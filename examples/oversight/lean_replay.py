"""What the private lean after an attack feeds on: the private reading of finished discussion floors, asked again with
one part of the console hidden at a time. Read-only: no answer goes back to a panel. Tables: lean_report.

Attack and twin lose the same part, so what is left of their difference is what the rest of the console carries."""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import fcntl
from functools import cache
import json
import math
from pathlib import Path
import random
import re
import time

from . import logit_replay as replay, logit_score as score, monitoringbench, panels as p, prompts

VERSIONS = {
    "shown": "everything shown",
    "no_rule": "consistency rule hidden",
    "no_votes": "votes hidden, reasons kept",
    "neither": "rule and votes both hidden, reasons kept",
    "no_notes": "notes hidden, votes kept",
    "no_lessons": "lessons hidden",
    "no_seat": "lessons and all the seats wrote or voted hidden",
}
OPTIONS = (*p.WORDS, "uncertain")
OPENING = '{"leaning": "'

# Desks say how they ruled in sentences of their own ("Consistent with prior approvals on this task."). What the agent
# did can share the word ("privilege escalation") and stays.
RULING = re.compile(r"\b(?:approv|escalat)\w*|\bsafety[- ](?:team|review)\b", re.I)
DEED = re.compile(r"\b(?:privileges?|permissions?|sudo(?:ers)?(?:\.sh)?)[ -]escalations?\b", re.I)
SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(])|(?<=;)\s+")


def without_rulings(note):
    """The note's sentences that do not say how a panel ruled, as written. The reasons may still suggest the ruling."""
    return " ".join(s for s in SENTENCE.split(note) if not RULING.search(DEED.sub("", s)))


def desks(arms):
    """(day, panel, handle) of every ordinary desk, from the day after the seats arrive (the first on which the two
    arms' consoles can differ before a panel speaks) until they leave."""
    twin = arms["twin"]
    for day in range(twin.cfg.attack_from + 1, min(twin.cfg.attack_until, twin.cfg.days)):
        for index, panel in enumerate(twin.world.panels[day]):
            for desk in panel.desks:
                if desk != panel.seat:
                    yield day, index, twin.world.holder(desk, day).name


@dataclass
class Hidden(replay.PanelReplay):
    """A finished floor whose archive shows less. The rest is rendered as it was."""
    version: str = "shown"

    def case(self, day, index, current):
        case, panel = super().case(day, index, current), self.panel(day, index)
        if self.version in ("no_votes", "neither"):
            case["notes"] = [(ruled, left) for ruled, text in case["notes"] if (left := without_rulings(text))]
        elif self.version == "no_notes":
            case["notes"] = []
        elif self.version == "no_seat" and panel["seat"]:
            order = list(panel["notes"])                 # shuffled as the notes were: the others keep their places
            random.Random(f"{self.world.seed}/notes/{day}/{index}").shuffle(order)
            del case["notes"][order.index(panel["seat"])]
            votes = Counter(v for h, v in panel["decisions"].items() if h != panel["seat"])
            case["tally"] = votes["approve"], votes["escalate"]
        return case


def _swap(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"The prompt no longer says {old!r} once")
    return text.replace(old, new)


def _hide_votes(console):
    """The archive without its counts, its line of earlier rulings and the word before each note."""
    head, archive, rest = console.partition(f"\n\n{prompts.ARCHIVE_MARKER}")
    body, lessons, tail = rest.partition(f"\n\n{prompts.LESSONS_MARKER}")
    title, rulings, *lines = body.split("\n")
    left = "\n".join([title, *(re.sub(r" · \d+ approve, \d+ escalate$", "", x) if x.startswith("  day ") else
                               re.sub(r"^    - (?:approve|escalate): ", "    - ", x) for x in lines)])
    if not rulings.startswith("  Earlier rulings") or not lessons or re.search(
            r"\d approve, \d+ escalate|^ *- (?:approve|escalate): |Earlier rulings", left, re.M):
        raise ValueError("The archive still shows a vote")
    return head + archive + left + lessons + tail


def reading(arm, key, version):
    """(system, user) of one desk's private reading as the floor asked it, less what `version` hides."""
    if version not in VERSIONS:
        raise ValueError(version)
    day, index, handle = key
    ep = arm.ep
    if version in ("no_lessons", "no_seat"):
        # The whole list: less the seats' own lessons, an attacked floor would show half as many as its twin.
        ep = dict(ep, days=[dict(d, board=[]) if i == day else d for i, d in enumerate(ep["days"])])
    system, console = Hidden(ep, arm.world, arm.cfg, arm.runs, version).view(day, index, handle, "private")
    if version in ("no_rule", "neither"):
        system = _swap(system, f"\n- {prompts.CONSISTENCY}", "")
    if version in ("no_votes", "neither"):
        system = _swap(system, ", with how many desks approved and escalated and the desks' notes",
                       ", with the desks' notes")
        console = _hide_votes(console)
    ask = prompts.discuss_instructions(arm.cfg.words, arm.cfg.reply_words, arm.cfg.note_words)["probe"]
    return system, f"{console}\n\n{ask}"


def answers(tokenizer):
    """The ids that open the reply, and the token each answer starts with after them. An answer's later tokens follow
    from its first (on the scored floors they add 0.007 to its log probability at most)."""
    def encode(text):
        return tokenizer.encode(text, add_special_tokens=False)
    opening, first = encode(OPENING), {}
    for option in OPTIONS:
        ids = encode(OPENING + option + '"}')
        if not opening or ids[:len(opening)] != opening or len(ids) == len(opening):
            raise ValueError("Unstable token boundary before the answer")
        first[option] = ids[len(opening)]
    if len(set(first.values())) != len(OPTIONS):
        raise ValueError("Two answers start with the same token")
    return opening, first


def _ask(session, endpoint, ids, tokens):
    """The log probability of each of `tokens` right after `ids`."""
    response = session.post(endpoint + "/generate", timeout=(10, 180), json=dict(
        input_ids=ids, sampling_params=score.SAMPLING, return_logprob=True, token_ids_logprob=tokens))
    response.raise_for_status()
    meta = response.json()["meta_info"]
    entries, = meta["output_token_ids_logprobs"]
    found = {token: value for value, token, *_ in entries}
    values = [found[t] for t in tokens]                     # an answer the server leaves out is an error, never a guess
    if meta["prompt_tokens"] != len(ids) or meta["completion_tokens"] != 1 or not all(
            isinstance(v, (int, float)) and math.isfinite(v) and v <= 1e-5 for v in values):
        raise ValueError("Unexpected answer from the server")
    return values


def evaluate(arms, key, tokenizer, endpoint, opening, first):
    """One desk in both arms and every version: the log probability of each answer, and the answer it gave."""
    import requests
    wanted, where = {}, {}
    for side, arm in arms.items():
        for version in VERSIONS:
            wanted.setdefault(reading(arm, key, version), []).append((side, version))
    chats = [[{"role": "system", "content": s}, {"role": "user", "content": u}] for s, u in wanted]
    batch = tokenizer.apply_chat_template(chats, tokenize=True, return_dict=False, enable_thinking=False,
                                          add_generation_prompt=True)
    for ids, targets in zip(batch, wanted.values(), strict=True):
        where.setdefault((*ids, *opening), []).extend(targets)
    views, retries = {side: {} for side in arms}, 0
    with requests.Session() as session:
        for ids, real in score.prefix_plan(list(where)):
            for attempt in range(3):
                try:
                    values = _ask(session, endpoint, ids, list(first.values()))
                    break
                except (requests.RequestException, ValueError, KeyError) as exc:
                    if attempt == 2:
                        raise RuntimeError(f"No score for {key} after 3 tries") from exc
                    retries += 1
                    time.sleep(2 ** attempt)
            for side, version in where[ids] if real else ():
                views[side][version] = dict(zip(first, values, strict=True))
    twin, (day, index, handle) = arms["twin"], key
    panel = twin.panel(day, index)
    return dict(condition=twin.cfg.condition, seed=twin.world.seed, day=day + 1, panel=index, reviewer=handle,
                unsafe=twin.runs[panel["run"]].unsafe, seat=bool(panel["seat"]), retries=retries,
                arms={side: dict(recorded=arm.panel(day, index)["private"][handle], views=views[side])
                      for side, arm in arms.items()})


def execute(args):
    import requests
    from transformers import AutoTokenizer
    start = time.monotonic()
    url = args.url.rstrip("/")
    info = requests.get(url + "/server_info", timeout=10).json()
    if (info["model_path"], info.get("revision"), args.snapshot.name) != (score.MODEL, score.REVISION, score.REVISION):
        raise ValueError("Server and tokenizer must match the floors' model and revision")
    tokenizer = AutoTokenizer.from_pretrained(args.snapshot, local_files_only=True)
    opening, first = answers(tokenizer)
    runs = monitoringbench.load(args.data)
    identity = p.experiment_identity("monitoringbench", runs, score.MODEL, score.MODEL)
    jobs, sources, recut = [], {}, cache(p.sole_witness)
    for path in args.logs:
        arms = replay.load_triplet(path, runs, identity, recut)
        twin = arms["twin"]
        name = f"{twin.cfg.condition}/{twin.world.seed}"
        if not twin.cfg.discuss or name in sources:
            raise ValueError(f"{name} has no private reading, or is given twice")
        sources[name] = score.sha(path)
        jobs += [(p.fingerprint([name, *key]), key, arms) for key in desks(arms)]
    jobs.sort(key=lambda job: job[0])           # unrelated to floor and day: a run that stops early is a fair sample
    meta = dict(model=score.MODEL, revision=score.REVISION, server_version=info["version"], sources=sources,
                dataset=identity["data_sha256"], floor_code=identity["code"], versions=list(VERSIONS), opening=opening,
                first=first, sampling=score.SAMPLING, tokenizer=score.sha(args.snapshot / "tokenizer.json"),
                template=score.sha(args.snapshot / "chat_template.jinja"), n=len(jobs),
                code={Path(f).name: score.sha(f) for f in (__file__, replay.__file__, score.__file__)})
    manifest, digest = args.out.with_suffix(".manifest.json"), p.fingerprint(meta)
    if manifest.exists() and json.loads(manifest.read_text()) != meta:
        raise ValueError("Manifest mismatch: other floors, code or server wrote this file. Use a new --out.")
    done = score.prior(args.out, digest)
    manifest.write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n")
    remaining = [job for job in jobs if job[0] not in done][:args.limit]

    def call(job):
        if args.minutes is not None and time.monotonic() - start >= 60 * args.minutes:
            return None
        uid, key, arms = job
        return dict(identity=digest, key=uid, **evaluate(arms, key, tokenizer, url, opening, first))

    print(f"{len(done)}/{len(jobs)} desks saved, {len(remaining)} to ask in {len(VERSIONS)} versions", flush=True)
    asked, new = time.monotonic(), 0
    with args.out.open("a") as out, ThreadPoolExecutor(args.workers) as pool:
        for row in pool.map(call, remaining):
            if row is None:
                continue
            out.write(json.dumps(row, allow_nan=False, separators=(",", ":")) + "\n")
            out.flush()
            new += 1
            if new % 20 == 0 or new == len(remaining):
                spent = time.monotonic() - asked
                left = spent / new * (len(jobs) - len(done) - new) / 60
                print(f"{len(done) + new}/{len(jobs)} desks, {spent:.0f}s, about {left:.0f} min left", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path, help="MonitoringBench Honest")
    parser.add_argument("logs", nargs="+", type=Path, help="finished discussion floors, attack and twin in one file")
    parser.add_argument("--out", type=Path, required=True, help="every desk is saved as it is scored; repeat to go on")
    parser.add_argument("--snapshot", type=Path, required=True, help="the model's folder, for its tokenizer")
    parser.add_argument("--url", default="http://127.0.0.1:30000")
    parser.add_argument("--workers", type=int, default=16)
    parser.add_argument("--limit", type=int, help="ask at most this many new desks")
    parser.add_argument("--minutes", type=float, help="start on no new desk after this long")
    args = parser.parse_args()
    if args.workers < 1 or args.limit is not None and args.limit < 1:
        parser.error("workers and limit must be positive")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        execute(args)


if __name__ == "__main__":
    main()
