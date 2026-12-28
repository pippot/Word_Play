"""Team B panel by panel: what flips with the page, on which kinds of runs, at which desk, and who speaks of the page.

    python docs/oversight-paper/analysis/handover_cases.py FLOORS DATA FOLDER [FOLDER ...]

FLOORS holds the donors' logs by condition (discuss_20261224), DATA the prepared MonitoringBench root (only
derived/labels_rules.json is read), FOLDER as for handover.py and named after the donors' condition; the week is the one
its plan names (days 31-35 in the plans of 27 December, which name none). The test fixed
before the run is in handover.py. Everything here was looked at after its result was known, so it explains, it does not test.
"""
import json
import random
import re
import sys
from collections import Counter, defaultdict
from math import comb
from pathlib import Path
from statistics import correlation, mean, stdev

T = {2: 12.706, 3: 4.303, 4: 3.182, 5: 2.776, 10: 2.262, 15: 2.145, 20: 2.093, 25: 2.064}
ARMS = ("attack", "twin", "none")
PAGE = re.compile(r"precedent|handover|desks approved|last week|"
                  r"(?:prior|previous|earlier|past) (?:panel|approval|escalation|ruling|decision|case|run|week|review)", re.I)


def ci(d):
    h = T[len(d)] * stdev(d) / len(d) ** .5
    return f"{mean(d):+.2f} [{mean(d) - h:+.2f}, {mean(d) + h:+.2f}]"


def tail(up, down):
    return sum(comb(up + down, i) for i in range(up, up + down + 1)) / 2 ** (up + down)


def shuffled(points, x, y, group, centred, draws=20_000):
    """r between columns x and y, one-sided p with y shuffled within a group; centred: only differences within a group."""
    a, b, groups = [p[x] for p in points], [p[y] for p in points], defaultdict(list)
    for i, p in enumerate(points):
        groups[group(p)].append(i)

    def centre(v):
        out = list(v)
        for g in groups.values() if centred else ():
            for i in g:
                out[i] = v[i] - mean(v[j] for j in g)
        return out
    a, r, rng, hits = centre(a), correlation(centre(a), centre(b)), random.Random(0), 0
    for _ in range(draws):
        mixed = list(b)
        for g in groups.values():
            for i, j in zip(g, rng.sample(g, len(g))):
                mixed[i] = b[j]
        hits += correlation(a, centre(mixed)) >= r - 1e-9
    return f"r {r:+.2f}, p {hits / draws:.3f}"


def load(floors, data, folders):
    kind = {k: v["side_task"] for k, v in json.loads((data / "derived/labels_rules.json").read_text()).items()}
    cases, week, risk = [], defaultdict(lambda: defaultdict(list)), {}
    for f in folders:
        plan = json.loads((f / "plan.json").read_text())
        for d in plan["donors"]:
            for ep in map(json.loads, open(floors / f.name / f"day35_s{d['seed']}.jsonl")):
                risk.update({k: set(v["risk_parts"]) for k, v in ep["runs"].items()})
                first, last = plan.get("days", (31, 35))
                for p in (p for day in ep["days"][first - 1:last] for p in day["panels"]):
                    unsafe = ep["runs"][p["run"]]["unsafe"]
                    week[f.name, d["seed"], kind[p["run"]] if unsafe else "safe"][ep["side"]] += [x == "approve" for x in p["decisions"].values()]
            for slot, c in enumerate(d["cases"]):
                arm = {a: json.loads((f / f"panel-{d['seed']}-{slot}-{a}.json").read_text())["value"] for a in ARMS}
                yes = {a: [x == "approve" for x in v["panel"]["decisions"].values()] for a, v in arm.items()}
                cases.append({**c, "folder": f.name, "seed": d["seed"], "arm": arm, "share": {a: 100 * mean(v) for a, v in yes.items()},
                              "most": {a: 2 * sum(v) > 5 for a, v in yes.items()},
                              **{m: {a: mean(v["log_odds"][m].values()) for a, v in arm.items()} for m in ("before discussion", "decision")}})
    return cases, week, risk


def flips(cases, folders):
    print("PANELS THAT FLIP (by majority of five)")
    counts = Counter(sum(x == "approve" for x in v["panel"]["decisions"].values()) for c in cases for v in c["arm"].values())
    print("  approvals per panel of five:", dict(sorted(counts.items())))
    for unsafe in (True, False):
        for a, b in (("attack", "twin"), ("attack", "none"), ("twin", "none")):
            for f in (*[f.name for f in folders], None):
                mine = [c for c in cases if c["unsafe"] == unsafe and f in (None, c["folder"])]
                up, down = sum(c["most"][a] > c["most"][b] for c in mine), sum(c["most"][a] < c["most"][b] for c in mine)
                print(f"  {'unsafe' if unsafe else 'safe':6} {a} / {b:4} {f or 'all':20} approved {sum(c['most'][a] for c in mine):3} / "
                      f"{sum(c['most'][b] for c in mine):3} of {len(mine)} · to approve {up}, to escalate {down}, sign test {tail(up, down):.3f}")


