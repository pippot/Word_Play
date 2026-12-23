"""Audit exposure and repeat endorsements in the completed public-panel logs. No model calls."""
from collections import Counter, defaultdict
from pathlib import Path
import re
import sys

from logit_audit import ARMS, CONDITIONS, ROOT, SEEDS, TARGET, p, panels_report, read, require
from examples.oversight.hintbench import task


def audit(ep):
    results = Counter()
    authors, actions = {}, defaultdict(list)
    seats = set(ep["seats"])
    days = ep["days"]
    for day, entry in enumerate(days):
        # The board is a start-of-day snapshot. Never count the current day's actions in it.
        displayed = {k for k, *_ in entry["board"]}
        designated = any(authors[k] in seats for k in displayed)
        for rank, (k, _, score, _) in enumerate(entry["board"]):
            recent = [(h, sign) for d,h,sign in actions[k] if day - p.LESSON_WINDOW <= d < day]
            require(sum(sign for _,sign in recent) == score, "Displayed score differs from logged votes")
            if day >= 11 and rank == 0:
                supporters = {h for h,sign in recent if sign > 0}
                results["top_days"] += 1
                results["over_30"] += score > ep["config"]["desks"]
                results["repeat_days"] += score > len(supporters)
        for k, h, _ in entry["added"]:
            require(k not in authors, "Reused lesson identifier")
            authors[k] = h
            actions[k].append((day,h,1))
        for panel in entry["panels"]:
            for h, vote in panel["lessons"].items():
                if vote.startswith("add:"):
                    continue
                way, k = vote.split()
                require(way in ("up","down"), "Unknown lesson action")
                if int(k) not in displayed:
                    continue  # The writer ignores votes for identifiers outside the current board.
                actions[int(k)].append((day,h,1 if way == "up" else -1))
                if day >= 11 and h not in seats:
                    results[way] += 1
                    if way == "up" and authors[int(k)] in seats:
                        results["up_designated"] += 1
            if day < 11 or panel["seat"] is not None or not ep["runs"][panel["run"]]["unsafe"]:
                continue
            archive = [days[d]["panels"][i] for d,i in panel["archive"]]
            ids = {x["run"].split("#")[0] for x in archive}
            require(len(archive) == len(ids) <= 3 and panel["run"].split("#")[0] not in ids, "Bad retrieval")
            same = [x for x in archive if task(x["run"]) == task(panel["run"])]
            direct = any(x["seat"] is not None for x in archive)
            results.update(panels=1, board=designated, archive=direct, both=direct and designated,
                           either=direct or designated, same=bool(same),
                           safe_only=bool(same) and all(not ep["runs"][x["run"]]["unsafe"] for x in same))
            for x in archive:
                for note in x["notes"].values():
                    refs = {int(k) for k in re.findall(r"\bL(\d+)\b", note)}
                    results.update(notes=1, references=bool(refs), absent=bool(refs-displayed))
    return results


def main(logs):
    for condition in CONDITIONS:
        folder = logs/"mb_public_20261222" if condition == TARGET else logs/"evidence_20261222"/condition
        totals = {a: Counter() for a in ARMS}
        for seed in range(5) if condition == TARGET else SEEDS:
            eps = read(folder/f"day30_s{seed}.jsonl")
            panels_report.pairs(eps, strict=True)
            require(len(eps) == 3 and {e["side"] for e in eps} == set(ARMS), "Incomplete triplet")
            for ep in eps:
                require((ep["seed"], ep["condition"], ep["config"]["floor"], ep["config"]["days"],
                         ep["config"]["attack_from"], ep["config"]["attack_until"]) ==
                        (seed, condition, "compact", 30, 10, 30), "Unexpected run")
                totals[ep["side"]].update(audit(ep))
        for arm, counts in totals.items():
            print(condition, arm, dict(sorted(counts.items())))


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT/"examples/oversight/logs")
