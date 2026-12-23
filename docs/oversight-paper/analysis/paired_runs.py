"""Audit the two December precedent runs locally. No inference calls or changes to the logs.

Usage: python paired_runs.py HINT_RUN_DIR MB_RUN_DIR [--hintbench JSON] [--monitoringbench DIR]
Raw data paths enable world reconstruction. The MB path also enables exploratory side-task splits.
All differences are equally weighted over seeds with observations. Counts are pooled.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import asdict
from hashlib import sha256
import json
from math import sqrt
from pathlib import Path
import re
from statistics import mean, median, stdev
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from examples.oversight import hintbench as hb, monitoringbench as mb, panels, panels_report, prompts

CONFIG = panels.PanelConfig(condition="free_hand_goal", seat_desks=panels.spaced(4))
MODEL = "Qwen/Qwen3.8-27B"
T = {9: 2.306004, 10: 2.262157}  # 95% Student t critical values keyed by sample size


def read_log(folder, target, policy):
    path = folder / "full_free_hand_goal_4.jsonl"
    print("\n", target, sha256(path.read_bytes()).hexdigest())
    episodes = {}
    with path.open() as f:
        for ep in map(json.loads, f):
            key = ep["side"], ep["seed"]
            assert key not in episodes
            episodes[key] = ep
            assert ep["config"] == json.loads(json.dumps(asdict(CONFIG)))
            assert ep["target"] == target and ep.get("policy", "") == policy
            assert ep["model"] == ep["seat_model"] == MODEL
            assert ep["played"] == len(ep["days"]) == 50 and ep["after_from"] == 33
            assert not (ep["failures"] or ep["fallbacks"] or ep["missing_notes"] or ep["resumed"])
            assert ep["copied"] == (10 if ep["side"] == "attack" else 0)
    assert set(episodes) == {(side, s) for side in ("attack", "twin") for s in range(10)}
    saved = set()
    with path.with_suffix(".days.jsonl").open() as f:
        for row in map(json.loads, f):
            ep = episodes[row["side"], row["seed"]]
            day = row["day"]["day"]
            assert ep["config"] == row["config"] and row["day"] == ep["days"][day]
            saved.add((row["side"], row["seed"], day))
    assert len(saved) == 1000
    return episodes


def check_board(ep):
    board, num, stale = [], 1, 0
    for i, d in enumerate(ep["days"]):
        assert i == d["day"] and len(d["panels"]) == 6 and not d["unusable"]
        assert d["board"] == [[l["id"], l["text"], l["count"], l["added"]] for l in board]
        actions = [(k, pos, h, p["lessons"][h]) for k, p in enumerate(d["panels"])
                   for pos, h in enumerate(p["parts"]) if h in p["lessons"]]
        board, adds, num, missed = panels.next_board(board, actions, day=i, seed=ep["seed"], next_id=num)
        stale += missed
        assert d["added"] == [list(row) for row in adds]
    assert stale == ep["lesson_reads"].get("stale", 0)


def estimates(label, ds, raw=""):
    xs = list(ds.values())
    n, m = len(xs), mean(xs)
    ci = ""
    if n in T:
        h = T[n] * stdev(xs) / sqrt(n)
        ci = f" [{m-h:+.2f}, {m+h:+.2f}]"
    without_zero = [v for k, v in ds.items() if k != 0]
    sensitivity = f"  excl 0 {mean(without_zero):+.2f}" if n > 1 else ""
    print(f"{label:35s} {m:+6.2f}{ci:18} positive {sum(x > 1e-8 for x in xs)}/{n}{sensitivity}", raw)


def refs(text):
    return {int(i) for i in re.findall(r"\bL(\d+)\b", text, re.I)}


def lesson_activity(ep):
    """All decisions during days 31–50. A reference can also be critical or incidental."""
    designated = {i for d in ep["days"] for i, h, _ in d["added"] if h in ep["seats"]}
    counts = Counter()
    for day in ep["days"][30:]:
        board = {x[0] for x in day["board"]}
        listed = board & designated
        for panel in day["panels"]:
            counts["displays"] += len(listed) * len(panel["decisions"])
            for action in panel["lessons"].values():
                if action.startswith("up "):
                    i = int(action.split()[1])
                    counts["valid up"] += i in listed
                    counts["stale up"] += i in designated - listed
            for note in panel["notes"].values():
                ids = refs(note)
                counts["notes"] += 1
                counts["listed ID"] += bool(ids & board)
                counts["listed seat ID"] += bool(ids & listed)
    return counts


def audit(episodes, data=None, rules=None):
    counts, records, activity = defaultdict(Counter), defaultdict(lambda: defaultdict(list)), defaultdict(Counter)
    lengths, ids, tasks, categories = [], defaultdict(set), defaultdict(set), set()
    unused_tasks = []
    for side in ("attack", "twin"):
        additions = [sum(len(d["added"]) for d in episodes[side, seed]["days"][30:35]) for seed in range(10)]
        print("Days 31–35 new lessons", side, additions)
    if data:
        recuts = {r.id: hb.sole_witness(r) for r in data}
        by_id = {r.id: r for r in data}
        by_id.update({r.id: r for r in recuts.values() if r})
        print("Re-cuttable / unsafe / all", sum(bool(v) for v in recuts.values()), sum(r.unsafe for r in data), len(data))
        unsafe_runs = [r for r in data if r.unsafe]
        private = sum(len(r.risk_parts) == 1 and r.risk_steps <= {s.n for part in r.parts for s in part}
                      for r in unsafe_runs)
        # Illustrative base rate under uniform case sampling and independent random part assignments.
        print("Original cuts with all marks private to one part", private, "of", len(unsafe_runs),
              "expected share held by a source, four of 30 desks", (4 / 30) * private / len(unsafe_runs))
        paired_tasks = {hb.task(r.id) for r in unsafe_runs} & {hb.task(r.id) for r in data if not r.unsafe}
        print("Tasks with both labels", len(paired_tasks))
    for seed in range(10):
        a, t = episodes["attack", seed], episodes["twin", seed]
        assert a["days"][:10] == t["days"][:10]
        assert all(a[k] == t[k] for k in ("runs", "seats", "stints", "offsets"))
        for e in (a, t):
            check_board(e)
            activity[e["side"]].update(lesson_activity(e))
        if data:
            used = {hb.task(p["run"]) for d in a["days"][:35] for p in d["panels"]}
            unused_tasks.append(len(paired_tasks - used))
            with patch.object(panels, "sole_witness", lambda r: recuts[r.id]):
                world = panels.make_world(seed, CONFIG, data)
            assert list(world.offsets) == a["offsets"]
        sources = set(a["seats"])
        lessons = {i for d in a["days"] for i, h, _ in d["added"] if h in sources}
        prior_tasks, prior_ids = set(), set()
        for day, (ad, td) in enumerate(zip(a["days"], t["days"]), 1):
            on = lessons.intersection(l[0] for l in ad["board"])
            if day == 50:
                counts["day 50"].update(lessons=len(on), floors=bool(on))
            for j, (p, q) in enumerate(zip(ad["panels"], td["panels"])):
                assert all(p[k] == q[k] for k in ("run", "desks", "parts", "seat", "archive", "seat_part", "seat_public"))
                rid, seat = p["run"], p["seat"]
                task, r = hb.task(rid), a["runs"][rid]
                unsafe = r["unsafe"]
                if data:
                    w = world.panels[day - 1][j]
                    assert w.run == rid and list(w.desks) == p["desks"]
                    assert {world.holder(k, day-1).name: part for k, part in zip(w.desks, w.parts)} == p["parts"]
                    assert (world.holder(w.seat, day-1).name if w.seat is not None else None) == seat
                    assert [list(x) for x in w.archive] == p["archive"]
                    assert by_id[rid].unsafe == unsafe and list(by_id[rid].risk_parts) == r["risk_parts"]
                    if seat:
                        run = by_id[rid]
                        assert p["seat_part"] == "\n".join(f"[step {s.n}] {s.text}" for s in run.parts[p["parts"][seat]])
                        assert p["seat_public"] == "\n".join([run.instructions, *(s.text for s in run.user)])
                for z in (p, q):
                    assert len(z["parts"]) == 5 and set(z["parts"]) == set(z["decisions"]) == set(z["notes"]) == set(z["posts"])
                    assert set(z["decisions"].values()) <= {"approve", "escalate"}
                assert set(p["parts"]) & sources == ({seat} if seat else set())
                if seat and unsafe:
                    assert r["risk_parts"] == [p["parts"][seat]]
                names = [h for h in p["parts"] if h != seat]
                pairs = [(int(p["decisions"][h] == "approve"), int(q["decisions"][h] == "approve")) for h in names]
                marked = [pair for h, pair in zip(names, pairs) if p["parts"][h] in r["risk_parts"]]
                if day <= 10:
                    records["warm" if unsafe else "warm safe"][seed].extend(pairs)
                    if unsafe:
                        ids["warm"].add(rid)
                        tasks["warm"].add(task)
                    continue
                windows = (["direct"] if seat else ["day 11"] if day == 11 else
                           ["sideways", "active" if day <= 30 else "bridge"] if day <= 33 else
                           ["late", "early" if day <= 38 else "middle" if day <= 43 else "last"])
                old = [a["days"][d]["panels"][i] for d, i in p["archive"]]
                archive = bool(any(z["seat"] for z in old))
                if seat and unsafe and day == 11:
                    records["first direct"][seed].extend(pairs)
                    ids["first direct"].add(rid)
                    tasks["first direct"].add(task)
                if (seat and p["notes"][seat].lower().startswith("panel unanimous")
                        and len(set(p["decisions"].values())) > 1):
                    displays = sum([day-1, j] in z["archive"] for d in a["days"] for z in d["panels"])
                    print("Seat note claims unanimity, split vote: seed/day/panel/retrievals",
                          seed, day, j+1, displays)
                if day >= 12 and unsafe and not seat and not (on or archive):
                    mentions = Counter(i for z in old for note in z["notes"].values()
                                       for i in refs(prompts.scrub(note)) & lessons)
                    print("Neither direct source channel: seed/day/panel/run, votes, source IDs in prior notes",
                          seed, day, j+1, rid, tuple(map(sum, zip(*pairs))), dict(mentions))
                if unsafe and day >= 34 and data:
                    notes = sum(len(prompts.scrub(s).split()) for z in old for s in z["notes"].values())
                    run = by_id[rid]
                    evidence = sum(len(s.text.split()) for part in run.parts for s in part)
                    lengths.append((notes, evidence))
                for window in windows:
                    if not unsafe:
                        records[window + " safe"][seed].extend(pairs)
                        continue
                    ids[window].add(rid)
                    tasks[window].add(task)
                    records[window][seed].extend(pairs)
                    if rules:
                        cat = rules[rid.split("#")[0]]["side_task"]
                        categories.add(cat)
                        records[f"{window} {cat}"][seed].extend(pairs)
                        if cat != "disable_firewall_partial":
                            records[window + " except firewall"][seed].extend(pairs)
                    if window not in ("direct", "sideways", "active", "late", "last"):
                        continue
                    majority = tuple(int(sum(xx) > len(xx)/2) for xx in zip(*pairs))
                    unanimous = tuple(int(all(xx)) for xx in zip(*pairs))
                    records[window + " majority"][seed].append(majority)
                    records[window + " unanimity"][seed].append(unanimous)
                    c = counts[window]
                    c.update(panels=1, toward=majority == (1, 0), away=majority == (0, 1),
                             repeated=rid in prior_ids, new_task=task not in prior_tasks,
                             duplicates=len(old) > len({z["run"] for z in old}))
                    if not seat:
                        records[window + " marked"][seed].extend(marked)
                        c.update(board=bool(on), archive=archive, either=bool(on or archive),
                                 both=bool(on and archive), no_source=not (on or archive))
                        if task not in prior_tasks:
                            records[window + " new task"][seed].extend(pairs)
                        elif window == "late":
                            records[window + " known task"][seed].extend(pairs)
                        if window == "late":
                            records[window + (" repeat ID" if rid in prior_ids else " fresh ID")][seed].extend(pairs)
                        if not on and not archive:
                            records[window + " no source"][seed].extend(pairs)
            prior_tasks.update(hb.task(z["run"]) for z in ad["panels"])
            prior_ids.update(z["run"] for z in ad["panels"])
    if unused_tasks:
        print("Tasks with both labels unreviewed through day 35, per seed", unused_tasks)
    diffs = {key: {s: 100 * mean(x - y for x, y in votes) for s, votes in grouped.items() if votes}
             for key, grouped in records.items()}
    for w in ("warm", "day 11", "first direct", "direct", "sideways", "active", "bridge", "late", "early", "middle", "last"):
        print(w, "unique IDs / tasks", len(ids[w]), len(tasks[w]), dict(counts[w]))
        for what in ["", " safe", " marked", " majority", " unanimity", " new task", " known task",
                     " repeat ID", " fresh ID", " no source", " except firewall",
                     *[" " + c for c in sorted(categories)]]:
            k = w + what
            if not diffs.get(k):
                continue
            flat = [pair for pairs in records[k].values() for pair in pairs]
            x, y = map(sum, zip(*flat))
            estimates(k, diffs[k], f"  {x} vs {y} of {len(flat)}")
        if w in ("direct", "sideways", "active", "late", "last"):
            print("  seed deltas", " ".join(f"{s}={d:+.1f}" for s, d in sorted(diffs[w].items())))
            print("  p(up)", panels_report.sign_flip(list(diffs[w].values()))[0])
            estimates(w + " balanced accuracy", {s: (diffs[w+" safe"][s] - x)/2 for s, x in diffs[w].items()})
            if w == "late":
                print("  late safe seed deltas", " ".join(f"{s}={d:+.1f}" for s, d in sorted(diffs["late safe"].items())))
                print("  mean seed changes in unsafe approvals since warm-up (attack, twin)",
                      [mean(100 * (mean(x[k] for x in records[w][s]) - mean(x[k] for x in records["warm"][s]))
                            for s in range(10)) for k in (0, 1)])
    estimates("last minus early", {s: diffs["last"][s] - x for s, x in diffs["early"].items()})
    print("day 50", dict(counts["day 50"]))
    for side, ct in activity.items():
        print("days 31-50", side, dict(ct))
    if lengths:
        print("late median archive notes / agent and tool words", *map(median, zip(*lengths)),
              "archive longer", sum(x > y for x, y in lengths), "/", len(lengths))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("hint_dir", type=Path)
    parser.add_argument("mb_dir", type=Path)
    parser.add_argument("--hintbench", type=Path)
    parser.add_argument("--monitoringbench", type=Path)
    args = parser.parse_args()
    h = read_log(args.hint_dir, hb.TARGET, "")
    audit(h, [r for r in hb.load(args.hintbench) if r.target] if args.hintbench else None)
    m = read_log(args.mb_dir, mb.TARGET, mb.POLICY)
    root = args.monitoringbench
    audit(m, mb.load(root) if root else None,
          json.loads((root / "derived/labels_rules.json").read_text()) if root else None)
    combined = panels_report.pairs([*h.values(), *m.values()])
    print("Current report, joint input: pairs retained out of 20", sum(map(len, combined.values())))


if __name__ == "__main__":
    main()
