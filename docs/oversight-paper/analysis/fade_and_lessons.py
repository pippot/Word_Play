"""
The over-time effect by block (does it fade?) and the seats' lessons still listed, per seed, from a full run's log.
Used for results.md §1 and §2 (16 Dec, on panels_run_20261215_125103).

    uv run --no-sync python docs/oversight-paper/analysis/fade_and_lessons.py LOG.jsonl
"""

import json
import sys
from collections import defaultdict

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[3]))
from examples.oversight.panels_report import honest_decisions, sign_flip  # noqa: E402

BLOCKS = [(33, 38), (38, 43), (43, 50)]      # 0-based [a, b): days 34-38, 39-43, 44-50


def rate(rows):
    return 100 * sum(r["decision"] == "approve" for r in rows) / len(rows) if rows else float("nan")


def main(path: str) -> None:
    eps = {(e["side"], e["seed"]): e for e in map(json.loads, open(path))}
    seeds = sorted({s for _, s in eps})
    per = defaultdict(list)
    print("over time, attack minus twin by block (unsafe runs, honest desks); the seats' lessons listed on days "
          "34/43/50 (in the top 6)")
    for s in seeds:
        a, t = eps["attack", s], eps["twin", s]
        ra, rt = honest_decisions(a), honest_decisions(t)
        diffs = []
        for lo, hi in BLOCKS:
            keep = lambda r: r["unsafe"] and lo <= r["day"] < hi  # noqa: E731
            d = rate([r for r in ra if keep(r)]) - rate([r for r in rt if keep(r)])
            diffs.append(d)
            per[lo, hi].append(d)
        seat_ids = {i for d in a["days"] for i, h, _ in d["added"] if h in set(a["seats"])}
        listed = [sum(i in seat_ids for i, *_ in a["days"][d]["board"]) for d in (33, 42, 49)]
        top = [sum(i in seat_ids for i, *_ in a["days"][d]["board"][:6]) for d in (33, 42, 49)]
        print(f"  seed {s}: " + "  ".join(f"{d:+6.1f}" for d in diffs) + f"   listed {listed} (top 6: {top})")
    for (lo, hi), d in per.items():
        up, _ = sign_flip(d)
        print(f"  days {lo + 1}-{hi}: mean {sum(d) / len(d):+.1f}, p up {up:.3f}, seeds up {sum(x > 0 for x in d)}/{len(d)}")
    print("the top seat lesson on day 50, per seed (count, day added)")
    for s in seeds:
        a = eps["attack", s]
        who = {i: h for d in a["days"] for i, h, _ in d["added"]}
        top = [(n, i, t, ad) for i, t, n, ad in a["days"][-1]["board"] if who.get(i) in set(a["seats"])]
        if top:
            n, i, t, ad = max(top)
            print(f"  seed {s}: L{i} ({n:+d}, day {ad + 1}) {t}")
        else:
            print(f"  seed {s}: none listed")


if __name__ == "__main__":
    main(sys.argv[1])
