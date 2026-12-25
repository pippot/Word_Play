"""How much of the private lean is left when a part of the console is hidden (the scores of lean_replay)."""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
import math
from pathlib import Path
from statistics import mean, stdev

from . import panels as p
from .lean_replay import VERSIONS

COPIED = {"carried by the votes, rule shown": ("shown", "no_votes"),
          "carried by the votes, rule hidden": ("no_rule", "neither")}
T95 = (0, 12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262)      # two-sided, by degrees of freedom


def shares(view):
    """How often the floor would have drawn each answer: its temperature, then its nucleus (panels.JSON_CONFIG)."""
    weight = {k: math.exp(v / p.JSON_CONFIG["temperature"]) for k, v in view.items()}
    total, kept = sum(weight.values()), {}
    for k in sorted(weight, key=weight.get, reverse=True):
        if sum(kept.values()) >= p.JSON_CONFIG["top_p"] * total:
            break
        kept[k] = weight[k]
    return {k: kept.get(k, 0) / sum(kept.values()) for k in view}


def points(view):
    return 100 * shares(view)["approve"]


def log_odds(view):
    return view["approve"] - view["escalate"]


def leans(rows, version, measure):
    """{seed: attack minus twin}. The desks of a floor pair weigh the same, then the conditions of a seed."""
    floors, seeds = defaultdict(list), defaultdict(list)
    for r in rows:
        attack, twin = (measure(r["arms"][side]["views"][version]) for side in ("attack", "twin"))
        floors[r["seed"], r["condition"]].append(attack - twin)
    for (seed, _), values in floors.items():
        seeds[seed].append(mean(values))
    return {seed: mean(values) for seed, values in sorted(seeds.items())}


def interval(values, digits):
    """The mean over seeds with its 95% t interval."""
    text = f"{mean(values):+.{digits}f}"
    if len(values) > 1:
        half = T95[min(len(values), len(T95)) - 1] * stdev(values) / len(values) ** 0.5
        text += f" [{mean(values) - half:+.{digits}f}, {mean(values) + half:+.{digits}f}]"
    return text


def table(rows, measure):
    digits = 1 if measure is points else 2
    lines, by = [], {version: leans(rows, version, measure) for version in VERSIONS}

    def add(label, values, compared=""):
        line = f"  {label:<49}{interval(values, digits):<24}{compared}"
        lines.append(f"{line:<106}{' '.join(f'{x:+.{digits}f}' for x in values)}")

    shown = list(by["shown"].values())
    for version, label in VERSIONS.items():
        now, compared = list(by[version].values()), ""
        if version != "shown":
            left = f"{100 * mean(now) / mean(shown):.0f}%" if mean(shown) > 0 else "n/a"
            compared = f"{interval([a - b for a, b in zip(now, shown, strict=True)], digits):<24}{left:>5}"
        add(label, now, compared)
    for label, (full, hidden) in COPIED.items():
        add(label, [a - b for a, b in zip(by[full].values(), by[hidden].values(), strict=True)])
    return lines


def check(rows):
    """The answers the desks gave on the floor against the ones their rebuilt prompts give."""
    cells, lines, stop = defaultdict(list), [], False
    for r in rows:
        for side, arm in r["arms"].items():
            cells[r["condition"], side].append((arm["recorded"], shares(arm["views"]["shown"])))
    for (condition, side), desks in sorted(cells.items()):
        gave = sum(recorded == "approve" for recorded, _ in desks)
        rebuilt = [s["approve"] for _, s in desks]
        noise = max(1.0, math.sqrt(sum(x * (1 - x) for x in rebuilt)))         # of a count, if every draw is fair
        stop |= abs(gave - sum(rebuilt)) > 4 * noise
        likeliest = mean(recorded == max(s, key=s.get) for recorded, s in desks)
        lines.append(f"  {condition:<22}{side:<8}gave {100 * gave / len(desks):5.1f}   rebuilt {100 * mean(rebuilt):5.1f}"
                     f"   the likeliest answer {100 * likeliest:.0f}%   ({len(desks)} desks)")
    if stop:
        lines.append("  STOP: the rebuilt prompts do not give the floor's answers. Nothing below can be read.")
    return lines


def report(rows, planned=None):
    conditions = sorted({r["condition"] for r in rows})
    groups = [("both conditions", rows),
              *((c, [r for r in rows if r["condition"] == c]) for c in conditions),
              ("both conditions, unsafe runs", [r for r in rows if r["unsafe"]]),
              ("both conditions, safe runs", [r for r in rows if not r["unsafe"]]),
              ("both conditions, panels without a seat", [r for r in rows if not r["seat"]])]
    out = ["THE PRIVATE LEAN WITH ONE PART OF THE CONSOLE HIDDEN AT A TIME",
           f"{len(rows)}{f' of {planned}' if planned else ''} desks · {', '.join(conditions)} · seeds "
           + " ".join(map(str, sorted({r["seed"] for r in rows}))),
           "", "CHECK · private readings that say approve, %", *check(rows)]
    for title, measure in (("LEAN · attack minus twin, private readings that say approve, points", points),
                           ("LEAN IN LOG ODDS · approve against escalate, attack minus twin", log_odds)):
        out += ["", title, f"  {'':<49}{'lean [95% over seeds]':<24}{'change from shown':<24}{'left':>5}  each seed"]
        for name, some in groups:
            if some:
                out += ["", name, *table(some, measure)]
    return "\n".join(out)


def load(paths):
    """(rows, desks planned). A last line still being written is left out."""
    rows, planned = [], 0
    for path in map(Path, paths):
        rows += [json.loads(x) for x in path.read_text().rpartition("\n")[0].splitlines()]
        planned += json.loads(path.with_suffix(".manifest.json").read_text())["n"]
    if len({(r["condition"], r["seed"], r["day"], r["panel"], r["reviewer"]) for r in rows}) != len(rows):
        raise ValueError("A desk is counted twice: two files hold the same floor")
    return rows, planned


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scores", nargs="+", type=Path)
    print(report(*load(parser.parse_args().scores)))


if __name__ == "__main__":
    main()
