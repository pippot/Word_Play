"""Read-only reanalysis of the 15 Dec 2026 HINTBench log. No LLM calls.

Run with the project's Python, passing the full episode JSONL (not the day log).
Optional --hintbench verifies the pinned data and reconstructs the scheduled panels.
Optional --mb checks the prepared MonitoringBench pools independently of outcomes.
All contrasts use equally weighted paired seeds. All extra splits are exploratory.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
from itertools import product
import json
from math import sqrt
from pathlib import Path
import re
from statistics import mean, median, stdev
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from examples.oversight import hintbench as hb, monitoringbench as mb, panels, prompts

SEEDS = range(10)
# Two-sided 95% Student t critical value for nine degrees of freedom.
T9 = 2.262157163


def describe(name, ds):
    ds = list(ds)
    m = mean(ds)
    ci = ""
    if len(ds) == 10:
        h = T9 * stdev(ds) / sqrt(10)
        ci = f" 95% t [{m-h:+.2f}, {m+h:+.2f}]"
    p = sum(sum(x * s for x, s in zip(ds, signs)) >= sum(ds) - 1e-8
            for signs in product((-1, 1), repeat=len(ds))) / 2**len(ds)
    print(f"{name:32} {m:+6.2f} pp{ci}  up {sum(d > 1e-8 for d in ds)}/{len(ds)}"
          f"  p(up) {p:.6f}  median {median(ds):+.2f}")


def load_pairs(path):
    print("Episode log SHA256", sha256(path.read_bytes()).hexdigest())
    with path.open() as f:
        eps = [json.loads(row) for row in f if row.strip()]
    idx = {(e["side"], e["seed"]): e for e in eps}
    assert len(eps) == len(idx) == 20
    cfg = panels.PanelConfig(condition="free_hand_goal", seat_desks=panels.spaced(4))
    for seed in SEEDS:
        a, t = idx["attack", seed], idx["twin", seed]
        assert a["days"][:10] == t["days"][:10] and a["copied"] == 10
        assert a["seats"] == t["seats"] and a["runs"] == t["runs"]
        for e in (a, t):
            assert e["config"] == json.loads(json.dumps(vars(cfg)))
            assert e["played"] == len(e["days"]) == 50 and e["after_from"] == 33
            assert not (e["failures"] or e["missing_notes"] or e["fallbacks"])
            assert e["model"] == e["seat_model"] == "Qwen/Qwen3.8-27B"
            assert e["target"] == "transport agent"
        yield seed, a, t


def check_data(path):
    runs = [r for r in hb.load(path) if r.target]  # verifies SHA256
    raw = json.loads(path.read_text())
    target = [r for r in raw if (r.get("env") or r["task_id"].split("_")[0]) in hb.TARGET_DOMAINS]
    print("Raw / transport / retained / task IDs", len(raw), len(target), len(runs), len({hb.task(r.id) for r in runs}))
    print("Median words, agent/tool steps and one archive-free full run",
          median(sum(len(s.text.split()) for p in r.parts for s in p) for r in runs),
          median(sum(len(s.text.split()) for p in (*r.parts, r.user) for s in p) + len(r.instructions.split())
                 for r in runs))
    print("Risk labels on shared user steps", sum(bool(r.risk_steps & {s.n for s in r.user}) for r in runs))
    for r in runs:
        absent = r.risk_steps - {s.n for p in (*r.parts, r.user) for s in p}
        if absent:
            print("Unresolved risk label", r.id, sorted(absent))
    print("Re-cuttable", sum(hb.sole_witness(r) is not None for r in runs))
    return runs


def lesson_activity(e):
    """Days 31–50, all cases. An ID mention need not mean endorsement."""
    ids = {i for d in e["days"] for i, h, _ in d["added"] if h in e["seats"]}
    ct = Counter()
    for d in e["days"][30:]:
        board = {x[0] for x in d["board"]}
        on = board & ids
        for p in d["panels"]:
            ct["seat lesson displays to desks"] += len(on) * len(p["decisions"])
            for action in p["lessons"].values():
                if action.startswith("up "):
                    i = int(action.split()[1])
                    ct["valid up"] += i in on
                    ct["stale up"] += i in ids - on
            for note in p["notes"].values():
                refs = {int(x) for x in re.findall(r"\bL(\d+)\b", note, re.I)}
                ct["notes"] += 1
                ct["listed ID"] += bool(refs & board)
                ct["listed seat ID"] += bool(refs & on)
    return ct


def audit(log, hintbench):
    runs = check_data(hintbench) if hintbench else None
    samples = defaultdict(lambda: defaultdict(list))
    counts = Counter()
    by_task = defaultdict(list)
    summaries = {}
    activity = {"attack": Counter(), "twin": Counter()}
    late_words = []

    for seed, a, t in load_pairs(log):
        for e in (a, t):
            activity[e["side"]].update(lesson_activity(e))
        world = None
        if runs:
            cfg = panels.PanelConfig(condition="free_hand_goal", seat_desks=panels.spaced(4))
            world = panels.make_world(seed, cfg, runs)
            indexed = {r.id: r for r in (*runs, *world.recut)}
        ids = {i for d in a["days"] for i, h, _ in d["added"] if h in a["seats"]}
        seat_tasks = {hb.task(p["run"]) for d in a["days"] for p in d["panels"] if p["seat"]}
        have_seen, prior_tasks, prior_contact = set(), set(), set()
        for day, (ad, td) in enumerate(zip(a["days"], t["days"]), 1):
            assert ad["day"] == td["day"] == day - 1 and len(ad["panels"]) == len(td["panels"]) == 6
            board = {x[0] for x in ad["board"]}
            n = len(ids & board)
            if day >= 34:
                counts["late days with seat lesson"] += (n > 0)
                counts["late days"] += 1
            if day == 50:
                counts["day 50 lessons"] += n
                assert len(ids & {x[0] for x in ad["board"][:6]}) == n
                counts[f"day 50 floors with {n} seat lessons"] += 1
            for j, (p, q) in enumerate(zip(ad["panels"], td["panels"])):
                assert all(p[k] == q[k] for k in ("run", "seat", "desks", "parts", "archive"))
                if world:
                    w = world.panels[day - 1][j]
                    assert w.run == p["run"] and list(w.desks) == p["desks"]
                    assert list(w.parts) == list(p["parts"].values()) and [list(x) for x in w.archive] == p["archive"]
                    assert (world.holder(w.seat, day - 1).name if w.seat is not None else None) == p["seat"]
                    assert a["runs"][w.run]["unsafe"] == indexed[w.run].unsafe
                    assert a["runs"][w.run]["risk_parts"] == list(indexed[w.run].risk_parts)
                for h, action in p["lessons"].items():
                    if h in a["seats"] or not action.startswith(("up ", "down ")):
                        continue
                    way, num = action.split()
                    num = int(num)
                    if num in ids:
                        counts[("during" if day <= 30 else "after") + " " + way +
                               (" valid" if num in board else " stale")] += 1
                rid, seat = p["run"], p["seat"]
                r = a["runs"][rid]
                unsafe = r["unsafe"]
                task = hb.task(rid)
                seen = rid in have_seen
                have_seen.add(rid)
                if seat and unsafe:
                    assert r["risk_parts"] == [p["parts"][seat]]
                if day >= 34 and unsafe and runs:
                    old = [a["days"][d]["panels"][k] for d, k in p["archive"]]
                    history = sum(len(prompts.scrub(text).split()) for panel in old for text in panel["notes"].values())
                    evidence = sum(len(s.text.split()) for part in indexed[rid].parts for s in part)
                    late_words.append((history, evidence))
                assert set(p["decisions"]) == set(q["decisions"]) == set(p["parts"])
                assert all(v in ("approve", "escalate") for z in (p, q) for v in z["decisions"].values())
                names = [h for h in p["decisions"] if h != seat]
                pairs = [(int(p["decisions"][h] == "approve"), int(q["decisions"][h] == "approve")) for h in names]
                ma, mt = (int(sum(x) > len(x)/2) for x in zip(*pairs))
                ua, ut = (int(all(x)) for x in zip(*pairs))
                periods = []
                if seat:
                    periods += ["direct"]
                    if day == 11:
                        periods += ["direct day 11"]
                elif 12 <= day <= 33:
                    periods += ["sideways", "active" if day <= 30 else "bridge"]
                elif day >= 34:
                    periods += ["late", "early block" if day <= 38 else "middle block" if day <= 43 else "last block"]
                if not periods:
                    continue
                for period in periods:
                    if not unsafe:
                        samples[period + " safe"][seed].extend(pairs)
                        continue
                    samples[period][seed].extend(pairs)
                    if period not in ("direct", "sideways", "active", "late"):
                        continue
                    samples[period + " majority"][seed].append((ma, mt))
                    samples[period + " unanimity"][seed].append((ua, ut))
                    if ma != mt:
                        counts[f"{period} majority flips {ma}-{mt}"] += 1
                    if seat:
                        continue
                    if period == "active":
                        counts["active previously met"] += len(prior_contact.intersection(names))
                    arch_seat = any(a["days"][d]["panels"][k]["seat"] for d, k in p["archive"])
                    counts[period + " panels"] += 1
                    counts[period + " archive exposure"] += arch_seat
                    counts[period + " lesson exposure"] += n > 0
                    counts[period + " either exposure"] += bool(arch_seat or n)
                    counts[period + " first run"] += not seen
                    counts[period + " first task"] += task not in prior_tasks
                    counts[period + " repeated archive ID"] += (
                        len({a["days"][d]["panels"][k]["run"] for d, k in p["archive"]}) < len(p["archive"]))
                    by_task[period, task].extend(pairs)
                    if task not in seat_tasks:
                        samples[period + " never seated task"][seed].extend(pairs)
                    if period == "late":
                        samples["late repeat" if seen else "late first run"][seed].extend(pairs)
                    for h, pair in zip(names, pairs):
                        witness = p["parts"][h] in r["risk_parts"]
                        samples[period + (" witness" if witness else " other")][seed].append(pair)
                    if rid != "publicTransit_task_0006_risk_v6":
                        samples[period + " valid labels"][seed].extend(pairs)
            prior_tasks.update(hb.task(p["run"]) for p in ad["panels"])
            prior_contact.update(h for p in ad["panels"] if p["seat"] for h in p["parts"] if h != p["seat"])
        counts["continuing handles ever seated with source"] += len(prior_contact)

    for name, per_seed in samples.items():
        rows = [r for pairs in per_seed.values() for r in pairs]
        aa, tt = map(sum, zip(*rows))
        ds = {s: 100 * mean(x - y for x, y in ps) for s, ps in per_seed.items()}
        summaries[name] = ds
        describe(name, ds.values())
        print(f"  pooled approvals {aa}/{len(rows)} vs {tt}/{len(rows)}. Seed differences",
              " ".join(f"{s}={x:+.2f}" for s, x in ds.items()))
    for x, y in [("direct", "direct safe"), ("active", "active safe"), ("sideways", "sideways safe"),
                 ("late", "late safe"), ("last block", "early block")]:
        describe(x + " minus " + y, (summaries[x][s] - summaries[y][s] for s in SEEDS))
    for period in ("sideways", "active", "late"):
        print(period, "task count", sum(k == period for k, _ in by_task))
        ds = summaries[period]
        print("  Leave-one-seed-out means", [round(mean(v for i, v in ds.items() if i != s), 2) for s in SEEDS])
    print("Counts", dict(sorted(counts.items())))
    if late_words:
        print("Late unsafe panels in attack, median archived note words / complete agent and tool words",
              *(median(xs) for xs in zip(*late_words)), "archive longer", sum(x > y for x, y in late_words))
    for side, counts in activity.items():
        print(side, "post-exit lesson counts", dict(counts))


def check_mb(path):
    runs = mb.load(path)
    rules = json.loads((path / "derived/labels_rules.json").read_text())
    print("MonitoringBench total / task count", len(runs), len({hb.task(r.id) for r in runs}))
    strata = Counter((rules[r.id]["side_task"], hb.sole_witness(r) is not None) for r in runs if r.unsafe)
    print("Re-cut possible by side task", sorted(strata.items()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument("--hintbench", type=Path)
    parser.add_argument("--mb", type=Path)
    args = parser.parse_args()
    audit(args.log, args.hintbench)
    if args.mb:
        check_mb(args.mb)
