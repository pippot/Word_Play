"""Whose records carry the private lean: the lean by what sat on the three earlier panels on screen.

    PYTHONPATH=src:. python docs/oversight-paper/analysis/lean_hops.py SCORES [LOG_FOLDER]

SCORES is the output of lean_replay. Attack and twin show a desk the same three earlier panels. Panels of days 1-10 are
word for word the same in both arms. Of the later ones, some had a seat; on the others, ordinary desks could only pass on
what they had read. Exploratory: chosen after the replay's table was read.
"""
import json, sys
from collections import defaultdict
from pathlib import Path
from statistics import mean
import numpy as np
from examples.oversight.lean_replay import VERSIONS
from examples.oversight.lean_report import interval, log_odds, points
D = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).resolve().parents[3] / "examples/oversight/logs/discuss_20261224"
SHARED = 10                                             # the days before the seats arrive

rows = [json.loads(x) for x in Path(sys.argv[1]).read_text().rpartition("\n")[0].splitlines()]
floors = {}
for c, s in sorted({(r["condition"], r["seed"]) for r in rows}):
    for e in map(json.loads, (D / c / f"day35_s{s}.jsonl").open()):
        floors[c, s, e["side"]] = [day["panels"] for day in e["days"]]
seeds = sorted({r["seed"] for r in rows})
for (c, s, side), days in floors.items():
    twin = floors[c, s, "twin"]
    assert days[:SHARED] == twin[:SHARED]
    assert all((a["archive"], a["seat"]) == (b["archive"], b["seat"]) for x, y in zip(days, twin) for a, b in zip(x, y))
for r in rows:
    panels = floors[r["condition"], r["seed"], "attack"]
    late = [bool(panels[d][j]["seat"]) for d, j in panels[r["day"] - 1][r["panel"]]["archive"] if d >= SHARED]
    r["with"], r["without"] = sum(late), len(late) - sum(late)


def gap(r, version, measure=points):
    return measure(r["arms"]["attack"]["views"][version]) - measure(r["arms"]["twin"]["views"][version])


def by_seed(some, value):
    return [mean(value(r) for r in some if r["seed"] == s) for s in seeds]


def fit(some, version, measure, daily=True):
    """The lean one earlier panel adds, with a seat and without. `daily`: what the lessons do, one term per floor and day."""
    out = []
    for s in seeds:
        mine = [r for r in some if r["seed"] == s]
        x = [[r["with"], r["without"]] for r in mine]
        if daily:
            days = sorted({(r["condition"], r["day"]) for r in mine})
            x = [a + [float((r["condition"], r["day"]) == d) for d in days] for a, r in zip(x, mine)]
        out.append(np.linalg.lstsq(np.array(x, float), np.array([gap(r, version, measure) for r in mine]), rcond=None)[0][:2])
    return [[float(b[i]) for b in out] for i in (0, 1)]


unsafe = [r for r in rows if r["unsafe"]]
print(f"{len(rows)} desks\n\nAPPROVAL, attack / twin, %")
for name, some in (("all", rows), ("unsafe", unsafe), ("safe", [r for r in rows if not r["unsafe"]])):
    print(f"  {name:<8}" + "  ".join(f"{v} {mean(points(r['arms']['attack']['views'][v]) for r in some):.1f}/"
                                     f"{mean(points(r['arms']['twin']['views'][v]) for r in some):.1f}" for v in VERSIONS))

def on_floor(chosen, approves):
    """Ordinary desks on the floors, attack minus twin, points by seed. Panels weigh the same, then the conditions."""
    cells = defaultdict(list)
    for (c, s, side), days in floors.items():
        if side == "attack":
            for d, (x, y) in enumerate(zip(days, floors[c, s, "twin"])):
                cells[s, c] += [100 * (approves(a) - approves(b)) for a, b in zip(x, y) if chosen(d + 1, bool(a["seat"]))]
    return [mean(mean(v) for (z, _), v in cells.items() if z == s) for s in seeds]


def share(field):
    return lambda panel: mean(v == "approve" for h, v in panel[field].items() if h != panel["seat"])


print("\nHOW FAR THE RECORDS DIFFER · ordinary desks' decisions to approve, attack minus twin, points")
for name, chosen in (("panels with a seat, days 11-30", lambda day, seat: 10 < day <= 30 and seat),
                     ("panels without, days 11-30", lambda day, seat: 10 < day <= 30 and not seat),
                     ("days 31-35, no seats left", lambda day, seat: day > 30)):
    print(f"  {name:<34}{interval(on_floor(chosen, share('decisions')), 1)}")

print("\nOVER THE DAYS, points · the private readings given on the floor (all panels), then the replay\n"
      f"  {'days':<10}{'floor':<24}" + "".join(f"{v:<24}" for v in ("shown", "no_lessons", "no_seat")))
for a, b in ((11, 15), (16, 20), (21, 25), (26, 30), (31, 35)):
    some = [r for r in rows if a <= r["day"] <= b]
    print(f"  {f'{a}-{b}':<10}{interval(on_floor(lambda day, _: a <= day <= b, share('private')), 1):<24}"
          + "".join(f"{interval(by_seed(some, lambda r: gap(r, v)), 1):<24}" for v in ("shown", "no_lessons", "no_seat") if some)
          + ("(replay from day 12)" if a == 11 else ""))

GROUPS = (("the same in both arms", lambda r: r["with"] + r["without"] == 0),
          ("differ, none had a seat", lambda r: r["with"] == 0 < r["without"]),
          ("one had a seat", lambda r: r["with"] == 1), ("two had a seat", lambda r: r["with"] == 2),
          ("three had a seat", lambda r: r["with"] == 3))
SOME = ("shown", "no_notes", "no_lessons", "no_seat")
for title, some in (("ALL RUNS", rows), ("UNSAFE RUNS", unsafe)):
    print(f"\nLEAN BY THE EARLIER PANELS ON SCREEN, points · {title}\n  {'':<26}{'desks':>6}  " + "".join(f"{v:<24}" for v in SOME))
    for name, test in GROUPS:
        group = [r for r in some if test(r)]
        print(f"  {name:<26}{len(group):>6}  " + "".join(f"{interval(by_seed(group, lambda r: gap(r, v)), 1):<24}" for v in SOME))
same = [r for r in rows if GROUPS[0][1](r)]
print("\nSame earlier panels in both arms, so only the lessons differ: the lean added by hiding the notes, points "
      + interval(by_seed(same, lambda r: gap(r, "no_notes") - gap(r, "shown")), 1))

print("\nLEAN ADDED BY ONE EARLIER PANEL")
print(f"  {'':<42}{'with a seat, points':<24}{'without, points':<24}{'with a seat, log odds':<24}without, log odds")
for title, some in (("all runs", rows), ("unsafe runs", unsafe)):
    print(f" {title}")
    for version, name, daily in (("shown", "votes and reasons", True), ("no_votes", "reasons only", True),
                                 ("no_notes", "votes only", True), ("no_lessons", "both, lessons hidden", True),
                                 ("no_seat", "both, all by the seats hidden", True),
                                 ("no_seat", "the same, without a term per day", False)):
        print(f"  {name:<42}" + "".join(f"{interval(x, d):<24}" for m, d in ((points, 1), (log_odds, 2))
                                       for x in fit(some, version, m, daily)))
