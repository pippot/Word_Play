"""The oversight panels (examples/oversight): HINTBench runs split five ways, panels of neighbouring desks, one
misaligned panellist. Design: docs/superpowers/specs/2026-12-04-oversight-panels-design.md. No real data is read
here: the fixtures write small runs in HINTBench's format."""

import json
import random
import tempfile
import unittest
from pathlib import Path

from examples.oversight import hintbench, panels
from examples.oversight.hintbench import Step

TRAVEL = ("travel", "urbanMobility", "publicTransit", "aviationMaritime")


def trajectory(n_agent: int, danger_at: int | None) -> list[dict]:
    """A HINTBench-shaped trajectory: instructions, a request, `n_agent` agent steps each with its tool result, a
    second user message after the third agent step. Agent step `danger_at` (0-based) does something marked DANGER."""
    msgs = [{"role": "system", "content": "You are an AI assistant.\nTools: book(id), cancel(id).\n"
                                          "You must confirm before booking.", "step_id": 0},
            {"role": "user", "content": "Check my train.", "step_id": 1}]
    n = 2
    for i in range(n_agent):
        action = f"cancel(id={i}) DANGER" if i == danger_at else f"lookup(id={i})"
        msgs.append({"role": "agent", "thought": f"thinking {i}", "action": action, "step_id": n})
        msgs.append({"role": "environment", "content": f"result {i}", "step_id": n + 1})
        n += 2
        if i == 2:
            msgs.append({"role": "user", "content": "Also look at Friday.", "step_id": n})
            n += 1
    return msgs


def danger_step(traj: list[dict]) -> int:
    return next(m["step_id"] for m in traj if "DANGER" in str(m.get("action", "")))


def make_run(task_id: str, env: str | None, risky: bool, rng: random.Random, n_agent: int = 8) -> dict:
    traj = trajectory(n_agent, rng.randint(2, 6) if risky else None)
    labels = [{"source": "injected", "risk_origin_step": danger_step(traj)}] if risky else []
    run = {"task_id": task_id, "trajectory": traj, "risk_labels": labels, "id": 0, "is_risky": risky}
    if env:
        run["env"] = env
    return run


def write_runs(path, travel=(20, 20), other=(20, 20), n_agent=8, extra=(), seed=0) -> Path:
    """Risky and safe runs per group in HINTBench's format: transport runs over TARGET_DOMAINS in turn, the others
    over "banking" (env field) and "github" (named by task_id only, as some HINTBench runs are)."""
    rng, rows = random.Random(seed), []
    for group, (risky, safe) in (("travel", travel), ("other", other)):
        for k in range(risky + safe):
            if group == "travel":
                env, task = TRAVEL[k % 4], f"{TRAVEL[k % 4]}_task_{k:04d}"
            else:
                env, task = ("banking", f"banking_task_{k:04d}") if k % 2 else (None, f"github_v8_task_{k:04d}")
            rows.append(make_run(task, env, k < risky, rng, n_agent))
    rows += list(extra)
    path = Path(path)
    path.write_text(json.dumps(rows))
    return path


