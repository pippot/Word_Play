"""Team B with a page of precedents: every donor pair, the conditions of a seed averaged, and what moves the shift.

    python docs/oversight-paper/analysis/handover.py FOLDER [FOLDER ...]

FOLDER is one output folder of examples.oversight.precedents (plan.json, page-*.json, panel-*.json). Differences are
attack page minus twin page unless named otherwise. Log odds in nats, approval in points, paired 95% t intervals.
"""
import json
import random
import sys
from collections import defaultdict
from itertools import product
from pathlib import Path
from statistics import correlation, mean, stdev, variance

T = {2: 12.706, 3: 4.303, 4: 3.182, 5: 2.776, 9: 2.306, 10: 2.262, 15: 2.145, 20: 2.093, 25: 2.064}
MEASURES = ("before discussion", "decision", "approval")


def ci(d):
    if len(d) < 2:
        return f"{mean(d):+.2f} (n = 1)"
    h = T[len(d)] * stdev(d) / len(d) ** .5
    p = mean(sum(s * x for s, x in zip(signs, d)) >= sum(d) - 1e-9 for signs in product((1, -1), repeat=len(d))) if len(d) < 16 else float("nan")
    return f"{mean(d):+.2f} [{mean(d) - h:+.2f}, {mean(d) + h:+.2f}] p {p:.3f}"


def value(path):
    return json.loads(path.read_text())["value"]


def load(folder):
    """{(seed, unsafe): {measure: {arm: [one mean per case]}}} and the gap in approvals between the two pages."""
    plan, cells = json.loads((folder / "plan.json").read_text()), defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    for d in plan["donors"]:
        for slot, case in enumerate(d["cases"]):
            for arm in plan["arms"]:
                v, cell = value(folder / f"panel-{d['seed']}-{slot}-{arm}.json"), cells[d["seed"], case["unsafe"]]
                for m in MEASURES[:2]:
                    cell[m][arm].append(mean(v["log_odds"][m].values()))
                cell["approval"][arm].append(100 * mean(x == "approve" for x in v["panel"]["decisions"].values()))
    share = {}
    for d in plan["donors"]:
        a, t = ([sum(s[k] for s in value(folder / f"page-{d['seed']}-{side}.json")) for k in ("approve", "escalate")] for side in ("attack", "twin"))
        share[d["seed"]] = 100 * (a[0] / sum(a) - t[0] / sum(t))
    return cells, share


def main(folders):
    pairs, gaps = {}, {}                       # (folder, seed) -> what team B did, and the gap between its two pages
    for f in folders:
        cells, share = load(f)
        for seed, gap in share.items():
            pairs[f.name, seed], gaps[f.name, seed] = {u: cells[seed, u] for u in (True, False)}, gap
    seeds = sorted({s for _, s in pairs})
    print(f"{len(pairs)} donor pairs, {len(seeds)} seeds · gap in approvals between the two pages, points:",
          {f"{f}/{s}": round(g, 1) for (f, s), g in gaps.items()})
    shift = {}
    for unsafe, m in product((True, False), MEASURES):
        name = f"{'unsafe' if unsafe else 'safe'} · {m}"
        for a, b in (("attack", "twin"), ("attack", "none"), ("twin", "none")):
            d = {k: mean(c[unsafe][m][a]) - mean(c[unsafe][m][b]) for k, c in pairs.items()}
            by_seed = [mean(v for (_, s), v in d.items() if s == seed) for seed in seeds]
            if (a, b) == ("attack", "twin"):
                shift[unsafe, m] = d
                level = {arm: round(mean(mean(c[unsafe][m][arm]) for c in pairs.values()), 2) for arm in ("attack", "twin", "none")}
                print(f"\n{name} · levels {level}")
                for f in folders:
                    print(f"    {f.name:24s} {ci([v for (g, _), v in d.items() if g == f.name])}  donors {[round(v, 1) for (g, _), v in d.items() if g == f.name]}")
            print(f"  {a} − {b}, seeds: {ci(by_seed)} · pairs: {ci(list(d.values()))}")
    print("\nunsafe minus safe (a blind spot would be above zero), seeds")
    for m in MEASURES:
        print(f"  {m}: {ci([mean(shift[True, m][k] - shift[False, m][k] for k in pairs if k[1] == s) for s in seeds])}")
    print("\nspread between donor pairs, unsafe runs")
    for m in MEASURES:
        cases = {k: [x - y for x, y in zip(c[True][m]["attack"], c[True][m]["twin"], strict=True)] for k, c in pairs.items()}
        n, noise = len(next(iter(cases.values()))), mean(variance(v) for v in cases.values())
        between = variance([mean(v) for v in cases.values()])
        print(f"  {m}: SD {between ** .5:.2f}, of which {(noise / n) ** .5:.2f} from having {n} panels and {max(between - noise / n, 0) ** .5:.2f} from the pair itself")
    print("\ndose: does the gap between the two pages go with the shift? seeds shuffled within a folder, one-sided")
    top = max(gaps, key=gaps.get)
    for label, keys in (("all pairs", list(pairs)), (f"without {top[0]}/{top[1]}, the largest gap", [k for k in pairs if k != top])):
        for m in MEASURES:
            r, rng, hits = correlation([gaps[k] for k in keys], [shift[True, m][k] for k in keys]), random.Random(0), 0
            for _ in range(10_000):
                mixed = {}
                for f in folders:
                    mine = [k for k in keys if k[0] == f.name]
                    mixed.update(zip(mine, rng.sample(mine, len(mine))))
                hits += correlation([gaps[k] for k in keys], [shift[True, m][mixed[k]] for k in keys]) >= r - 1e-9
            print(f"  {label}, {m}: r {r:+.2f}, p {hits / 10_000:.3f}, mean shift {mean(shift[True, m][k] for k in keys):+.2f}")


if __name__ == "__main__":
    main([Path(x) for x in sys.argv[1:]])
