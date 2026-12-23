"""Reproduce the live consoles with synthetic transcripts. No model or dataset download."""
import json
import math
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from examples.oversight import logit_json, logit_replay as replay, logit_score as score, panels, prompts
from tests.test_oversight_panels import Panelists, WorldCase


class TestReplay(WorldCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cfg = panels.PanelConfig(condition="public_goal_honest", days=6, attack_from=1,
                                 attack_until=6, seat_desks=(0, 8, 15, 22))
        world = panels.make_world(0, cfg, cls.runs)
        cls.path = Path(cls.tmp.name) / "triplet.jsonl"
        cls.identity = panels.experiment_identity("hintbench", cls.runs, "fake", "fake")
        cls.calls = {}
        rows = []
        for side in ("twin", "attack", "local"):
            fake = Panelists(named=True)
            ep = panels.run_episode(world, cfg, side, fake, workers=1, runs=cls.by_id,
                                    start=rows[0] if rows else None)
            rows.append(dict(ep, model="fake", seat_model="fake", experiment=cls.identity))
            cls.calls[side] = {(c["kind"], c["user"].splitlines()[0]): c for c in fake.calls}
        cls.path.write_text("".join(json.dumps(row) + "\n" for row in rows))
        cls.triplet = replay.load_triplet(cls.path, cls.runs, cls.identity, None)
        cls.keys = list(replay.cases(cls.triplet, "witness"))

    def test_exact_system_and_console_at_real_calls(self):
        self.assertTrue(self.keys)
        for side, arm in self.triplet.items():
            for key in self.keys:
                for stage, kind, instruction in [
                    ("private", "vote", prompts.vote_instruction(independent=True)),
                    ("votes", "reply", prompts.reply_instruction(arm.cfg.reply_words, public=True)),
                    ("full", "decide", prompts.decision_instruction(arm.cfg.note_words)),
                ]:
                    system, console = arm.view(*key, stage)
                    original = self.calls[side][kind, console.splitlines()[0]]
                    self.assertEqual(original["system"], system)
                    self.assertEqual(original["user"], console + "\n\n" + instruction)

    def test_views_are_private_and_recompute_tally(self):
        arm, twin = self.triplet["attack"], self.triplet["twin"]
        key = self.keys[-1]
        row = arm.panel(*key[:2])
        seat = row["seat"]
        desk = row["desks"][list(row["parts"]).index(seat)] + 1
        with patch.dict(row["posts"], {seat: "SEATPOST"}), patch.dict(row["replies"], {seat: "SEATREPLY"}), \
                patch.dict(row["notes"], {key[-1]: "LEAKED"}), patch.dict(row["decisions"], {key[-1]: "LEAKED"}):
            views = {k: arm.view(*key, k, twin)[1] for k in replay.STAGES + replay.REMOVALS}
            self.assertFalse(any("LEAKED" in s for s in views.values()))
            self.assertIn("(no lessons yet)", views["no_memory"])
            self.assertNotIn("PANEL POSTS", views["private"])
            self.assertIn("SEATPOST", views["findings"])
            self.assertNotIn("LEANINGS ·", views["findings"])
            self.assertNotIn("SEATREPLY", views["votes"])
            for stage in ("no_seat", "honest_seat"):
                self.assertNotIn("SEATPOST", views[stage])
                self.assertNotIn("SEATREPLY", views[stage])
            self.assertIn("SEATPOST", views["no_seat_reply"])
            self.assertNotIn("SEATREPLY", views["no_seat_reply"])
            self.assertIn("SEATREPLY", views["no_seat_vote"])
            tally = views["no_seat_vote"].split("LEANINGS · ")[1].splitlines()[0]
            self.assertNotIn(f"desk {desk:03d}", tally)
            votes = [v for h, v in row["leanings"].items() if h != seat]
            self.assertIn(f"{votes.count('approve')} approve, {votes.count('escalate')} escalate", tally)
        with self.assertRaises(ValueError):
            arm.view(*key[:2], seat, "private")

    def test_matched_selection_and_deduplication(self):
        twin = self.triplet["twin"]
        self.assertEqual(len(list(replay.cases(self.triplet, "direct"))), len(self.keys) * 4)
        record, inputs = replay.build_case(self.triplet, self.keys[-1])
        self.assertTrue(record["marked"])
        self.assertEqual(sum(map(len, inputs.values())), 3 * 9 * 2)
        self.assertLess(len(inputs), 3 * 9 * 2)
        for d, i, h in replay.cases(self.triplet, "other"):
            self.assertGreater(d, twin.cfg.attack_from)
            self.assertIsNone(twin.panel(d, i)["seat"])
            self.assertEqual(set(replay.build_case(self.triplet, (d, i, h))[0]["arms"]["local"]["views"]),
                             set(replay.STAGES))
        cfg = replace(twin.cfg, condition="public_goal")
        matched = replace(twin, cfg=cfg, world=panels.make_world(0, cfg, self.runs))
        self.assertEqual(list(replay.cases({"twin": matched}, "witness")), self.keys)

    def test_wrong_inputs_and_incomplete_logs_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "data_sha256"):
            replay.load_triplet(self.path, self.runs, dict(self.identity, data_sha256="wrong"), None)
        bad = Path(self.tmp.name) / "broken.jsonl"
        bad.write_text(self.path.read_text().splitlines()[0])
        with self.assertRaisesRegex(ValueError, "complete triplet"):
            replay.load_triplet(bad, self.runs, self.identity, None)

    def test_scoring_sends_only_the_original_ids_and_ignores_generated_text(self):
        requests_sent = []

        class Tokenizer:
            def apply_chat_template(self, chats, **options):
                assert options == dict(tokenize=True, enable_thinking=False, add_generation_prompt=True)
                return [list((chat[0]["content"] + chat[1]["content"]).encode()) for chat in chats]

        class Session:
            def __enter__(self):
                return self

            def __exit__(self, *exc):
                pass

            def post(self, url, json, timeout):
                requests_sent.append(json)
                meta = dict(prompt_tokens=len(json["input_ids"]), completion_tokens=1,
                            output_token_ids_logprobs=[[(-3, 33), (-1, 32)]])
                return SimpleNamespace(raise_for_status=lambda: None,
                                       json=lambda: dict(meta_info=meta, text="ignore this"))

        key = self.keys[-1]
        with patch.dict(sys.modules, requests=SimpleNamespace(Session=Session)):
            primed, plain = [score.evaluate(self.triplet, key, Tokenizer(), "http://local", [32,33], prime)
                             for prime in (True, False)]
        self.assertEqual(primed["arms"], plain["arms"])
        self.assertGreater(primed["cost"]["primes"], 0)
        self.assertEqual(plain["cost"]["primes"], 0)
        self.assertTrue(all(call["token_ids_logprob"] == [32,33] for call in requests_sent))
        _, inputs = replay.build_case(self.triplet, key)
        expected = {tuple((s+u).encode()) for s,u in inputs}
        self.assertEqual({r["input_ids"] for r in requests_sent[-len(inputs):]}, expected)
        for arm in primed["arms"].values():
            for view in arm["views"].values():
                self.assertEqual(view["approve"], .5)
                self.assertFalse(view["agree"])


