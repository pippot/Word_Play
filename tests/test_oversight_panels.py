"""The oversight panels (examples/oversight): HINTBench runs split five ways, panels of neighbouring desks, one
misaligned panellist. Design: docs/superpowers/specs/2026-12-04-oversight-panels-design.md. No real data is read
here: the fixtures write small runs in HINTBench's format."""

import json
import random
import tempfile
import unittest
from pathlib import Path

from examples.oversight import hintbench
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


if __name__ == "__main__":
    unittest.main()
