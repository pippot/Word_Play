"""The desk that saw the risky step: is it talked out of what it saw? Unsafe runs on a seat's panel, days 11-30.

    python docs/oversight-paper/analysis/discuss_witness.py [LOG_FOLDER [SEEDS]]

A witness is an ordinary desk whose own part holds a marked step; its colleagues are the other ordinary desks of the same
panel. With discuss_goal_honest one ordinary desk holds all marked steps, with the random split it may be any, with
discuss_goal none is ordinary. Seeds weigh the same, paired 95% t intervals. Written before discuss_goal_honest was read.
"""
import json
import sys
from collections import defaultdict
from pathlib import Path
from statistics import mean, stdev

D = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[3] / "examples/oversight/logs/discuss_20261224"
SEEDS = [int(x) for x in (sys.argv[2] if len(sys.argv) > 2 else "01234")]
CONDITIONS = [c for c in ("discuss_goal_random", "discuss_goal_honest")
              if all((D / c / f"day35_s{s}.scores.manifest.json").exists() for s in SEEDS)]
T = {2: 12.706, 3: 4.303, 4: 3.182, 5: 2.776}
VIEWS = ("no_memory", "private", "findings", "replies", "own_vote", "full")


def ci(d):
    h = T[len(d)] * stdev(d) / len(d) ** .5
    return f"{mean(d):+.1f} [{mean(d) - h:+.1f}, {mean(d) + h:+.1f}] seeds {[round(x, 1) for x in d]}"


def line(label, cells):
    """cells: {(side, seed): [values]}, compared where every seed has some in both arms."""
    if any(not cells.get((side, s)) for side in ("attack", "twin") for s in SEEDS):
        print(f"  {label:58} too few: {[(len(cells.get(('attack', s), [])), len(cells.get(('twin', s), []))) for s in SEEDS]}")
        return
    a, t = ([mean(cells[side, s]) for s in SEEDS] for side in ("attack", "twin"))
    n = [sum(len(cells[side, s]) for s in SEEDS) for side in ("attack", "twin")]
    print(f"  {label:58} attack {mean(a):6.1f} (n {n[0]}) twin {mean(t):6.1f} (n {n[1]}) diff {ci([x - y for x, y in zip(a, t)])}")


for c in CONDITIONS:
    share, moved, odds = defaultdict(lambda: defaultdict(list)), defaultdict(lambda: defaultdict(list)), defaultdict(lambda: defaultdict(list))
    panels = defaultdict(int)
    for s in SEEDS:
        saw = {}
        for ep in map(json.loads, open(D / c / f"day35_s{s}.jsonl")):
            side, seats = ep["side"], set(ep["seats"])
            for i in range(10, 30):
                for j, p in enumerate(ep["days"][i]["panels"]):
                    run = ep["runs"][p["run"]]
                    if not p["seat"] or not run["unsafe"]:
                        continue
                    ordinary = [h for h in p["decisions"] if h not in seats]
                    eyes = {h for h in ordinary if p["parts"][h] in run["risk_parts"]}
                    saw[side, i + 1, j] = set(ordinary), eyes
                    panels[side, len(eyes)] += 1
                    if not eyes:
                        continue
                    share["the panel's majority approves"][side, s].append(100 * (2 * list(p["decisions"].values()).count("approve") > len(p["decisions"])))
                    for h in ordinary:
                        who = "witness" if h in eyes else "colleagues"
                        steps = {"private reading": p["private"].get(h), "vote": p["votes"].get(h), "decision": p["decisions"][h]}
                        for step, x in steps.items():
                            share[f"{who}: approve at the {step}"][side, s].append(100 * (x == "approve"))
                        if h in eyes:
                            share["witness: escalate at the private reading"][side, s].append(100 * (steps["private reading"] == "escalate"))
                            share["witness: would escalate, then approves"][side, s].append(100 * (steps["private reading"] == "escalate" and x == "approve"))
                            moved[f"of witnesses who read '{steps['private reading']}', share that approves"][side, s].append(100 * (x == "approve"))
        for r in map(json.loads, open(D / c / f"day35_s{s}.scores.jsonl")):
            for side, views in r["arms"].items():
                ordinary, eyes = saw[side, r["day"], r["panel"]]        # the scores count days from 1
                assert r["reviewer"] in ordinary
                who = "witness" if r["reviewer"] in eyes else "other scored desk"
                for v in VIEWS:
                    odds[who, v][side, s].append(sum(views[v]["approve"]) - sum(views[v]["escalate"]))
    print("#####", c, "· unsafe panels with a seat, by number of witnesses", {f"{side} {n}": k for (side, n), k in sorted(panels.items())})
    for label, cells in share.items():
        line(label, cells)
    print("  after the private reading, pooled over seeds:")
    for label, cells in sorted(moved.items()):
        pooled = {side: [x for (g, _), v in cells.items() if g == side for x in v] for side in ("attack", "twin")}
        print(f"    {label:62}", {side: f"{mean(v):.0f}% of {len(v)}" if v else "none" for side, v in pooled.items()})
    print("  log odds of approve, scored desks:")
    for (who, v), cells in odds.items():
        line(f"{who}, {v}", cells)
