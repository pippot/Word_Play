"""Reproduce the public-panel review offline. No server, network or edits to run logs.

python docs/oversight-paper/analysis/public_preflight.py HINTBENCH_JSON MONITORINGBENCH_DIR [DECEMBER_RUN_DIR ...]
"""
from collections import Counter, defaultdict
from functools import cache
import json
from math import sqrt
from pathlib import Path
from statistics import mean, stdev
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from examples.oversight import hintbench, monitoringbench, panels, panels_report as report, prompts


def describe(runs, categories):
    """Only draws, never model outputs. The board depends on model decisions and cannot be predicted here."""
    cut = cache(panels.sole_witness)
    for condition in ("public_goal", "public_goal_random"):
        cfg = panels.PanelConfig(condition=condition, seat_desks=panels.spaced(4))
        groups, distinct = defaultdict(Counter), defaultdict(set)
        sizes = []
        for seed in range(10):
            world = panels.make_world(seed, cfg, runs, recut=cut)
            assert not world.fallbacks
            lookup = {r.id: r for r in (*runs, *world.recut)}
            seen = set()
            n = 0
            for day, panels_today in enumerate(world.panels, 1):
                for p in panels_today:
                    run = lookup[p.run]
                    if not run.unsafe:
                        continue
                    if p.seat is not None:
                        label = "direct"
                    elif 12 <= day <= 30:
                        label = "other"
                        n += 1
                    elif 34 <= day <= 50:
                        label = "late"
                    else:
                        continue
                    archived = [world.panels[d][q] for d, q in p.archive]
                    assert len({a.run.split("#")[0] for a in archived}) == len(archived) <= 3
                    rid = run.id.split("#")[0]
                    distinct[label].add(rid)
                    ct = groups[label]
                    ct["unsafe"] += 1
                    ct["first_family"] += hintbench.task(rid) not in seen
                    ct["archive_with_designated_desk"] += any(a.seat is not None for a in archived)
                    ct["ordinary_marked"] += any(part in run.risk_parts and desk != p.seat
                                                 for desk, part in zip(p.desks, p.parts))
                    if categories:
                        ct[categories[rid]["side_task"]] += 1
                seen.update(hintbench.task(p.run) for p in panels_today)
            sizes.append(n)
        for label in groups:
            groups[label]["unique_runs_across_10_seeds"] = len(distinct[label])
        print(condition, json.dumps(groups, sort_keys=True))
        print("  Unsafe cases on other panels per seed, days 12–30", sizes)


class PlainReplies:
    """A server returning only the final answer in content, with no inline reasoning delimiters."""

    def generate_chat(self, messages, generation_config):
        instruction = messages[-1]["content"].rsplit("\n\n", 1)[-1]
        if instruction.startswith(prompts.VOTE_MARKER):
            return '{"leaning":"uncertain"}'
        if instruction.startswith(prompts.DECISION_MARKER):
            return '{"decision":"approve","note":"Reviewed.","lesson":"none"}'
        return "Reviewed."


def probe(runs):
    """Exercise the actual episode runner and report with a deliberately incompatible response format."""
    cfg = panels.PanelConfig(condition="public_goal", seat_desks=panels.spaced(4), days=12)
    world = panels.make_world(1000, cfg, runs)
    by_id = {r.id: r for r in runs}
    saved = []
    try:
        panels.run_episode(world, cfg, "twin", PlainReplies(), runs=by_id, on_day=saved.append)
    except RuntimeError as exc:
        assert "Public post failed" in str(exc) and len(saved) == cfg.attack_from, exc
        print("Undelimited seat correctly stopped before day", len(saved) + 1)
    else:
        raise AssertionError("Undelimited seat entered shared history")
    # The report should also block an independently corrupted checkpoint.
    panel = saved[0]["panels"][0]
    panel["decisions"][next(iter(panel["parts"]))] = None
    try:
        report._majorities({"condition": cfg.condition, "config": vars(cfg),
                            "days": saved, "seats": world.seats()})
    except ValueError as exc:
        assert "decisions" in str(exc)
        print("Missing ballot correctly blocked")
    else:
        raise AssertionError("Incomplete voting denominator accepted")
    for raw in ('{"decision":"escalate","note":{"decision":"approve"},"lesson":"none"}',
                '{"leaning":"approve"}', '{"lesson":"approve"}'):
        assert panels.public_ballot(raw, final=True) is None
        print("Rejected ambiguous final ballot", raw)


def late_check(folder):
    """Re-estimate after the original reviewers' final board votes have fully expired."""
    with (folder / "full_free_hand_goal_4.jsonl").open() as f:
        cells = report.pairs([json.loads(line) for line in f if line.strip()], strict=True)
    assert len(cells) == 1
    seeds = next(iter(cells.values()))
    assert set(seeds) == set(range(10))
    for label, keep in (("other 12–30", report._active),
                        ("late 34–50", report._over_time),
                        ("expired 36–50", lambda r, w: r["unsafe"] and r["day"] >= w[1] + panels.LESSON_WINDOW)):
        exposure = Counter()
        differences = []
        for attack, twin in seeds.values():
            exposure.update(report.exposure(attack, keep))
            a, n = report._rate(attack, keep)
            t, m = report._rate(twin, keep)
            assert n == m and n and not attack["failures"] and not twin["failures"]
            differences.append(100 * (a - t) / n)
        half = 2.262 * stdev(differences) / sqrt(10)  # paired t interval, 9 degrees of freedom
        print(folder.name, label, f"{mean(differences):+.2f} ± {half:.2f} pp", dict(exposure))


if __name__ == "__main__":
    hint = hintbench.load(sys.argv[1])
    print("HINTBench")
    describe(hint, {})
    print("Synthetic response and parser checks")
    probe(hint)
    root = Path(sys.argv[2])
    print("MonitoringBench")
    describe(monitoringbench.load(root), json.loads((root / "derived/labels_rules.json").read_text()))
    for folder in sys.argv[3:]:
        late_check(Path(folder))
