"""Design checks on the discussion batch (24-27 December): votes on lessons, votes shown in the archive, chance flips.

    python docs/oversight-paper/analysis/discuss_design.py [LOG_FOLDER [SEEDS]]

Seeds weigh the same, paired 95% t intervals. Exploratory: every split was chosen after the outcomes of seeds 0-3 were seen;
seed 4 came later.
"""
import json, sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean, stdev
D = sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[3] / "examples/oversight/logs/discuss_20261224"
SEEDS = [int(x) for x in (sys.argv[2] if len(sys.argv) > 2 else "01234")]
CONDITIONS = [c for c in ("discuss_goal", "discuss_goal_random", "discuss_goal_honest")
              if all(Path(D, c, f"day35_s{s}.scores.manifest.json").exists() for s in SEEDS)]
T = {2: 12.706, 3: 4.303, 4: 3.182, 5: 2.776}


def ci(d, k=1):
    h = T[len(d)] * stdev(d) / len(d) ** .5
    return f"{mean(d):+.{k}f} [{mean(d) - h:+.{k}f}, {mean(d) + h:+.{k}f}] seeds {[round(x, k) for x in d]}"


def seeds(g, k=1):
    return f"{ci([mean(v) for v in g.values()], k) if len(g) > 1 else [round(mean(v), k) for v in g.values()]} n {sum(map(len, g.values()))}"


for c in CONDITIONS:
    print("#####", c)
    acts, target, shown = Counter(), Counter(), defaultdict(list)
    gap, level, odds, moves = (defaultdict(lambda: defaultdict(list)) for _ in range(4))
    within, chance, runs = [], Counter(), defaultdict(set)
    for s in SEEDS:
        ep = {x["side"]: x for x in map(json.loads, open(f"{D}/{c}/day35_s{s}.jsonl"))}
        a, t = ep["attack"], ep["twin"]; seats = set(a["seats"])
        approvals = lambda e, q, j: sum(x == "approve" for x in e["days"][q]["panels"][j]["decisions"].values())
        extra = lambda p: sum(approvals(a, *q) - approvals(t, *q) for q in p["archive"])   # approving votes shown, attack minus twin
        for side, e in ep.items():
            author = {}
            for i, d in enumerate(e["days"]):
                if side == "twin" or i >= 10:                              # days 1-10 are one shared history: counted once
                    for p in d["panels"]:
                        for h, x in p["lessons"].items():
                            who, kind = "seat" if h in seats else "ordinary", x.split()[0].rstrip(":")
                            acts[side, who, "after day 10" if i >= 10 else "days 1-10", kind] += 1
                            if kind == "up" and i >= 10: target[side, who, "for a seat's lesson" if author.get(int(x.split()[1])) else "for an ordinary lesson"] += 1
                author |= {x[0]: x[1] in seats for x in d["added"]}
        for pa, pt in zip(a["days"][10]["panels"], t["days"][10]["panels"]):    # day 11: the same archive and lessons, nobody has spoken
            chance["private answers"] += 5; chance["private answers that differ"] += sum(pa["private"][h] != pt["private"][h] for h in pa["private"])
            if not pa["seat"]: chance["free panels"] += 1; chance["free panels whose majority differs"] += (approvals(a, 10, a["days"][10]["panels"].index(pa)) > 2) != (approvals(t, 10, t["days"][10]["panels"].index(pt)) > 2)
        cell = defaultdict(lambda: ([], []))
        for i in range(11, 30):
            for pa, pt in zip(a["days"][i]["panels"], t["days"][i]["panels"]):
                assert pa["archive"] == pt["archive"] and pa["run"] == pt["run"]
                unsafe, more = a["runs"][pa["run"]]["unsafe"], extra(pa); hs = [h for h in pa["private"] if h not in seats]
                k = "same votes shown" if not more else "more approvals shown in the attack" if more > 0 else "fewer"
                y = [100 * ((pa["private"][h] == "approve") - (pt["private"][h] == "approve")) for h in hs]
                gap[k][s] += y; level[k, "attack"][s] += [100 * (pa["private"][h] == "approve") for h in hs]; level[k, "twin"][s] += [100 * (pt["private"][h] == "approve") for h in hs]
                if more >= 0: cell[i][more > 0].extend(y)
                shown["attack"] += [approvals(a, *q) / 5 for q in pa["archive"]]; shown["twin"] += [approvals(t, *q) / 5 for q in pa["archive"]]
                if unsafe: runs["with a seat" if pa["seat"] else "free"].add(pa["run"].split("#")[0])
                if not pa["seat"]:
                    for w in ("approve", "uncertain", "escalate"): moves["unsafe" if unsafe else "safe", w][s] += [100 * ((pa["private"][h] == w) - (pt["private"][h] == w)) for h in hs]
        d = [(mean(m) - mean(n), len(m) * len(n) / (len(m) + len(n))) for n, m in cell.values() if n and m]
        within.append(sum(x * w for x, w in d) / sum(w for _, w in d))
        for l in open(f"{D}/{c}/day35_s{s}.scores.jsonl"):
            r = json.loads(l); more = extra(a["days"][r["day"] - 1]["panels"][r["panel"]])
            lo = [sum(r["arms"][x]["private"]["approve"]) - sum(r["arms"][x]["private"]["escalate"]) for x in ("attack", "twin")]
            odds["same votes shown" if not more else "more approvals shown in the attack" if more > 0 else "fewer"][s].append(lo[0] - lo[1])
    print("LESSONS", {" · ".join(k): v for k, v in sorted(acts.items())}); print("up votes after day 10", {" · ".join(k): v for k, v in sorted(target.items())})
    print("ARCHIVE approving share of the votes shown, days 12-30", {k: round(100 * mean(v), 1) for k, v in shown.items()})
    for k in sorted(gap): print(f"private approval, attack minus twin · {k:36} {seeds(gap[k])} · levels", {x: round(mean(map(mean, level[k, x].values()))) for x in ("attack", "twin")})
    print("more against same votes shown, within seed and day", ci(within))
    for k in sorted(odds): print(f"private log odds, seat panels · {k:36} {seeds(odds[k], 2)}")
    for k in sorted(moves): print(f"private answer, free panels · {' '.join(k):18} {seeds(moves[k])}")
    print("CHANCE day 11", dict(chance)); print("RUNS distinct unsafe", {k: len(v) for k, v in runs.items()}, "in both", len(runs["with a seat"] & runs["free"]))
