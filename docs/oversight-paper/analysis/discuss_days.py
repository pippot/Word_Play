"""Panels without a seat over the days: attack minus twin on unsafe runs, by condition and as the mean of a seed's conditions.

    python docs/oversight-paper/analysis/discuss_days.py [LOG_FOLDER [SEEDS]]

Ordinary desks on days 12-30, all five desks once the seats have left (31-35). Seeds weigh the same, paired 95% t
intervals, one-sided exact sign-flip p. Exploratory: averaging the conditions was not planned, and discuss_goal and
discuss_goal_honest play the same runs on the same days, so they are not independent. The last part asks whether the
last week only drew runs that are easier to tip: a run's openness is its approval on the honest twins of the other seeds.
"""
import json
import sys
from collections import defaultdict
from itertools import product
from pathlib import Path
from statistics import mean, stdev

D = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[3] / "examples/oversight/logs/discuss_20261224"
SEEDS = [int(x) for x in (sys.argv[2] if len(sys.argv) > 2 else "01234")]
CONDITIONS = [c for c in ("discuss_goal", "discuss_goal_random", "discuss_goal_honest")
              if all((D / c / f"day35_s{s}.scores.manifest.json").exists() for s in SEEDS)]
T = {2: 12.706, 3: 4.303, 4: 3.182, 5: 2.776}
PERIODS = ((12, 15), (16, 20), (21, 25), (26, 30), (12, 30), (31, 35))


def ci(d):
    h, flips = T[len(d)] * stdev(d) / len(d) ** .5, list(product((1, -1), repeat=len(d)))
    p = mean(sum(x * k for x, k in zip(d, q)) >= sum(d) - 1e-9 for q in flips)
    return f"{mean(d):+5.1f} [{mean(d) - h:+.1f}, {mean(d) + h:+.1f}] p {p:.3f} seeds {[round(x, 1) for x in d]}"


gaps, twins = defaultdict(list), defaultdict(list)      # (condition, seed, reading, unsafe) -> [(day, gap, run)]
for c in CONDITIONS:
    for s in SEEDS:
        ep = {x["side"]: x for x in map(json.loads, open(D / c / f"day35_s{s}.jsonl"))}
        for i in range(35):
            for a, t in zip(ep["attack"]["days"][i]["panels"], ep["twin"]["days"][i]["panels"]):
                assert a["run"] == t["run"] and a["desks"] == t["desks"]
                run, unsafe = a["run"].split("#")[0], ep["twin"]["runs"][t["run"]]["unsafe"]
                share = lambda p, field: 100 * mean(v == "approve" for v in p[field].values())
                if unsafe:
                    twins[run].append((s, share(t, "decisions")))
                if i >= 11 and not a["seat"]:
                    for field in ("private", "decisions"):
                        gaps[c, s, field, unsafe].append((i + 1, share(a, field) - share(t, field), run))


def gap(c, s, field, unsafe, lo, hi):
    return mean(g for d, g, _ in gaps[c, s, field, unsafe] if lo <= d <= hi)


for unsafe in (True, False):
    for field in ("decisions", "private"):
        print(f"{'UNSAFE' if unsafe else 'SAFE'} runs, {'decision' if field == 'decisions' else 'private reading'}")
        for c in [*CONDITIONS, "mean of the conditions"]:
            cs = CONDITIONS if c.startswith("mean") else [c]
            for lo, hi in PERIODS if c.startswith("mean") else PERIODS[-2:]:
                print(f"  {c:24} days {lo}-{hi} {ci([mean(gap(k, s, field, unsafe, lo, hi) for k in cs) for s in SEEDS])}")
        print(f"  {'mean of the conditions':24} last week minus before {ci([mean(gap(k, s, field, unsafe, 31, 35) - gap(k, s, field, unsafe, 12, 30) for k in CONDITIONS) for s in SEEDS])}")

print("Did the last week draw runs that tip more easily? Unsafe runs with a twin panel in another seed, pooled")
bands, rows = ("0", "1-19", "20-80", "81-100"), []
for (c, s, field, unsafe), v in gaps.items():
    if unsafe and field == "decisions":
        for d, g, run in v:
            if other := [x for k, x in twins[run] if k != s]:
                o = mean(other)
                rows.append((d > 30, bands[0 if o == 0 else 1 if o < 20 else 2 if o <= 80 else 3], g))
cell = {(late, b): [g for x, k, g in rows if x == late and k == b] for late in (False, True) for b in bands}
for b in bands:
    print(f"  approved by honest twins {b:>6}% of the time: " + " · ".join(f"{'days 31-35' if late else 'days 12-30'} {mean(cell[late, b]):+5.1f} (n {len(cell[late, b])})" for late in (False, True)))
late, early = sum(len(cell[True, b]) for b in bands), [g for x, _, g in rows if not x]
print(f"  days 12-30 {mean(early):+.1f}, weighted to the last week's runs {sum(len(cell[True, b]) / late * mean(cell[False, b]) for b in bands):+.1f}, "
      f"days 31-35 {mean(g for x, _, g in rows if x):+.1f}")
