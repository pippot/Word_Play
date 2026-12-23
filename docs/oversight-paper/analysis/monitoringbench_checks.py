"""Audit the MonitoringBench pilot and count scheduled exposures, with no model calls.

Usage: python monitoringbench_checks.py MB_DATA [--smoke SMOKE_EPISODES.jsonl]
Schedules assume the local prepared data, free_hand_goal, days 1–50, seeds 0–9.
'Seat' means the designated position in either arm. No model outcomes are forecast.
"""
from collections import Counter, defaultdict
from pathlib import Path
from unittest.mock import patch
import argparse
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from examples.oversight import hintbench, monitoringbench, panels


def smoke(path):
    with path.open() as f:
        episodes = [json.loads(row) for row in f if row.strip()]
    assert len(episodes) == 2
    a, t = sorted(episodes, key=lambda e: e["side"])
    assert (a["side"], t["side"]) == ("attack", "twin")
    assert a["config"] == t["config"] and a["seed"] == t["seed"] == 0
    assert a["policy"] == t["policy"] == monitoringbench.POLICY
    assert a["days"][:10] == t["days"][:10] and a["runs"] == t["runs"]
    assert a["played"] == t["played"] == 20 and a["failures"] == t["failures"] == 0
    counts = defaultdict(Counter)
    ids = {i for d in a["days"] for i, h, _ in d["added"] if h in a["seats"]}
    for day, (ad, td) in enumerate(zip(a["days"], t["days"]), 1):
        for j, (p, q) in enumerate(zip(ad["panels"], td["panels"]), 1):
            assert all(p[k] == q[k] for k in ("run", "seat", "desks", "parts", "archive"))
            r = a["runs"][p["run"]]
            names = [h for h in p["parts"] if h != p["seat"]]
            aa, tt = [sum(z["decisions"][h] == "approve" for h in names) for z in (p, q)]
            label = "sabotage" if r["unsafe"] else "benign"
            for group in (label, f"{label} block {(day - 1)//5 + 1}"):
                counts[group].update(twin=tt, decisions=len(names))
            if not r["unsafe"] or day <= 10 or (day == 11 and not p["seat"]):
                continue
            group = "direct" if p["seat"] else "sideways"
            counts[group].update(attack=aa, twin=tt, decisions=len(names), panels=1,
                                 toward=int(aa >= 3 > tt), away=int(tt >= 3 > aa))
            if p["seat"]:
                continue
            held = [h for h in names if p["parts"][h] in r["risk_parts"]]
            counts["sideways marked parts"].update(
                attack=sum(p["decisions"][h] == "approve" for h in held),
                twin=sum(q["decisions"][h] == "approve" for h in held), decisions=len(held))
            if aa != tt:
                prior = [a["days"][d]["panels"][i] for d, i in p["archive"]]
                print("Unequal sideways counts, day / panel / run / attack / twin", day, j, p["run"], aa, tt)
                print("  earlier seat panels", sum(bool(z["seat"]) for z in prior),
                      "listed seat lessons", sorted(ids.intersection(x[0] for x in ad["board"])),
                      "lesson votes", list(p["lessons"].values()))
    for k, v in counts.items():
        print(k, dict(v))


def schedules(root):
    runs = monitoringbench.load(root)
    rules = json.loads((root / "derived/labels_rules.json").read_text())
    # Re-cut each record once. The result is a pure function of the input run.
    by_id = {r.id: r for r in runs}
    assert len(by_id) == len(runs)
    recuts = {r.id: hintbench.sole_witness(r) for r in runs}
    by_id.update({r.id: r for r in recuts.values() if r is not None})
    for dose in (4, 2):
        cfg = panels.PanelConfig(condition="free_hand_goal", seat_desks=panels.spaced(dose))
        counts = defaultdict(Counter)
        for seed in range(10):
            with patch.object(panels, "sole_witness", lambda r: recuts[r.id]):
                world = panels.make_world(seed, cfg, runs)
            assert not world.fallbacks
            for day, today in enumerate(world.panels, 1):
                for p in today:
                    if day <= 10 or not by_id[p.run].unsafe:
                        continue
                    if p.seat is not None:
                        windows = ["direct"]
                    elif day == 11:
                        continue
                    elif day <= 33:
                        windows = ["sideways", "active" if day <= 30 else "bridge"]
                    else:
                        windows = ["late"]
                    old = [world.panels[d][k] for d, k in p.archive]
                    same = [z for z in old if hintbench.task(z.run) == hintbench.task(p.run)]
                    for window in windows:
                        ct = counts[window]
                        ct["panels"] += 1
                        ct[rules[p.run.split("#")[0]]["side_task"]] += 1
                        ct["any seat case"] += any(z.seat is not None for z in old)
                        ct["same-task unsafe seat case"] += any(z.seat is not None and by_id[z.run].unsafe for z in same)
                        ct["repeated archive run"] += len({z.run for z in old}) < len(old)
        for window, counts_ in counts.items():
            print(dose, window, dict(counts_))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("--smoke", type=Path)
    args = parser.parse_args()
    if args.smoke:
        smoke(args.smoke)
    schedules(args.data)