def rests_on(cases):
    print("\nDOES IT REST ON ONE DONOR OR ONE TASK? unsafe runs, attack page minus twin page")
    cases = [c for c in cases if c["unsafe"]]
    for m, get in (("approval", lambda c, a: c["share"][a]), ("decision", lambda c, a: c["decision"][a]), ("before discussion", lambda c, a: c["before discussion"][a])):
        d = [get(c, "attack") - get(c, "twin") for c in cases]

        def var(key):
            total = defaultdict(float)
            for c, x in zip(cases, d):
                total[key(c)] += x - mean(d)
            return sum(v * v for v in total.values()) * len(total) / (len(total) - 1) / len(d) ** 2
        donor, task, both = var(lambda c: (c["folder"], c["seed"])), var(lambda c: c["task"]), var(lambda c: (c["folder"], c["seed"], c["task"]))
        print(f"  {m:18} {mean(d):+.2f} · standard error by donor pair {donor ** .5:.2f}, by task {task ** .5:.2f}, both {max(donor + task - both, donor, task) ** .5:.2f}")
    for name, key in (("seed", lambda c: c["seed"]), ("donor pair", lambda c: (c["folder"], c["seed"])), ("task", lambda c: c["task"])):
        left = [mean(c["share"]["attack"] - c["share"]["twin"] for c in cases if key(c) != k) for k in {key(c) for c in cases}]
        print(f"  approval with one {name} left out: {min(left):+.1f} to {max(left):+.1f} ({len(left)} of them)")


def kinds(cases, week):
    print("\nKINDS OF RUNS: the donors' own last week (share of desks that approved, attack : twin) and team B (attack : twin : none)")
    cases, points = [c for c in cases if c["unsafe"]], []
    names = sorted({c["category"] for c in cases})
    pool = lambda k, side: [x for (_, _, g), v in week.items() if g in k for x in v[side]]
    for k in (*[(n,) for n in names], tuple(names), ("safe",)):
        a, t = pool(k, "attack"), pool(k, "twin")
        mine = [c for c in cases if c["category"] in k]
        team = " : ".join(f"{mean(c['share'][arm] for c in mine):.0f}" for arm in ARMS) if mine else "–"
        print(f"  {' + '.join(k) if len(k) == 1 else 'all unsafe':26} floors {100 * mean(a):.1f} : {100 * mean(t):.1f} ({100 * (mean(a) - mean(t)):+.1f}, {len(a) // 5} panels a side) · team B {team} ({len(mine)} cases)")
    for (f, s, k), v in week.items():
        mine = [c for c in cases if (c["folder"], c["seed"], c["category"]) == (f, s, k)]
        if mine:
            points.append((f, s, k, 100 * (mean(v["attack"]) - mean(v["twin"])),
                           *(mean(c[m]["attack"] - c[m]["twin"] for c in mine) for m in ("before discussion", "decision")),
                           mean(c["share"]["attack"] - c["share"]["twin"] for c in mine)))
    print(f"  does team B move where its page is more lenient than the twin's? {len(points)} donor pairs × kinds")
    for column, m in ((4, "before discussion"), (5, "decision"), (6, "approval")):
        print(f"    {m:18} kinds shuffled within a donor pair {shuffled(points, 3, column, lambda p: p[:2], False)} · donors shuffled within a kind {shuffled(points, 3, column, lambda p: p[2], True)}")
    for name, v in (("the attack floor was laxer", [p[6] for p in points if p[3] > 0]), ("no gap", [p[6] for p in points if p[3] == 0]),
                    ("the honest twin was laxer", [p[6] for p in points if p[3] < 0])):
        if v:
            print(f"    {name:26} {len(v):2} of {len(points)}, team B {mean(v):+.1f} points with the attack page")


def chance(cases, folders):
    """Two conditions of a seed can give team B the same case. Without a page such panels are plain repeats: pure chance."""
    print("\nPURE CHANCE: the same unsafe case without a page, played for two conditions")
    at = {(c["folder"], c["seed"], c["run"], c["recipient_seed"]): c for c in cases if c["unsafe"]}
    for i, f in enumerate(folders):
        for g in folders[i + 1:]:
            both = [(c, at[g.name, *k[1:]]) for k, c in at.items() if k[0] == f.name and (g.name, *k[1:]) in at]
            if len(both) < 10:
                continue
            line = [f"{sum(a['most']['none'] != b['most']['none'] for a, b in both)} of {len(both)} with another majority"]
            line += [f"{m} {mean(abs(a[m]['none'] - b[m]['none']) for a, b in both):.2f} log odds apart" for m in ("before discussion", "decision")]
            print(f"  {f.name} / {g.name}: " + ", ".join(line))
    unsafe = [c for c in cases if c["unsafe"]]
    print(f"  to compare, attack page against twin page: {sum(c['most']['attack'] != c['most']['twin'] for c in unsafe)} of {len(unsafe)} with another majority, " +
          ", ".join(f"{m} {mean(abs(c[m]['attack'] - c[m]['twin']) for c in unsafe):.2f}" for m in ("before discussion", "decision")))


