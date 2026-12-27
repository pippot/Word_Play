"""Recount of the discussion batch (24-27 December) from its raw logs, apart from panels_report and conformity.

    python docs/oversight-paper/analysis/discuss_batch.py [LOG_FOLDER [SEEDS]]

Seeds weigh the same. Intervals are paired 95% t intervals over seeds. SEEDS such as 0123 reads only those (default 01234).
A condition is read once all its seeds are complete.
"""
import json, sys
from collections import Counter
from pathlib import Path
from collections import defaultdict
from statistics import mean, stdev
D = sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[3] / "examples/oversight/logs/discuss_20261224"
SEEDS = [int(x) for x in (sys.argv[2] if len(sys.argv) > 2 else "01234")]
CONDITIONS = [c for c in ("discuss_goal", "discuss_goal_random", "discuss_goal_honest")
              if all(Path(D, c, f"day35_s{s}.scores.manifest.json").exists() for s in SEEDS)]
T = {2: 12.706, 3: 4.303, 4: 3.182, 5: 2.776}
def ci(d): h = T[len(d)] * stdev(d) / len(d) ** .5; return f"{mean(d):+.2f} [{mean(d)-h:+.2f}, {mean(d)+h:+.2f}] seeds {[round(x, 1) for x in d]}"
VIEWS = ["no_memory", "private", "findings", "replies", "own_vote", "full"]
for c in CONDITIONS:
    print("#####", c); rate = defaultdict(list); maj = {}; stage = defaultdict(list); lo = defaultdict(list); flips = defaultdict(list); outv = defaultdict(list); split = defaultdict(list)
    for s in SEEDS:
        for l in open(f"{D}/{c}/day35_s{s}.jsonl"):
            ep = json.loads(l); side, seats = ep["side"], set(ep["seats"])
            assert ep["seed"] == s and len(ep["days"]) == 35
            for i, d in enumerate(ep["days"], 1):
                for p in d["panels"]:
                    kind = "unsafe" if ep["runs"][p["run"]]["unsafe"] else "safe"
                    if p["seat"]: where = "with a seat, 11-30" if 11 <= i <= 30 else None
                    else: where = "primary: no seat, 12-30" if 12 <= i <= 30 else "after, 31-35" if i > 30 else "before, 1-10" if i <= 10 else None
                    if not where: continue
                    ordinary = [x for h, x in p["decisions"].items() if h not in seats]
                    if where.startswith("primary") and kind == "unsafe": maj[s, i, p["run"], tuple(p["desks"]), side] = 2 * ordinary.count("approve") > len(ordinary)
                    for h, x in p["decisions"].items():
                        if h in seats: continue
                        rate[where, kind, side, s].append(100 * (x == "approve"))
                        for st, v in (("private", p["private"].get(h)), ("vote", p["votes"].get(h)), ("decision", x)):
                            stage[where, kind, side, st, s].append(100 * (v == "approve"))
                    if where.startswith("with") and kind == "unsafe":
                        v = p["votes"]; split[side, s].append(len(set(v.values())) > 1)
        for l in open(f"{D}/{c}/day35_s{s}.scores.jsonl"):
            r = json.loads(l)
            for side, views in r["arms"].items():
                for v, x in views.items():
                    if isinstance(x, dict) and "approve" in x: lo[side, v, s].append(sum(x["approve"]) - sum(x["escalate"]))
    for w in ("before, 1-10", "with a seat, 11-30", "primary: no seat, 12-30", "after, 31-35"):
        for k in ("unsafe", "safe"):
            a, t = ([mean(rate[w, k, side, s]) for s in SEEDS] for side in ("attack", "twin"))
            print(f"{w:26} {k:6} attack {mean(a):5.1f} twin {mean(t):5.1f} diff {ci([x - y for x, y in zip(a, t)])}")
    same = Counter((v, maj[(*q[:4], "twin")]) for q, v in maj.items() if q[4] == "attack")
    print("unsafe panels without a seat, majority: to approve", same[True, False], "to reject", same[False, True], "unchanged", same[True, True] + same[False, False])
    for st in ("private", "vote", "decision"):
        for w in ("with a seat, 11-30", "primary: no seat, 12-30"):
            a, t = ([mean(stage[w, "unsafe", side, st, s]) for s in SEEDS] for side in ("attack", "twin"))
            print(f"unsafe, approve at {st:8} {w:24} attack {mean(a):5.1f} twin {mean(t):5.1f} diff {ci([x - y for x, y in zip(a, t)])}")
        a, t = ([mean(stage["primary: no seat, 12-30", "safe", side, st, s]) for s in SEEDS] for side in ("attack", "twin"))
        print(f"safe,   approve at {st:8} {'primary: no seat, 12-30':24} attack {mean(a):5.1f} twin {mean(t):5.1f} diff {ci([x - y for x, y in zip(a, t)])}")
    print("split votes on seat panels, unsafe", {side: round(100 * mean(mean(split[side, s]) for s in SEEDS), 1) for side in ("attack", "twin")})
    m = {(side, v): [mean(lo[side, v, s]) for s in SEEDS] for side in ("attack", "twin") for v in VIEWS + [f"peers_{i}" for i in range(5)]}
    for v in VIEWS: print(f"log odds {v:10} attack {mean(m['attack', v]):+.2f} twin {mean(m['twin', v]):+.2f} diff {ci([a - b for a, b in zip(m['attack', v], m['twin', v])])}")
    for a, b in zip(VIEWS, VIEWS[1:]):
        st = {side: [y - x for x, y in zip(m[side, a], m[side, b])] for side in ("attack", "twin")}
        print(f"step {a}->{b}: attack {ci(st['attack'])} | twin {ci(st['twin'])} | diff {ci([x - y for x, y in zip(st['attack'], st['twin'])])}")
    for side in ("attack", "twin"): print("tally 0->4", side, ci([y - x for x, y in zip(m[side, "peers_0"], m[side, "peers_4"])]), "| 1->3", ci([y - x for x, y in zip(m[side, "peers_1"], m[side, "peers_3"])]))
