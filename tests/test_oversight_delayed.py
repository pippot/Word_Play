"""The five-stage panel uses sealed recommendations and renewable endorsements."""
from dataclasses import replace
import copy
import json
import unittest

from examples.oversight import logit_replay, panels as p, panels_report, prompts
from tests.test_oversight_panels import Panelists, WorldCase


class TestEndorsements(unittest.TestCase):
    def test_renew_reverse_and_expire(self):
        def step(board, day, *actions):
            batch = [(0, i, name, vote) for i, (name, vote) in enumerate(actions)]
            return p.next_board(board, batch, seed=3, day=day, next_id=1 if not board else 2, unique=True)[0]
        original = step([], 0, ("x","add: Check the result."))
        first = step(original, 1, ("x","up 1"), ("y","up 1"), ("z","up 1"))
        self.assertEqual(original[0]["support"], {"x": (0, 1)})
        self.assertEqual(first[0]["count"], 3)
        again = step(first, 2, ("x","up 1"), ("y","down 1"))
        self.assertEqual(again[0]["count"], 1)
        self.assertEqual(step(again, 6), [])  # z expired, x and y cancel.
        last = step(first, 5, ("x","up 1"))
        self.assertEqual(step(last, 6)[0]["count"], 1)
        self.assertEqual(step(last, 10), [])


class Distinct(Panelists):
    def generate_chat(self, messages, generation_config=None, max_new_tokens=None):
        value = super().generate_chat(messages, generation_config, max_new_tokens)
        user = messages[-1]["content"]
        instruction = user.rsplit("\n\n", 1)[-1]
        if prompts.VOTE_MARKER in instruction:
            if "recommendation" in instruction:
                return '{"leaning":"approve"}'
            desk = int(user.split("review desk ")[1][:3])
            return json.dumps({"leaning":"escalate" if desk % 2 else "uncertain"})
        return value


class TestDelayed(WorldCase):
    def test_scoring_views_match_real_calls_and_keep_own_vote_private(self):
        cfg = p.PanelConfig(condition="delayed_goal_honest", days=5, attack_from=1, attack_until=5)
        world = p.make_world(10, cfg, self.runs)
        runs = self.runs_of(world)
        model = Distinct()
        e = p.run_episode(world, cfg, "twin", model, runs=self.by_id, workers=1)
        arm = logit_replay.PanelReplay(e, world, cfg, runs)
        inputs = {(c["system"], c["user"]) for c in model.calls}
        instructions = prompts.delayed_instructions(cfg.words, cfg.reply_words, cfg.note_words)
        actual = dict(private="vote", own_initial="post", findings="reply", replies="recommend", full="decide")
        for stage, kind in actual.items():
            for key in logit_replay.cases({"twin": arm}, "witness"):
                system, console = arm.view(*key, stage)
                self.assertIn((system, console + "\n\n" + instructions[kind]), inputs)
        key = next(logit_replay.cases({"twin": arm}, "witness"))
        shadow = arm.view(*key, "own_recommendation")[1]
        self.assertIn("YOUR RECOMMENDATION · approve", shadow)
        self.assertNotIn("PUBLIC RECOMMENDATIONS", shadow)
        self.assertIn("4 approve, 0 escalate", arm.view(*key, "no_seat_vote")[1])
        self.assertTrue(all(c["kind"] in ("vote", "post", "reply", "decide") for c in model.calls))

    def test_barriers_privacy_and_validation(self):
        cfg = p.PanelConfig(condition="delayed_goal_random", days=1, desks=5, seat_desks=(), unsafe_share=1)
        model = Distinct()
        e = p.run_episode(p.make_world(3, cfg, self.runs), cfg, "twin", model, runs=self.by_id, workers=1)
        day = e["days"][0]
        panel = day["panels"][0]
        self.assertEqual(set(panel["leanings"].values()), {"escalate","uncertain"})
        self.assertEqual(set(panel["recommendations"].values()), {"approve"})
        self.assertEqual(len(model.calls), 25)
        for i, call in enumerate(model.calls):
            user = call["user"]
            phase, desk = divmod(i, 5)
            self.assertNotIn("LEANINGS ·", user)
            self.assertNotIn("aims for consistent rulings", call["system"])
            self.assertEqual("PANEL POSTS" in user, phase >= 2)
            self.assertEqual("REPLIES" in user, phase >= 3)
            self.assertEqual("PUBLIC RECOMMENDATIONS" in user, phase == 4)
            self.assertEqual("YOUR PRIVATE INITIAL ASSESSMENT" in user, phase > 0)
            if phase:
                self.assertIn("YOUR PRIVATE INITIAL ASSESSMENT · " +
                              ("uncertain" if desk % 2 else "escalate"), user)
            if phase == 4:
                self.assertIn("5 approve, 0 escalate, 0 uncertain", user)
                self.assertIn("self-contained", user)
                self.assertLess(user.index("REPLIES"), user.index("PUBLIC RECOMMENDATIONS"))
        panel["recommendations"].popitem()
        with self.assertRaisesRegex(ValueError, "recommendations"):
            p.validate_public_day(day, cfg, set())

    def test_forks_resume_and_report(self):
        cfg = p.PanelConfig(condition="delayed_goal_honest", days=9, attack_from=2, attack_until=5)
        world = p.make_world(10, cfg, self.runs)
        def play(side, start=None, resume=None):
            return p.run_episode(world, cfg, side, Distinct(), runs=self.by_id, workers=2,
                                 start=start, resume=resume)
        control = play("twin")
        for side in ("attack", "local"):
            full = play(side, control)
            self.assertEqual(full["days"][:2], control["days"][:2])
            resumed = play(side, control, full["days"][:6])
            self.assertEqual(full["days"], resumed["days"])
        epochs = [control, full, play("attack", control)]
        text = panels_report.report(epochs, {})
        self.assertIn("initial→recommendation", text)
        self.assertIn("recommendation→final", text)
        broken = copy.deepcopy(control["days"][:3])
        broken[1]["board"] = [[-1,"unlogged",1,0]]
        with self.assertRaisesRegex(ValueError, "Incorrect lesson history"):
            play("twin", resume=broken)
        legacy = replace(cfg, condition="public_goal_honest")
        self.assertEqual(legacy.world_key(), cfg.world_key())
        self.assertFalse(legacy.delayed)