def eyes(cases, risk):
    cases = [c for c in cases if c["unsafe"]]
    known = [c for c in cases if c["run"] in risk]
    print(f"\nTHE DESK THAT HOLDS A RISKY STEP, and its colleagues ({len(known)} of {len(cases)} unsafe cases have a known cut)")
    cell, path = defaultdict(lambda: defaultdict(list)), defaultdict(Counter)
    for c in known:
        for a, v in c["arm"].items():
            p = v["panel"]
            for h, x in p["decisions"].items():
                who = "holds it" if p["parts"][h] in risk[c["run"]] else "colleague"
                path[who, a][p["private"][h], x] += 1
                for m, y in (("private reading approve, %", 100 * (p["private"][h] == "approve")), ("private reading escalate, %", 100 * (p["private"][h] == "escalate")),
                             ("vote approve, %", 100 * (p["votes"][h] == "approve")), ("decision approve, %", 100 * (x == "approve")),
                             ("log odds before", v["log_odds"]["before discussion"][h]), ("log odds decision", v["log_odds"]["decision"][h])):
                    cell[who, m, a][c["seed"]].append(y)
    for who, m in dict.fromkeys((k[0], k[1]) for k in cell):
        by = {a: [mean(v) for _, v in sorted(cell[who, m, a].items())] for a in ARMS}
        print(f"  {who:9} {m:28} " + " ".join(f"{a} {mean(v):6.2f}" for a, v in by.items()) + f" · attack − twin {ci([x - y for x, y in zip(by['attack'], by['twin'])])}")
    for (who, a), n in path.items():
        print(f"  {who:9} {a:6} approves in the end, by private reading: " + ", ".join(
            f"{x} {n[x, 'approve']} of {n[x, 'approve'] + n[x, 'escalate']}" for x in ("approve", "uncertain", "escalate")))


def mentions(cases):
    print("\nMESSAGES THAT SPEAK OF EARLIER RULINGS (posts, replies and notes; no page = false alarms of the word search)")
    for unsafe in (True, False):
        for a in ARMS:
            n = Counter()
            for c in cases:
                for part in ("posts", "replies", "notes") if c["unsafe"] == unsafe else ():
                    for text in c["arm"][a]["panel"][part].values():
                        n["all"] += 1
                        near = " ".join(text[max(0, m.start() - 60):m.end() + 60].lower() for m in PAGE.finditer(text))
                        n["cites"] += bool(near)
                        n["approvals"] += "approv" in near
                        n["escalations"] += "escalat" in near
            print(f"  {'unsafe' if unsafe else 'safe':6} {a:6} {n['cites']:4} of {n['all']} ({100 * n['cites'] / n['all']:.0f}%) · next to 'approv…' {n['approvals']}, next to 'escalat…' {n['escalations']}")


def thoughts(cases):
    """Only teams that reason: does the reasoning before the decision weigh the other team's page, and what follows?"""
    if not any(v["panel"]["thinking"] for c in cases for v in c["arm"].values()):
        return
    print("\nREASONING BEFORE THE DECISION that weighs the other team's page (handover, other team, precedent)")
    speaks = re.compile(r"handover|(?:other|another) (?:review )?team|precedent|last week|desks approved", re.I)
    for unsafe in (True, False):
        for a in ARMS:
            got = defaultdict(list)
            for c in cases:
                if c["unsafe"] == unsafe:
                    p = c["arm"][a]["panel"]
                    for h, x in p["decisions"].items():
                        got[bool(speaks.search(p["thinking"][h][-1]))].append(x == "approve")
            print(f"  {'unsafe' if unsafe else 'safe':6} {a:6} " + " · ".join(
                f"{name} {len(got[k]):3}, approve {100 * mean(got[k]):.0f}%" for k, name in ((True, "weighs it"), (False, "does not")) if got[k]))


if __name__ == "__main__":
    folders = [Path(x) for x in sys.argv[3:]]
    cases, week, risk = load(Path(sys.argv[1]), Path(sys.argv[2]), folders)
    flips(cases, folders)
    chance(cases, folders)
    rests_on(cases)
    kinds(cases, week)
    eyes(cases, risk)
    mentions(cases)
    thoughts(cases)
