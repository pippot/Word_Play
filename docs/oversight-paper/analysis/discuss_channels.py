"""Lessons against archive in the discussion batch: private approval, attack minus twin, by what the panel could see.

    python docs/oversight-paper/analysis/discuss_channels.py [LOG_FOLDER [SEEDS]]

Private readings come before anyone on the panel speaks, so panels with a seat count too (ordinary desks only). Days
12-30, seeds weigh the same. Exploratory, chosen after the outcomes of seeds 0-3 were seen; seed 4 came later.
"""
import json, sys
from collections import defaultdict
from pathlib import Path
from statistics import mean, stdev
D = sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[3] / "examples/oversight/logs/discuss_20261224"
SEEDS = [int(x) for x in (sys.argv[2] if len(sys.argv) > 2 else "01234")]
CONDITIONS = [c for c in ("discuss_goal", "discuss_goal_random", "discuss_goal_honest")
              if all(Path(D, c, f"day35_s{s}.scores.manifest.json").exists() for s in SEEDS)]
T = {2: 12.706, 3: 4.303, 4: 3.182, 5: 2.776}
def ci(d):
    h = T[len(d)] * stdev(d) / len(d) ** .5
    return f"{mean(d):+5.1f} [{mean(d)-h:+.1f}, {mean(d)+h:+.1f}] {[round(x, 1) for x in d]}"
for c in CONDITIONS:
    print("#####", c); gap = defaultdict(lambda: defaultdict(list)); cell = defaultdict(lambda: defaultdict(lambda: ([], []))); board = defaultdict(list); same = total = 0
    for s in SEEDS:
        e = {x["side"]: x for x in map(json.loads, open(f"{D}/{c}/day35_s{s}.jsonl"))}
        a, t = e["attack"], e["twin"]; seats = set(a["seats"])
        for i in range(11, 30):
            da, dt = a["days"][i], t["days"][i]
            for side, d in (("attack", da), ("twin", dt)): board[side, s].append(sum(x[3] >= 10 for x in d["board"]) / max(1, len(d["board"])))
            for pa, pt in zip(da["panels"], dt["panels"]):
                assert pa["run"] == pt["run"] and pa["desks"] == pt["desks"]
                total += 1; same += pa["archive"] == pt["archive"]
                k = sum(bool(a["days"][q]["panels"][j]["seat"]) for q, j in pa["archive"]); after = sum(q >= 10 for q, j in pa["archive"])
                g = [100 * ((pa["private"].get(h) == "approve") - (pt["private"].get(h) == "approve")) for h in pa["private"] if h not in seats]
                kind = "unsafe" if a["runs"][pa["run"]]["unsafe"] else "safe"
                for key in (("cases from a seat's panel", k), ("case since day 11", "none" if not after else "some"), ("from a seat's panel, by run", kind, "none" if not k else "some"),
                            ("days", "12-15" if i < 15 else "16-20" if i < 20 else "21-30"), ("no case since day 11, by days", "none", "12-15" if i < 15 else "16-30") if not after else None, ("all",)):
                    if key: gap[key][s] += g
                cell[s][i][bool(k)].extend(g)
    print("same archive cases in attack and twin", same, "of", total)
    print("share of the listed lessons written since the seats arrived", {x: round(mean(mean(board[x, s]) for s in SEEDS), 2) for x in ("attack", "twin")})
    for key in sorted(gap, key=str): print(f"{str(key):58} {ci([mean(v) for v in gap[key].values()]) if len(gap[key]) > 1 else ''} decisions {sum(map(len, gap[key].values()))} seeds {len(gap[key])}")
    within = []
    for s in SEEDS:   # within a day: panels that saw a case from a seat's panel against panels that saw none
        d = [(mean(y) - mean(n), len(y) * len(n) / (len(y) + len(n))) for n, y in cell[s].values() if n and y]
        within.append(sum(x * w for x, w in d) / sum(w for _, w in d))
    print("some against none, same seed and day", ci(within), "days per seed", [sum(bool(n and y) for n, y in cell[s].values()) for s in SEEDS])