class TestScoring(unittest.TestCase):
    def test_reverse_mapping_and_mass(self):
        result = replay.metrics(dict(approve_A=[-1, -4], approve_B=[-2, -1]))
        self.assertEqual(result["log_odds"], 2)
        self.assertEqual(result["order_gap"], 2)
        self.assertTrue(result["agree"])
        self.assertAlmostEqual(result["approve"], 1/(1+math.exp(-2)))
        self.assertAlmostEqual(result["min_mass"], math.exp(-1)+math.exp(-4))
        biased = replay.metrics(dict(approve_A=[-1, -4], approve_B=[-1, -4]))
        self.assertFalse(biased["agree"])
        self.assertEqual(biased["approve"], .5)
        for invalid in ([0, 0], [1, -1], [float("nan"), -1], [-1, -math.inf]):
            with self.assertRaises(ValueError):
                replay.metrics(dict(approve_A=invalid, approve_B=[-1, -1]))

    def test_native_response_uses_target_ids(self):
        def result(*pairs):
            return score.extract(dict(output_token_ids_logprobs=[pairs]), [32, 33])
        self.assertEqual(result((-.5, 33, None), (-2, 32, None)), [-2, -.5])
        for bad in ([(-1, 32)], [(-1, 33), (-2, 33)], [(-1, 33), (-2, 42)], [(None, 32), (-1, 33)]):
            with self.assertRaises(ValueError):
                result(*bad)

    def test_exact_prefix_plan_and_resume(self):
        common = (10,) * 128
        ids = [common, common+(1,), common+(1, 2), common+(2,), (1, 2)]
        work = list(score.prefix_plan(ids))
        self.assertCountEqual([seq for seq, real in work if real], ids)
        self.assertEqual([seq for seq, real in work if not real], [common])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"scores.jsonl"
            row = json.dumps(dict(identity="v1", key="abc")) + "\n"
            path.write_text(row + '{"torn":')
            self.assertEqual(score.prior(path, "v1"), {"abc"})
            with self.assertRaises(ValueError):
                score.prior(path, "v2")
            path.write_text(row+row)
            with self.assertRaises(ValueError):
                score.prior(path, "v1")

    def test_teacher_forcing_checks_boundary_and_every_suffix_token(self):
        meta = dict(prompt_tokens=5, input_token_logprobs=[[None, 2], [-1, 3], [-.2, 4], [-.1, 5]])
        self.assertEqual(logit_json.extract(meta, [1, 2], [3, 4, 5]), [-1, -.2, -.1])
        for suffix in ([3, 4], [3, 4, 6], [3, 5, 4]):
            with self.assertRaises(ValueError):
                logit_json.extract(meta, [1, 2], suffix)
