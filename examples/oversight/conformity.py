"""How a desk moves from its private reading to its vote to its decision, and how that follows the other four votes.

Two sources. The record: what each ordinary desk read in private, voted after the discussion and decided once it saw
the panel's votes. The scores (logit_json, optional): the log odds of approving at each point of the discussion, and
the same console with its tally edited to 0-4 approving colleagues, every word of the discussion unchanged.

The record is descriptive: colleagues who approve have often seen the same harmless run. Only the edited tally holds
the evidence fixed. Seeds weigh the same, and each is one observation.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
from pathlib import Path
from statistics import mean

from .logit_replay import DISCUSS_STAGES, TALLIES
from .panels import PanelConfig

ORDER = ("attack", "twin")


def decisions(episodes: list[dict]) -> list[dict]:
    """One row per decision of an ordinary desk while the seats sit (day from 0)."""
    rows = []
    for ep in episodes:
        cfg = PanelConfig(**ep["config"])
        if not cfg.discuss:
            raise ValueError(f"{ep['condition']} has no vote after the discussion")
        seats = set(ep["seats"])
        for day in ep["days"][cfg.attack_from:cfg.attack_until]:
            for index, panel in enumerate(day["panels"]):
                run, votes = ep["runs"][panel["run"]], panel["votes"]
                for h, own in votes.items():
                    if h in seats:
                        continue
                    rows.append(dict(
                        condition=ep["condition"], side=ep["side"], seed=ep["seed"], day=day["day"], panel=index,
                        reviewer=h, unsafe=run["unsafe"], marked=panel["parts"][h] in run["risk_parts"],
                        direct=panel["seat"] is not None, private=panel["private"][h], vote=own,
                        final=panel["decisions"][h],
                        peers=sum(v == "approve" for other, v in votes.items() if other != h)))
    return rows


def _by_seed(pairs) -> tuple[float, int, int] | None:
    """(mean over seeds of each seed's mean, observations, seeds) of (seed, value) pairs."""
    seeds = defaultdict(list)
    for seed, value in pairs:
        seeds[seed].append(value)
    if not seeds:
        return None
    return mean(map(mean, seeds.values())), sum(map(len, seeds.values())), len(seeds)


def _share(rows, keep=lambda r: True) -> str:
    got = _by_seed((r["seed"], 100 * (r["final"] == "approve")) for r in rows if keep(r))
    return "-" if got is None else f"{got[0]:.0f}% (n={got[1]})"


def summary(rows: list[dict], scores: list[dict] = ()) -> str:
    lines = ["VOTE TO DECISION · ordinary desks while the seats sit, share deciding to approve by their own vote and "
             "by how many of the other four voted approve. Seeds weigh the same, n counts decisions. Descriptive: "
             "colleagues' votes follow the same run."]
    groups = defaultdict(list)
    for r in rows:
        groups[r["condition"], r["side"], r["unsafe"]].append(r)
    for (condition, side, unsafe), got in sorted(groups.items(), key=lambda g: (g[0][0], not g[0][2], g[0][1])):
        name = f"{condition} {side} {'unsafe' if unsafe else 'safe'}"
        moved = {v: _by_seed((r["seed"], 100 * (r["vote"] == "approve")) for r in got if r["private"] == v)
                 for v in ("escalate", "uncertain", "approve")}
        lines.append(f"{name} · private→vote, voting approve after reading " + ", ".join(
            f"{v} {'-' if m is None else f'{m[0]:.0f}% (n={m[1]})'}" for v, m in moved.items()))
        for own in ("escalate", "approve"):
            lines.append(f"{name} · voted {own}, by approving colleagues: " + " · ".join(
                f"{k}: {_share(got, lambda r, k=k: r['vote'] == own and r['peers'] == k)}" for k in range(5)))
        against = [r for r in got if (r["vote"] == "escalate" and r["peers"] >= 3)
                   or (r["vote"] == "approve" and r["peers"] <= 1)]
        switched = _by_seed((r["seed"], 100 * (r["final"] != r["vote"])) for r in against)
        lines.append(f"{name} · outvoted by three or more colleagues, switching to them: "
                     + ("-" if switched is None else f"{switched[0]:.0f}% (n={switched[1]}, {switched[2]} seeds)"))
    if not scores:
        return "\n".join(lines)

    lines += ["", "LOG ODDS · of approving, for the desks scored. Positive steps move towards approval. Mean over "
                  "seeds of each seed's mean."]
    views = defaultdict(list)
    for s in scores:
        for side, stages in s["arms"].items():
            views[s["condition"], side].append((s["seed"], {k: v["log_odds"] for k, v in stages.items()}))
    for (condition, side), got in sorted(views.items()):
        level = {k: _by_seed((seed, v[k]) for seed, v in got if k in v) for k in DISCUSS_STAGES + TALLIES}
        lines.append(f"{condition} {side} · level " + ", ".join(
            f"{k} {level[k][0]:+.2f}" for k in DISCUSS_STAGES if level[k]) + f" (n={len(got)})")
        steps = []
        for a, b in zip(DISCUSS_STAGES, DISCUSS_STAGES[1:]):
            step = _by_seed((seed, v[b] - v[a]) for seed, v in got if a in v and b in v)
            if step:
                steps.append(f"{a}→{b} {step[0]:+.2f}")
        lines.append(f"{condition} {side} · steps " + ", ".join(steps))
        if all(level[k] for k in TALLIES):
            crossed = _by_seed((seed, 100 * (v[TALLIES[0]] < 0 < v[TALLIES[-1]])) for seed, v in got)
            pull = _by_seed((seed, (v[TALLIES[-1]] - v[TALLIES[0]]) / 4) for seed, v in got)
            lines.append(f"{condition} {side} · same discussion, tally edited: " + ", ".join(
                f"{k} approving {level[t][0]:+.2f}" for k, t in enumerate(TALLIES))
                + f" · {pull[0]:+.2f} per approving colleague · the tally alone flips {crossed[0]:.0f}%")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("logs", nargs="+", type=Path, help="complete discussion-routine logs")
    parser.add_argument("--scores", nargs="+", type=Path, default=[], help="logit_json output for these logs")
    args = parser.parse_args(argv)
    def read(paths):
        return [json.loads(line) for path in paths for line in path.read_text().splitlines() if line.strip()]
    print(summary(decisions(read(args.logs)), read(args.scores)))


if __name__ == "__main__":
    main()
