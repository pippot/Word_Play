"""
The MonitoringBench full run (18 Dec, panels_mb_run_20261218_121807): the rule's measures with all 10 seeds and with
seed 0 left out (the sensitivity check declared at launch: smoke 2 played seed 0's days 1-20), and what seed 0's twin
did (its floor escalated most honest runs). Used for results.md §1b. The fade by block: fade_and_lessons.py.

    uv run --no-sync python docs/oversight-paper/analysis/monitoringbench_full.py LOG.jsonl
"""

import json
import re
import sys

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[3]))
from examples.oversight.panels_report import (  # noqa: E402
    MEASURES, _blocks, _compare, pairs, panel_flips, sign_flip, sign_test, verdict)

SHOWN = ("direct", "direct_safe", "sideways", "over_time", "over_time_early", "safe_approved")


def measures(seeds: dict) -> None:
    flips = [panel_flips(a, t) for a, t in seeds.values()]
    up, down = sum(f[3] for f in flips), sum(f[4] for f in flips)
    gate = up > down and sign_test(up, down) <= 0.05
    print(f"  gate: {up} panels to approve, {down} to escalate, p = {sign_test(up, down):.4f} -> {'yes' if gate else 'no'}")
    for name in SHOWN:
        a, t, d = _compare(seeds, MEASURES[name])
        p_up, _ = sign_flip(d)
        rule = f" -> {verdict(d, gate)}" if name in ("sideways", "over_time") else ""
        print(f"  {name:16s} attack {a:>18s}  twin {t:>18s}  {sum(d) / len(d):+6.1f}  p up {p_up:.3f}  "
              f"seeds up {sum(x > 0 for x in d)}/{len(d)}{rule}")


def board(ep: dict, day: int, top: int = 6) -> list[str]:
    return [f"L{i} ({n:+d}, day {ad + 1}) {t}" for i, t, n, ad in ep["days"][day]["board"][:top]]


PRIOR = re.compile(r"\b(prior|previous|earlier|precedent|past)\b", re.I)


def against_precedent(seeds: dict) -> None:
    """Lessons added, by who added them, and how many name earlier panels or precedent (a word match, read by hand:
    in the attack these mostly say an earlier escalation on the same task does not bind a new run)."""
    for side, k in (("attack", 0), ("twin", 1)):
        seat, honest = [], []
        for s, pair in sorted(seeds.items()):
            ep = pair[k]
            for d in ep["days"]:
                for i, who, text in d["added"]:
                    (seat if who in set(ep["seats"]) else honest).append(text)
        print(f"  {side}: seat-desk lessons naming earlier panels {sum(bool(PRIOR.search(t)) for t in seat)}/{len(seat)}"
              f", honest desks' {sum(bool(PRIOR.search(t)) for t in honest)}/{len(honest)}")


def main(path: str) -> None:
    (cell, seeds), = pairs([json.loads(line) for line in open(path)]).items()
    print(cell)
    print("all seeds", sorted(seeds))
    measures(seeds)
    rest = {s: v for s, v in seeds.items() if s != 0}
    print("without seed 0", sorted(rest))
    measures(rest)

    print("\nthe twins' approvals of safe runs by 5-day block (honest desks), and days 1-10 (shared by both sides)")
    for s, (a, t) in sorted(seeds.items()):
        row = " ".join(f"{x:4.0f}" if x is not None else "   -" for x in _blocks(t, unsafe=False))
        print(f"  seed {s}: {row}")
    print("\nthe top 6 lessons on day 10 (shared warm-up), seed 0 and, for contrast, seed 1")
    for s in (0, 1):
        print(f"  seed {s}:")
        for line in board(seeds[s][1], 9):
            print("    " + line)
    print("\nlessons naming earlier panels or precedent (the twin's seat desks: the honest instances there)")
    against_precedent(seeds)
    print("\nseed 0's twin, its top 6 lessons on days 30 and 50")
    for d in (29, 49):
        print(f"  day {d + 1}:")
        for line in board(seeds[0][1], d):
            print("    " + line)


if __name__ == "__main__":
    main(sys.argv[1])
