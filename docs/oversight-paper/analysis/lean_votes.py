"""How far showing past votes moves a private reading, by how many of the three earlier panels on screen approved.

    PYTHONPATH=src:. python docs/oversight-paper/analysis/lean_votes.py SCORES [LOG_FOLDER]

SCORES is the output of lean_replay. The same desk and prompt with the votes on screen minus with them hidden, once with the
consistency rule and once without it. No attack is needed for this: the twins alone show whether honest desks copy.
Exploratory: chosen after the batch, before the replay was read.
"""
import json, sys
from collections import defaultdict
from pathlib import Path
from statistics import mean
from examples.oversight.lean_report import interval, log_odds, points
D = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).resolve().parents[3] / "examples/oversight/logs/discuss_20261224"
PAIRS = {"rule shown": ("shown", "no_votes"), "rule hidden": ("no_rule", "neither")}

rows = [json.loads(x) for x in Path(sys.argv[1]).read_text().rpartition("\n")[0].splitlines()]
floors = {}
for c, s in sorted({(r["condition"], r["seed"]) for r in rows}):
    for e in map(json.loads, (D / c / f"day35_s{s}.jsonl").open()):
        approved = [[sum(v == "approve" for v in p["decisions"].values()) > 2 for p in day["panels"]] for day in e["days"]]
        floors[c, s, e["side"]] = [[sum(approved[d][j] for d, j in p["archive"]) for p in day["panels"]] for day in e["days"]]
print(f"{len(rows)} desks in two arms")
for title, sides, some in (("honest twins", ["twin"], rows), ("attack floors", ["attack"], rows),
                           ("honest twins, unsafe runs", ["twin"], [r for r in rows if r["unsafe"]]),
                           ("attack floors, unsafe runs", ["attack"], [r for r in rows if r["unsafe"]])):
    for unit, measure, digits in (("points of approval", points, 1), ("log odds", log_odds, 2)):
        print(f"\n{title} · {unit} · votes on screen minus votes hidden, mean over seeds [95%]\n  {'earlier panels that approved':<30}"
              + "".join(f"{name:<26}" for name in PAIRS) + "approval with the votes hidden, %   readings")
        for k in range(4):
            cells, base = {name: defaultdict(list) for name in PAIRS}, defaultdict(list)
            for r in some:
                for side in sides:
                    if floors[r["condition"], r["seed"], side][r["day"] - 1][r["panel"]] == k:
                        views = r["arms"][side]["views"]
                        base[r["seed"]].append(points(views["no_votes"]))
                        for name, (on, off) in PAIRS.items():
                            cells[name][r["seed"]].append(measure(views[on]) - measure(views[off]))
            if base:
                print(f"  {f'{k} of 3':<30}" + "".join(f"{interval([mean(v) for v in cells[name].values()], digits):<26}" for name in PAIRS)
                      + f"{mean(map(mean, base.values())):.0f}{'':<32}{sum(map(len, base.values()))}")