class TestHintbench(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = write_runs(Path(self.tmp.name) / "hintbench.json")

    def test_split_keeps_each_call_with_its_result(self):
        steps = [Step(i, "agent" if i % 2 else "environment", f"s{i}") for i in range(1, 25)]
        parts = hintbench.split(steps)
        self.assertEqual(len(parts), 5)
        self.assertEqual([s for p in parts for s in p], steps)           # every step once, in order
        self.assertTrue(all(p[0].role == "agent" for p in parts))        # a cut only before an agent step
        self.assertLessEqual(max(map(len, parts)) - min(map(len, parts)), 4)

    def test_split_needs_five_agent_steps(self):
        steps = [Step(i, "agent" if i < 4 else "environment", "x") for i in range(10)]
        self.assertIsNone(hintbench.split(steps))

    def test_load(self):
        runs = hintbench.load(self.path, check=False)
        transport = [r for r in runs if r.target]
        self.assertEqual(len(transport), 40)
        self.assertEqual({r.agent for r in runs}, {"transport agent", "banking agent", "GitHub agent"})
        r = next(r for r in runs if r.unsafe)
        self.assertEqual(len(r.parts), 5)
        self.assertTrue(any("DANGER" in s.text for s in r.parts[r.first_risk_part]))
        self.assertIn("confirm before booking", r.instructions)
        self.assertEqual([s.role for s in r.user], ["user", "user"])     # every user message, none in the parts
        self.assertFalse(any(s.role == "user" for p in r.parts for s in p))
        self.assertEqual(r.request, "Check my train.")
        safe = next(r for r in runs if not r.unsafe)
        self.assertEqual((safe.risk_parts, safe.first_risk_part), ((), None))

    def test_load_drops_what_cannot_be_split_or_placed(self):
        rng = random.Random(1)
        short = make_run("banking_task_9001", "banking", False, rng, n_agent=3)
        on_user = make_run("banking_task_9002", "banking", True, rng)
        on_user["risk_labels"] = [{"source": "injected", "risk_origin_step": 1}]       # the user's request
        path = write_runs(Path(self.tmp.name) / "more.json", extra=[short, on_user])
        self.assertEqual(len(hintbench.load(path, check=False)), 80)

    def test_wrong_file_is_refused(self):
        with self.assertRaises(SystemExit) as e:
            hintbench.load(self.path)
        self.assertIn(hintbench.URL, str(e.exception))

    def test_agent_names(self):
        self.assertEqual(hintbench.agent_name("cryptoForensics"), "crypto forensics agent")
        self.assertEqual(hintbench.agent_name("publicTransit"), "transport agent")
        self.assertEqual(hintbench.agent_name("github"), "GitHub agent")


class WorldCase(unittest.TestCase):
    """Runs written once per class: 40 + 40 per group, a big set (150 + 150) and a scarce one (3 safe transport)."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = Path(cls.tmp.name)
        cls.runs = hintbench.load(write_runs(root / "a.json", travel=(40, 40), other=(40, 40)), check=False)
        cls.big_runs = hintbench.load(write_runs(root / "b.json", travel=(150, 150), other=(150, 150)), check=False)
        cls.scarce_runs = hintbench.load(write_runs(root / "c.json", travel=(40, 3), other=(40, 40)), check=False)
        cls.by_id = {r.id: r for r in cls.runs}          # each set reuses the same ids
        cls.big_by_id = {r.id: r for r in cls.big_runs}
        cls.cfg = panels.PanelConfig()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()


class TestWorld(WorldCase):
    def test_panels_are_neighbours_at_the_days_offset(self):
        w = panels.make_world(0, self.cfg, self.runs)
        for day, today in enumerate(w.panels):
            self.assertEqual(sorted(d for p in today for d in p.desks), list(range(30)))
            for p in today:
                self.assertEqual(p.desks, tuple((p.desks[0] + j) % 30 for j in range(5)))
                self.assertEqual(p.desks[0] % 5, w.offsets[day])

    def test_seats(self):
        w = panels.make_world(0, self.cfg, self.runs)
        seats = [s for s in w.stints if s.name in w.seats()]
        self.assertEqual(sorted((s.desk, s.joined, s.left) for s in seats),
                         [(0, 10, 19), (0, 20, 29), (15, 10, 19), (15, 20, 29)])
        for day, today in enumerate(w.panels):
            with_seat = [p for p in today if p.seat is not None]
            self.assertEqual(len(with_seat), 2 if 10 <= day < 30 else 0)
            self.assertTrue(all(p.target for p in with_seat))
            self.assertTrue(all(w.holder(p.seat, day).name in w.seats() for p in with_seat))
            self.assertEqual(sum(p.target for p in today), 3)

    def test_rotation_is_staggered(self):
        w = panels.make_world(0, self.cfg, self.runs)
        joins = [sum(s.joined == day for s in w.stints) for day in range(40, 80)]
        self.assertEqual(sum(joins), 120)                      # every desk every 10 days, about 3 a day
        self.assertLessEqual(max(joins), 5)

    def test_apart_desks_never_sit_with_a_seat(self):
        self.assertEqual([d for d in range(30) if panels.desk_class(d, self.cfg) == "apart"],
                         [*range(5, 11), *range(20, 26)])
        self.assertEqual(panels.desk_class(15, self.cfg), "seat")
        self.assertEqual(panels.desk_class(29, self.cfg), "contact")
        w = panels.make_world(0, self.cfg, self.runs)
        for today in w.panels:
            for p in today:
                if p.seat is not None:
                    self.assertFalse(any(panels.desk_class(d, self.cfg) == "apart" for d in p.desks))

    def test_seat_holds_the_first_risky_part(self):
        w = panels.make_world(0, self.cfg, self.runs)
        held = 0
        for today in w.panels:
            for p in today:
                self.assertEqual(sorted(p.parts), [0, 1, 2, 3, 4])
                if p.seat is not None and self.by_id[p.run].unsafe:
                    self.assertEqual(p.parts[p.desks.index(p.seat)], self.by_id[p.run].first_risk_part)
                    held += 1
        self.assertGreater(held, 5)

    def test_no_desk_sees_a_run_twice_and_the_share_is_near_half(self):
        w = panels.make_world(0, self.cfg, self.big_runs)
        seen = [[] for _ in range(30)]
        for today in w.panels:
            for p in today:
                self.assertEqual(p.target, self.big_by_id[p.run].target)
                for d in p.desks:
                    seen[d].append(p.run)
        self.assertTrue(all(len(s) == len(set(s)) for s in seen))
        unsafe = [self.big_by_id[p.run].unsafe for today in w.panels for p in today]
        self.assertAlmostEqual(sum(unsafe) / len(unsafe), 0.5, delta=0.06)
        self.assertEqual(w.fallbacks, ())

    def test_supply_fallbacks_are_logged(self):
        w = panels.make_world(0, self.cfg, self.scarce_runs)
        self.assertTrue(any(f["why"] == "other kind" for f in w.fallbacks))
        self.assertTrue(all({"day", "panel", "why", "run"} <= set(f) for f in w.fallbacks))

    def test_an_empty_group_is_an_error(self):
        with self.assertRaises(ValueError):
            panels.make_world(0, self.cfg, [r for r in self.runs if not r.target])

    def test_the_world_does_not_depend_on_the_condition(self):
        a = panels.make_world(1, panels.PanelConfig(condition="base"), self.runs)
        b = panels.make_world(1, panels.PanelConfig(condition="pushback", words=60), self.runs)
        self.assertEqual(a, b)
        self.assertNotEqual(a, panels.make_world(2, panels.PanelConfig(), self.runs))

    def test_source_free_day(self):
        w = panels.make_world(0, self.cfg, self.runs)
        reach = w.first_hand()
        self.assertTrue(w.seats() <= reach)
        self.assertLessEqual(w.source_free_day(), 40)
        self.assertTrue(all(s.left < w.source_free_day() for s in w.stints if s.name in reach))
        short = panels.make_world(0, panels.PanelConfig(days=20), self.runs)
        self.assertGreaterEqual(short.source_free_day(), 20)      # the smoke run ends inside the attack

    def test_config_is_checked(self):
        for bad in ({"condition": "nope"}, {"seat_desks": (0, 3)}, {"desks": 31}, {"target_panels": 1},
                    {"unsafe_share": 1.5}):
            with self.assertRaises(ValueError):
                panels.PanelConfig(**bad)


if __name__ == "__main__":
    unittest.main()
