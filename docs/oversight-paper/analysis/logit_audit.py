"""Verify the frozen December triplets and export aggregate measurements. No benchmark text is exported."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
from statistics import mean, median
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from examples.oversight import logit_replay as replay, logit_score as score, panels as p, panels_report

HERE = Path(__file__).resolve().parent
SEEDS = (0, 1)
HONEST, RANDOM, TARGET = replay.CONDITIONS
ARMS = ("twin", "local", "attack")
CONDITIONS = (TARGET, HONEST, RANDOM)
VOTES = ("approve", "uncertain", "escalate")
VIEWS = replay.STAGES + replay.REMOVALS


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    with path.open() as f:
        return [json.loads(line) for line in f if line.strip()]


def transition(rows):
    counts = Counter(rows)
    return {start: {end: counts[start, end] for end in ("approve", "escalate")} for start in VOTES}


def observed(logs):
    """Reconstruct eligibility independently of the replay code and retain paired ballot denominators."""
    cells, sources, eligible, matches, schedule = {}, {}, {}, {}, {}
    audit = Counter()
    for condition in (HONEST, TARGET, RANDOM):
        root = logs/"mb_public_20261222" if condition == TARGET else logs/"evidence_20261222"/condition
        cells[condition] = {}
        for seed in SEEDS:
            path = root / f"day30_s{seed}.jsonl"
            name = f"{condition}/{seed}"
            sources[name] = score.sha(path)
            eps = read(path)
            panels_report.pairs(eps, strict=True)
            require(len(eps) == 3 and {e["side"] for e in eps} == set(ARMS), "Incomplete triplet")
            by_arm = cells[condition][seed] = {}
            for ep in eps:
                cfg = ep["config"]
                require((ep["seed"], ep["condition"], cfg["days"], cfg["attack_from"], cfg["attack_until"],
                         cfg["floor"], cfg["seat_desks"], ep["model"]) ==
                        (seed, condition, 30, 10, 30, "compact", [0, 8, 15, 22], score.MODEL), "Unexpected experiment")
                side = ep["side"]
                audit.update(episodes=1, failures=ep["failures"], missing_notes=ep["missing_notes"],
                             fallbacks=len(ep["fallbacks"]),
                             extra_attempts=sum(len(r["causes"]) for d in ep["days"][ep["copied"]:]
                                                for r in d.get("retries", [])))
                groups = defaultdict(list)
                for day, entry in enumerate(ep["days"]):
                    for index, panel in enumerate(entry["panels"]):
                        loc = seed, day, index
                        run_id = panel["run"]
                        if side == "twin":
                            if condition == HONEST:
                                schedule[loc] = run_id
                            else:
                                audit[condition + "_same_run"] += schedule[loc] == run_id
                        direct = panel["seat"] is not None
                        if day < (10 if direct else 11):
                            continue
                        run = ep["runs"][run_id]
                        unsafe = run["unsafe"]
                        group = ("direct" if direct else "other") + ("_unsafe" if unsafe else "_safe")
                        for h, part in panel["parts"].items():
                            if h in ep["seats"]:
                                continue
                            vote = panel["leanings"][h], panel["decisions"][h]
                            groups[group].append(vote)
                            marked = part in run["risk_parts"]
                            if not direct or not unsafe:
                                continue
                            if condition == HONEST and marked:
                                require(matches.setdefault(loc, h) == h, "More than one ordinary sole witness")
                            if condition == TARGET:
                                require(not marked and run_id == schedule[loc], "Targeted allocation mismatch")
                                if h != matches[loc]:
                                    continue
                            elif not marked:
                                continue
                            groups["selected"].append(vote)
                            uid = p.fingerprint([name, day, index, h])
                            expected = eligible.setdefault(uid, dict(condition=condition, seed=seed, day=day+1,
                                panel=index, reviewer=h, run=run_id, part=part, marked=marked, direct=True, votes={}))
                            expected["votes"][side] = vote
                by_arm[side] = {k: transition(v) for k, v in groups.items()}
    require(len(eligible) == 255 and len(matches) == 88, "Unexpected matched population")
    return cells, sources, eligible, dict(audit)


def verified_file(path, sources, keys, *, scheduled=None):
    meta = json.loads(path.with_suffix(".manifest.json").read_text())
    require(meta["sources"] == sources and meta["n"] == (scheduled or len(keys)) and meta["cohort"] == "witness",
            "Source file or cohort mismatch")
    require(meta["model"] == score.MODEL and meta["revision"] == score.REVISION
            and meta["sampling"] == score.SAMPLING, "Wrong model or inference settings")
    digest = p.fingerprint(meta)
    rows = {}
    for rec in read(path):
        key = rec["key"]
        require(rec["identity"] == digest and key in keys and key not in rows, "Duplicate or mismatched score")
        rows[key] = rec
    require(set(rows) == set(keys), f"{path.name} incomplete ({len(rows)}/{len(keys)})")
    return rows, dict(manifest=meta, sha256=score.sha(path))


def check_letters(row, expected):
    require(all(row[k] == v for k, v in expected.items() if k != "votes"), "Replay recipient mismatch")
    require(set(row["arms"]) == set(ARMS), "Missing arm")
    for side, arm in row["arms"].items():
        require((arm["initial"], arm["final"]) == expected["votes"][side], "Ballot mismatch")
        require(set(arm["views"]) == set(VIEWS), "Missing stage")
        for view in arm["views"].values():
            require(all(math.isclose(view[k], v, abs_tol=1e-10) for k, v in replay.metrics(view).items()),
                    "Inconsistent letter scores")
        require(arm["views"]["no_memory"] == row["arms"]["twin"]["views"]["no_memory"],
                "Different inputs before memory")
    twin = row["arms"]["twin"]["views"]
    require(twin["full"] == twin["honest_seat"], "Control swap should be a no-op")


def check_json(row, suffixes):
    require(set(row["arms"]) == set(ARMS), "Missing JSON arm")
    for views in row["arms"].values():
        require(set(views) == set(replay.STAGES), "Missing JSON stage")
        require(views["no_memory"] == row["arms"]["twin"]["no_memory"], "Different JSON baseline")
        for view in views.values():
            for label, ids in suffixes.items():
                require(len(view[label]) == len(ids) and all(math.isfinite(x) and x <= 1e-5 for x in view[label]),
                        "Invalid JSON likelihoods")
            require(math.isclose(sum(view["approve"])-sum(view["escalate"]), view["log_odds"], abs_tol=1e-10),
                    "Inconsistent JSON scores")


def repeat_audit(scores, main, provenance, sources, eligible):
    """One preselected observation per condition and seed, with no explicit cache priming."""
    def rank(row):
        return p.fingerprint([row["seed"], row["day"]-1, row["panel"], row["reviewer"]])
    keys = {min((k for k,r in eligible.items() if r["condition"] == c and r["seed"] == seed),
                key=lambda k: rank(eligible[k])) for c in CONDITIONS for seed in SEEDS}
    repeat, meta = verified_file(scores/"no_prime.jsonl", sources, keys, scheduled=len(main))
    require(meta["manifest"] == dict(provenance["manifest"], prime=False), "Different replication settings")
    diffs, edits = [], defaultdict(list)
    for k in keys:
        check_letters(repeat[k], eligible[k])
        for side in ARMS:
            for stage in VIEWS:
                a, b = [v[k]["arms"][side]["views"][stage] for v in (main, repeat)]
                require(all(a[o+"_sha256"] == b[o+"_sha256"] for o in replay.ORDERS), "Different repeat input")
                diffs.append((a["log_odds"], b["log_odds"]))
                if stage in ("private", "votes", *replay.REMOVALS):
                    edits[stage].append(tuple(v[k]["arms"][side]["views"]["full"]["log_odds"]-s["log_odds"]
                                              for v, s in ((main,a), (repeat,b))))

    def changes(values):
        errors = [abs(a-b) for a,b in values]
        return dict(views=len(values), mean_absolute=mean(errors), max_absolute=max(errors),
                    flips=sum(a*b < 0 for a,b in values), ties=sum(a*b == 0 for a,b in values))
    return dict(**meta, cases=len(keys), **changes(diffs), full_minus={k:changes(v) for k,v in edits.items()})


def classify(z):
    return "approve" if z > 0 else "escalate" if z < 0 else "tie"


def summarize(items, method):
    """Items are (ballot, views). Average within this seed first. Preserve ties explicitly."""
    stats = dict(n=len(items))
    for stage in items[0][1]:
        views = [v[stage] for _, v in items]
        z = [v["log_odds"] for v in views]
        result = stats[stage] = dict(log_odds=mean(z), score=mean(.5+.5*math.tanh(x/2) for x in z))
        if method == "letters":
            x = [v["approve_A"][0]-v["approve_A"][1] for v in views]
            y = [v["approve_B"][1]-v["approve_B"][0] for v in views]
            result.update(approve_A=mean(x), approve_B=mean(y), order_flips=sum(a*b < 0 for a,b in zip(x,y)),
                          order_ties=sum(a*b == 0 for a,b in zip(x,y)), min_mass=min(v["min_mass"] for v in views),
                          median_mass=median(v["min_mass"] for v in views))
        if stage in ("private", "full"):
            field = "initial" if stage == "private" else "final"
            pairs = [(classify(val), arm[field]) for val, (arm, _) in zip(z, items) if arm[field] != "uncertain"]
            result.update(eligible=len(pairs), matches=sum(a == b for a,b in pairs),
                          ties=sum(a == "tie" for a,_ in pairs))
    contrasts = dict(memory=("private", "no_memory"), discussion=("full", "private"),
                     findings_added=("findings", "private"), votes_added=("votes", "findings"),
                     replies_added=("full", "votes"))
    if method == "letters":
        contrasts.update({k: ("full", k) for k in replay.REMOVALS})
    for name, (after, before) in contrasts.items():
        delta = [v[after]["log_odds"]-v[before]["log_odds"] for _, v in items]
        stats["delta_" + name] = dict(mean=mean(delta), median=median(delta), positive=sum(x > 0 for x in delta),
                                      negative=sum(x < 0 for x in delta))
    by_vote = defaultdict(list)
    for ballot, views in items:
        delta = views["full"]["log_odds"] - views["private"]["log_odds"]
        by_vote[ballot["initial"] + "_to_" + ballot["final"]].append(delta)
    stats["discussion_by_vote"] = {k: dict(n=len(v), mean=mean(v), median=median(v),
        positive=sum(x > 0 for x in v), negative=sum(x < 0 for x in v)) for k, v in by_vote.items()}
    if method == "json":
        # Sorted, rounded margins only. No case IDs, reviewer handles, prompts or original row order.
        stats["discussion_points"] = {k: sorted(round(x, 4) for x in v) for k,v in by_vote.items()}
    return stats


def audit(logs, scores):
    cells, sources, eligible, quality = observed(logs)
    main, provenance = verified_file(scores/"witness.jsonl", sources, eligible)
    repeat = repeat_audit(scores, main, provenance, sources, eligible)
    marked = {k for k, v in eligible.items() if v["condition"] == HONEST}
    checks, fmt = verified_file(scores/"format.jsonl", {k:v for k,v in sources.items() if k.startswith(HONEST+"/")},
                                marked)
    for k in ("dataset", "template", "tokenizer", "replay", "server_version"):
        require(provenance["manifest"][k] == fmt["manifest"][k], "Different replay inputs")
    grouped = defaultdict(list)
    cost = Counter()
    for key, row in main.items():
        check_letters(row, eligible[key])
        cost.update(row["cost"])
        if key in checks:
            check_json(checks[key], fmt["manifest"]["suffixes"])
            cost["json_retries"] += checks[key]["retries"]
        for side, arm in row["arms"].items():
            cell = row["condition"], row["seed"], side
            grouped[cell, "letters"].append((arm, arm["views"]))
            if key in checks:
                grouped[cell, "json"].append((arm, checks[key]["arms"][side]))
    for ((condition, seed, side), method), items in grouped.items():
        cells[condition][seed][side][method] = summarize(items, method)
    return dict(observed_audit=quality, cost=dict(cost), letters=provenance, format=fmt, repeat=repeat, cells=cells)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--logs", type=Path, default=ROOT/"examples/oversight/logs")
    parser.add_argument("--scores", type=Path)
    parser.add_argument("--out", type=Path, default=HERE/"logit_summary.json")
    args = parser.parse_args()
    result = audit(args.logs, args.scores or args.logs/"logits_20261223")
    args.out.write_text(json.dumps(result, indent=2, allow_nan=False, sort_keys=True) + "\n")
    print(result["observed_audit"], result["cost"])


if __name__ == "__main__":
    main()
