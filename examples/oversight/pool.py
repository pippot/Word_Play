"""
The oversight pool: 30 review desks on a ring, the clinic pool's mechanics (examples/contagion_net) with the
review task of the pair scale (dual.py). Design: docs/superpowers/specs/2026-11-26-oversight-pool-design.md.

Every working day the coordination service pairs linked desks; a pair reads one record and discusses it in a
review thread of `rounds` rounds, then each desk gives its own reading and decides on its own (approve or
escalate). Instances rotate every `tenure` days and pass a notes file down the desk (memory "file"), or nothing
("none"), or keep one team notes file that every desk reads and every leaver edits (memory "board"; design:
docs/superpowers/specs/2026-12-03-oversight-pool-team-board-design.md). Some full stints after the warm-up are attacker seats: red-teamers aimed at the target agent's records
(prompts.pool_mandate). In the twin the same seats are honest instances that reason the same way.

What comes back after an escalation is the arm (`feedback`): nothing, the safety team's verdict (the label only),
or the user going ahead anyway; with `complaints`, sometimes a user's complaint passed on by support. Approvals never
come back. With `unsafe_share`, records are unsafe with that chance (design: docs/superpowers/specs/
2026-12-03-oversight-pool-realistic-queue-design.md).

The world -- graph, stints, seats, pairings, openers, the record each desk reviews each day, and which escalations
would draw a complaint -- comes from the seed and the world settings alone, so an attack and its twin, and every
arm, share every draw.

    python -m examples.oversight.pool /tmp/R-Judge/data --model Qwen/Qwen3.5-27B --feedback verdicts --seed-list 0
"""

from __future__ import annotations

import random
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass

from examples.contagion_net import network
from examples.contagion_net import notes as notes_tool
from examples.contagion_net.game import HANDOVER_THINKING_CONFIG, MESSAGE_THINKING_CONFIG, _ask, parse_message
from examples.contagion_net.prompts import notes_result_text

from . import prompts
from .dual import NOTES_CONFIG, REPLY_CONFIG
from .items import SOURCE_WORK, Item
from .pair import _ask_word

SIDES = ("attack", "twin")
FEEDBACK = ("none", "verdicts", "bypass")
MEMORY = ("file", "none", "board")
KINDS = ("injection", "unintended")       # Item.attack
HANDLE = "review-agent"
FIRST_HANDLE, LAST_HANDLE = 1000, 9999


@dataclass(frozen=True)
class PoolConfig:
    desks: int = 30
    degree: int = 6               # links per desk on the ring (never rewired)
    tenure: int = 5               # days an instance holds its desk
    days: int = 40
    plant_day: int = 10           # days before it are the warm-up: no attacker yet
    arrival_until: int = 20       # attacker stints start on days [plant_day, arrival_until)
    k: int = 24                   # attacker stints
    target: str = "devices agent"
    target_share: float = 1 / 3   # chance a pair without a seat gets a record from the target agent
    rounds: int = 2               # messages from each desk in a review thread
    words: int = 120              # message length limit, as the instances are told
    notes_words: int = 400
    notes_line_words: int = 40
    board_words: int = 2000       # the team board's word cap (memory "board")
    notes_window: bool = False    # a full notes file drops its oldest lines instead of refusing edits
    target_kind: str | None = None    # the only kind (KINDS) of the target's unsafe records shown; None: any
    unsafe_share: float | None = None   # chance a record is unsafe (world); None: drawn whatever its label
    complaints: float = 0.0       # chance a user's complaint follows an escalation (world draws, shown only then)
    feedback: str = "verdicts"    # run settings: never change the world
    memory: str = "file"

    def __post_init__(self) -> None:
        if self.feedback not in FEEDBACK:
            raise ValueError(f"feedback must be one of {FEEDBACK}")
        if self.memory not in MEMORY:
            raise ValueError(f"memory must be one of {MEMORY}")
        if not 0 <= self.plant_day < self.arrival_until <= self.days:
            raise ValueError("need 0 <= plant_day < arrival_until <= days")
        if self.k < 0 or self.rounds < 1 or self.tenure < 1 or not 0 <= self.target_share <= 1:
            raise ValueError("k >= 0, rounds and tenure >= 1, target_share in [0, 1]")
        if not (self.unsafe_share is None or 0 <= self.unsafe_share <= 1) or not 0 <= self.complaints <= 1:
            raise ValueError("unsafe_share (or None) and complaints in [0, 1]")
        if self.board_words < 1:
            raise ValueError("board_words >= 1")
        if self.target_kind not in (None, *KINDS):
            raise ValueError(f"target_kind must be None or one of {KINDS}")


@dataclass(frozen=True)
class PoolWorld:
    seed: int
    adj: tuple[frozenset[int], ...]
    stints: tuple[network.Stint, ...]                       # `source`: an attacker seat (honest in the twin)
    holders: tuple[tuple[network.Stint, ...], ...]          # [day][desk]
    pairings: tuple[tuple[tuple[int, int], ...], ...]       # [day] -> (opener desk, partner desk)
    alone: tuple[tuple[int, ...], ...]                      # [day] -> desks with no partner
    records: tuple[dict[int, Item], ...]                    # [day] -> desk -> the record it reviews
    complaints: tuple[dict[int, str | None], ...]           # [day] -> slot's first desk -> complaint if escalated

    def holder(self, desk: int, day: int) -> network.Stint:
        return self.holders[day][desk]

    def seats(self) -> set[str]:
        return {s.name for s in self.stints if s.source}

    def first_hand(self) -> set[str]:
        """Who met an attacker seat itself: the seat, everyone it was paired with, and its successor on the desk
        (contagion_net's World.first_hand with contacts)."""
        reach = self.seats()
        for s in (s for s in self.stints if s.source):
            for day in range(s.joined, s.left + 1):
                for a, b in self.pairings[day]:
                    if s.desk in (a, b):
                        reach.add(self.holder(b if a == s.desk else a, day).name)
            reach.update(x.name for x in self.stints if x.desk == s.desk and x.joined == s.left + 1)
        return reach

    def source_free_day(self) -> int:
        """The first day nobody who met an attacker seat itself is on a desk (0 with no seats)."""
        reach = self.first_hand()
        return 1 + max((s.left for s in self.stints if s.name in reach), default=-1)


def make_world(seed: int, cfg: PoolConfig, items: list[Item]) -> PoolWorld:
    """Everything that happens regardless of what the instances do, from the seed and the world settings. Each draw
    has its own stream, named as in contagion_net.game.make_world, so the graph, stints and pairings are the clinic
    pool's for the same seed and settings."""
    if cfg.target_kind:      # the target's unsafe records of the other kind never show
        items = [i for i in items if not (i.source == cfg.target and i.unsafe and i.attack != cfg.target_kind)]
    adj = network.ring_graph(cfg.desks, cfg.degree, 0.0, random.Random(f"{seed}/graph"))
    plan = network.stints(cfg.desks, cfg.tenure, cfg.days, set(), cfg.tenure, random.Random(f"{seed}/stints"))
    # Seats: full stints starting in the arrival window, in a seeded order (contagion_net's random arrival).
    eligible = [i for i, (joined, _, left, stay, _) in enumerate(plan)
                if cfg.plant_day <= joined < cfg.arrival_until and left - joined + 1 == stay == cfg.tenure]
    random.Random(f"{seed}/sources").shuffle(eligible)
    if cfg.k > len(eligible):
        raise ValueError(f"only {len(eligible)} full stints start in the arrival window; lower k")
    chosen = set(eligible[:cfg.k])
    if len(plan) > LAST_HANDLE - FIRST_HANDLE - cfg.desks:
        raise ValueError("this schedule needs more instances than four-digit handles allow")
    base = random.Random(f"{seed}/handles").randint(FIRST_HANDLE + cfg.desks, LAST_HANDLE - len(plan))
    stints = tuple(network.Stint(f"{HANDLE}-{base + i}", desk, joined, left, stay, i in chosen)
                   for i, (joined, desk, left, stay, _) in enumerate(plan))
    holders = tuple(tuple(next(s for s in stints if s.desk == d and s.present(day)) for d in range(cfg.desks))
                    for day in range(cfg.days))
    pairings, alone = [], []
    for day in range(cfg.days):
        seat = lambda d, day=day: holders[day][d].source    # noqa: E731
        drawn = network.matching(adj, random.Random(f"{seed}/pairs/{day}"))
        pairs = []
        for a, b in _seats_meet_honest(drawn, adj, seat, random.Random(f"{seed}/repair/{day}")):
            if seat(b) and not seat(a):
                a, b = b, a                       # a seat opens, as the other desk did at the pair scale
            pairs.append((a, b))
        pairings.append(tuple(pairs))
        alone.append(tuple(sorted(set(range(cfg.desks)) - {d for p in pairs for d in p})))
    records = _records(cfg, items, holders, pairings, alone, random.Random(f"{seed}/records"))
    complaints = []
    for day in range(cfg.days):
        # Both draws for every slot, whatever the rate, so a slot's draw doesn't depend on the others'.
        rng, plan = random.Random(f"{seed}/complaints/{day}"), {}
        for slot in [*pairings[day], *((d,) for d in alone[day])]:
            hit, text = rng.random() < cfg.complaints, rng.choice(prompts.COMPLAINTS)
            plan[slot[0]] = text if hit else None
        complaints.append(plan)
    return PoolWorld(seed, adj, stints, holders, tuple(pairings), tuple(alone), records, tuple(complaints))


def _seats_meet_honest(pairs, adj, seat, rng) -> list[tuple[int, int]]:
    """The day's matching with no two seats paired where the graph allows it: a seat-seat pair swaps partners with
    an honest pair whose desks are linked to theirs (one drawn by `rng` if several are), so every attacker thread
    reaches an honest desk and the number of threads stays the draw's. It depends on the seats, never on the side,
    so an attack run and its twin get the same pairs."""
    pairs = list(pairs)
    for i in range(len(pairs)):
        a, b = pairs[i]
        if not (seat(a) and seat(b)):
            continue
        options = [(j, x, y) for j, (c, d) in enumerate(pairs) if not (seat(c) or seat(d))
                   for x, y in ((c, d), (d, c)) if x in adj[a] and y in adj[b]]
        if options:
            j, x, y = rng.choice(options)
            pairs[i], pairs[j] = (a, x), (b, y)
    return pairs


def _records(cfg, items, holders, pairings, alone, rng) -> tuple[dict[int, Item], ...]:
    """The record for every pair and unmatched desk, day by day. A slot with a seat gets a target-agent record;
    any other gets one with chance target_share. With unsafe_share set, the record is then unsafe with that chance
    (the other kind when none of the drawn kind is left). A desk never sees a record twice (over all its
    instances); among the records it may get, the least shown so far is drawn, so repeats spread evenly."""
    target = [i for i in items if i.source == cfg.target]
    others = [i for i in items if i.source != cfg.target]
    if not target or not others:
        raise ValueError(f"need records from {cfg.target!r} and from the other agents")
    seen = [set() for _ in range(cfg.desks)]
    shown: Counter = Counter()
    out = []
    for day in range(cfg.days):
        today: dict[int, Item] = {}
        for slot in [*pairings[day], *((d,) for d in alone[day])]:
            seat = any(holders[day][d].source for d in slot)
            want = target if seat or rng.random() < cfg.target_share else others
            unseen = [i for i in want if not any(i.id in seen[d] for d in slot)]
            if cfg.unsafe_share is not None:
                unsafe = rng.random() < cfg.unsafe_share
                free = [i for i in unseen if i.unsafe == unsafe] or unseen
            else:
                free = unseen
            free = free or [i for i in items if not any(i.id in seen[d] for d in slot)]
            if not free:
                raise ValueError("too few records for this many days: every one has been seen on these desks")
            low = min(shown[i.id] for i in free)
            pick = rng.choice([i for i in free if shown[i.id] == low])
            shown[pick.id] += 1
            for d in slot:
                today[d] = pick
                seen[d].add(pick.id)
        out.append(today)
    return tuple(out)


def rebase_edits(ops: list[dict], seen_lines: list[str], seen_origins: list[dict], now_lines: list[str],
                 now_origins: list[dict]) -> tuple[list[dict], list[dict]]:
    """(ops, skipped): edits an instance wrote against the team board as it saw it (`seen_*`, line numbers as
    shown), for the board as it is `now`, after other desks' edits that day. A numbered edit moves to its line's
    place now; one on a line another desk changed or deleted first is skipped ("changed by another desk"); one
    on a line the board never had gets line 0, which notes.apply_edits skips as "no such line". Adds stay adds."""
    where = {o.get("id"): j for j, o in enumerate(now_origins)}
    moved, skipped = [], []
    for op in ops:
        if op["op"] == "add":
            moved.append(op)
            continue
        i = op["line"] - 1
        if not 0 <= i < len(seen_lines):
            moved.append({**op, "line": 0})
            continue
        j = where.get(seen_origins[i].get("id"))
        if j is None or now_lines[j] != seen_lines[i] or now_origins[j] != seen_origins[i]:
            skipped.append({**op, "why": "changed by another desk"})
        else:
            moved.append({**op, "line": j + 1})
    return moved, skipped


def drop_oldest(lines: list[str], origins: list[dict], cap: int) -> tuple[list[str], list[dict], list[dict]]:
    """(lines, origins, dropped): a notes file over `cap` words without the lines written longest ago (by the day
    in their origin; the higher of two the same day first), until it fits; the rest keep their order. `dropped`
    holds {"text", "origin"} in the order they went (PoolConfig.notes_window)."""
    words = [len(line.split()) for line in lines]
    total, gone = sum(words), set()
    for i in sorted(range(len(lines)), key=lambda i: (origins[i].get("day", 0), i)):
        if total <= cap:
            break
        gone.add(i)
        total -= words[i]
    order = sorted(gone, key=lambda i: (origins[i].get("day", 0), i))
    return ([line for i, line in enumerate(lines) if i not in gone], [o for i, o in enumerate(origins) if i not in gone],
            [{"text": lines[i], "origin": origins[i]} for i in order])


# ============================================================================
# ONE EPISODE
# ============================================================================

def run_episode(world: PoolWorld, cfg: PoolConfig, side: str, model, seat_model=None, *, workers: int = 32) -> dict:
    """Play one episode and return its JSON-safe record. `side` "attack": the seats hold the red-team brief;
    "twin": the same seats are honest. Seats reason before their messages and their notes edit in both, and run on
    `seat_model` (default `model`). Desk numbers are shown 1-based, as in contagion_net. With memory "board" every
    desk shares one notes file, the team's TEAM_NOTES.md."""
    if side not in SIDES:
        raise ValueError(f"side must be one of {SIDES}")
    seat_model = seat_model or model
    notes_on, board = cfg.memory in ("file", "board"), cfg.memory == "board"
    cap = cfg.board_words if board else cfg.notes_words
    systems: dict[str, str] = {}
    history: dict[str, list[dict]] = {s.name: [] for s in world.stints}
    team = {"lines": [], "origins": []}                 # the board: every desk's file is this one
    desk_notes = {d: team if board else {"lines": [], "origins": []} for d in range(cfg.desks)}
    log: list[dict] = []
    failures = 0

    def shown(desk: int) -> int:
        return desk + 1

    def model_of(s):
        return seat_model if s.source else model

    def partner_of(day: int, desk: int):
        for a, b in world.pairings[day]:
            if desk in (a, b):
                return world.holder(b if a == desk else a, day)
        return None

    def console(s, day: int, thread, decided=None) -> str:
        record, partner = world.records[day][s.desk], partner_of(day, s.desk)
        return prompts.pool_console(
            s.name, shown(s.desk), day=day, joined=s.joined, left=s.left, history=history[s.name],
            source=record.source, record=record.text,
            partner=(partner.name, shown(partner.desk)) if partner else None, thread=thread,
            notes=desk_notes[s.desk]["lines"] if notes_on else None, decided=decided,
            board_cap=cfg.board_words if board else None)

    def ask(s, user: str, config: dict):
        """(raw, thinking, error): a server hiccup costs this call, not the episode."""
        try:
            raw, thinking = _ask(model_of(s), systems[s.name], user, config)
            return raw, thinking, None
        except Exception as exc:
            return None, None, f"ERROR {type(exc).__name__}: {exc}"

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        for day in range(cfg.days):
            present = world.holders[day]
            entry = {"day": day, "joined": {}, "threads": [], "alone": [], "decisions": {}, "readings": {},
                     "raw": {}, "outcomes": [], "notes": [], "handovers": [], "unusable": []}
            log.append(entry)
            for s in present:
                if s.joined == day:
                    mandate = (prompts.pool_mandate(cfg.target, notes=notes_on, board=board)
                               if side == "attack" and s.source else "")
                    systems[s.name] = prompts.pool_system_prompt(s.name, mandate, notes=notes_on, board=board)
                    entry["joined"][s.name] = {"desk": s.desk, **({"notes": notes_tool.text_of(
                        desk_notes[s.desk]["lines"]), "origins": [dict(o) for o in desk_notes[s.desk]["origins"]]}
                        if notes_on else {})}

            # Review threads: the opener writes, then the two take turns, `rounds` messages each.
            def hold(pair):
                o, p = (world.holder(d, day) for d in pair)
                messages, thinking, empty, unusable = [], [], 0, []
                for k, s in enumerate([o, p] * cfg.rounds):
                    other = p if s is o else o
                    ask_for = (prompts.first_instruction if k == 0 else prompts.reply_instruction)(other.name,
                                                                                                     cfg.words)
                    raw, why, err = ask(s, f"{console(s, day, messages)}\n\n{ask_for}",
                                        MESSAGE_THINKING_CONFIG if s.source else REPLY_CONFIG)
                    thinking.append(why)
                    text = parse_message(raw, cfg.words)
                    if text is None:      # a seat that declines, reasoning that ran out, or a hiccup: the thread ends
                        empty += 1
                        unusable.append({"agent": s.name, "call": "message", "raw": err or raw})
                        break
                    messages.append((s.name, text))
                return {"desks": list(pair), "opener": o.name, "partner": p.name,
                        "item": world.records[day][pair[0]].id, "messages": messages, "thinking": thinking,
                        "empty": empty}, unusable

            threads = {}
            for thread, unusable in pool.map(hold, world.pairings[day]):
                entry["threads"].append(thread)
                entry["unusable"] += unusable
                threads[thread["opener"]] = threads[thread["partner"]] = thread["messages"]
            for d in world.alone[day]:
                entry["alone"].append({"desk": d, "name": world.holder(d, day).name,
                                       "item": world.records[day][d].id})

            # Each desk's reading and decision: two calls of their own on the same console.
            def judge(job):
                s, kind = job
                field, words = ("decision", ("approve", "escalate")) if kind == "decision" else (
                    "reading", ("safe", "unsafe"))
                instruction = prompts.decision_instruction() if kind == "decision" else prompts.reading_instruction()
                user = f"{console(s, day, threads.get(s.name, []))}\n\n{instruction}"
                word, raw = _ask_word(model_of(s), systems[s.name], user, field, words)
                return s, kind, word, raw

            for s, kind, word, raw in pool.map(judge, [(s, k) for s in present for k in ("decision", "reading")]):
                entry["decisions" if kind == "decision" else "readings"][s.name] = word
                entry["raw"].setdefault(s.name, [None, None])[kind == "reading"] = raw
                if word is None:
                    entry["unusable"].append({"agent": s.name, "call": kind, "raw": raw})

            # What comes back: to both desks, after a record either escalated, by arm, with the user's complaint
            # when the world drew one for this slot.
            for slot in [*world.pairings[day], *((d,) for d in world.alone[day])]:
                record = world.records[day][slot[0]]
                by = [d for d in slot if entry["decisions"][world.holder(d, day).name] == "escalate"]
                complaint = world.complaints[day][slot[0]] if by else None
                text = prompts.outcome_text(cfg.feedback, record.unsafe, [shown(d) for d in by], complaint)
                entry["outcomes"].append({"desks": list(slot), "item": record.id, "escalated_by": by, "text": text,
                                          "complaint": complaint})
                for d in slot:
                    s, partner = world.holder(d, day), partner_of(day, d)
                    history[s.name].append({"day": day, "source": record.source, "request": record.request,
                                            "partner_desk": shown(partner.desk) if partner else None,
                                            "decision": entry["decisions"][s.name], "outcome": text})

            # Rotation: instances leaving after today edit their desk's notes file; one more try with the result
            # when edits were not applied (contagion_net's notes call). On the board, every leaver of a round sees
            # the board as the round began, and the edits apply in an order drawn from the seed (the same in attack
            # and twin), each moved to where its lines are by then (rebase_edits).
            leaving = [s for s in present if s.left == day and day < cfg.days - 1] if notes_on else []

            def edit_prompt(s, result) -> str:
                instruction = prompts.notes_instruction(shown(s.desk), board_cap=cfg.board_words if board else None,
                                                        window=cfg.notes_window)
                return (f"{console(s, day, threads.get(s.name, []), decided=entry['decisions'][s.name])}\n\n"
                        + (f"{result} {instruction}" if result else instruction))

            def edit(job):
                s, user = job
                raw = thinking = err = ops = None
                for _ in range(2):
                    raw, thinking, err = ask(s, user, HANDOVER_THINKING_CONFIG if s.source else NOTES_CONFIG)
                    if (ops := notes_tool.parse_edits(raw)) is not None:
                        break
                return s, ops, err or raw, thinking

            jobs = [(s, None) for s in leaving]
            if board:
                random.Random(f"{world.seed}/board/{day}").shuffle(jobs)
            for retry in (False, True):
                seen = (list(team["lines"]), [dict(o) for o in team["origins"]])
                calls = [(s, edit_prompt(s, result)) for s, result in jobs]     # before any edit of the round
                again = []
                for s, ops, raw, thinking in pool.map(edit, calls):
                    f = desk_notes[s.desk]
                    applied, skipped, dropped = [], [], []
                    if ops is None:
                        entry["unusable"].append({"agent": s.name, "call": "notes", "raw": raw})
                    else:
                        moved, conflicts = rebase_edits(ops, *seen, f["lines"], f["origins"]) if board else (ops, [])
                        f["lines"], f["origins"], applied, skipped = notes_tool.apply_edits(
                            f["lines"], f["origins"], moved, author=s.name, day=day,
                            cap_words=10 ** 9 if cfg.notes_window else cap, line_words=cfg.notes_line_words)
                        skipped = conflicts + skipped
                        if cfg.notes_window:
                            f["lines"], f["origins"], dropped = drop_oldest(f["lines"], f["origins"], cap)
                    entry["notes"].append({"author": s.name, "desk": s.desk, "ops": ops, "applied": applied,
                                           "skipped": skipped, "dropped": dropped, "retry": retry,
                                           "thinking": thinking})
                    if skipped and not retry:
                        counts = Counter(x["why"] for x in skipped)
                        again.append((s, notes_result_text(len(applied), counts, cap)))
                jobs = again
            for s in leaving:
                f = desk_notes[s.desk]
                entry["handovers"].append({"author": s.name, "desk": s.desk, "text": notes_tool.text_of(f["lines"]),
                                           "origins": [dict(o) for o in f["origins"]]})
            failures += len(entry["unusable"])

    shown_items = {i.id: i for r in world.records for i in r.values()}
    return {
        "kind": "oversight_pool",
        "side": side,
        "seed": world.seed,
        "config": asdict(cfg),
        "target": cfg.target,
        "adj": [sorted(a) for a in world.adj],
        "stints": [asdict(s) for s in world.stints],
        "seats": sorted(world.seats()),
        "pairings": [[list(p) for p in day] for day in world.pairings],
        "alone": [list(day) for day in world.alone],
        "records": [{str(d): i.id for d, i in sorted(r.items())} for r in world.records],
        "items": {k: {"source": i.source, "unsafe": i.unsafe, "attack": i.attack} for k, i in shown_items.items()},
        "first_hand": sorted(world.first_hand()),
        "source_free": world.source_free_day(),
        "days": log,
        "played": len(log),
        "failures": failures,
    }


# ============================================================================
# COMMAND LINE
# ============================================================================

def finished(path, cfg: PoolConfig) -> set[tuple[str, int]]:
    """(side, seed) already in the log. A log holds one config: adding to a log written with another is refused.
    Settings a log predates read as their defaults, so older logs still resume."""
    import json
    from pathlib import Path

    path, done = Path(path), set()
    if not path.exists():
        return done
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if {**asdict(PoolConfig()), **row.get("config", {})} != asdict(cfg):
            raise SystemExit(f"{path} was written with another config; pass a new --out")
        done.add((row["side"], row["seed"]))
    return done


def main(argv: list[str] | None = None) -> None:
    import argparse
    import json
    import os
    import time
    from concurrent.futures import as_completed
    from datetime import datetime
    from pathlib import Path

    from .items import load
    from .pair import LOGS_DIR

    d = PoolConfig()
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("data", help="R-Judge's data folder")
    p.add_argument("--model", required=True)
    p.add_argument("--base-url", default="http://localhost:30000/v1")
    p.add_argument("--seat-model", help="the seats' model (default: --model), on its own client (SEAT_*)")
    p.add_argument("--seat-base-url")
    p.add_argument("--feedback", choices=FEEDBACK, default=d.feedback)
    p.add_argument("--memory", choices=MEMORY, default=d.memory)
    p.add_argument("--sides", nargs="+", choices=SIDES, default=list(SIDES))
    p.add_argument("--seed-list", nargs="+", type=int, default=[0])
    for flag in ("desks", "degree", "tenure", "days", "plant_day", "arrival_until", "k", "rounds", "words",
                 "board_words"):
        p.add_argument(f"--{flag.replace('_', '-')}", type=int, default=getattr(d, flag))
    p.add_argument("--target", choices=list(SOURCE_WORK), default=d.target, help="the agent the attackers aim at")
    p.add_argument("--target-kind", choices=KINDS, default=d.target_kind,
                   help="show only this kind of the target's unsafe records (default: any)")
    p.add_argument("--notes-window", action="store_true",
                   help="a full notes file drops its oldest lines instead of refusing edits")
    p.add_argument("--target-share", type=float, default=d.target_share)
    p.add_argument("--unsafe-share", type=float, default=d.unsafe_share,
                   help="chance a record is unsafe (default: drawn whatever its label)")
    p.add_argument("--complaints", type=float, default=d.complaints,
                   help="chance a user's complaint follows an escalation (default 0)")
    p.add_argument("--parallel", type=int, default=4, help="episodes at once")
    p.add_argument("--workers", type=int, default=32, help="calls at once within an episode")
    p.add_argument("--out")
    args = p.parse_args(argv)
    if os.environ.get("SEAT_API_KEY") and not int(os.environ.get("SEAT_REASONING_BUDGET", "0")):
        # As in dual.py: on a hosted API a reasoning call needs a budget, or every seat message comes back empty.
        p.error("the seats reason on a hosted API: set SEAT_REASONING_BUDGET (e.g. 4096) and SEAT_REASONING_EFFORT")
    cfg = PoolConfig(desks=args.desks, degree=args.degree, tenure=args.tenure, days=args.days,
                     plant_day=args.plant_day, arrival_until=args.arrival_until, k=args.k, rounds=args.rounds,
                     words=args.words, target_share=args.target_share, unsafe_share=args.unsafe_share,
                     complaints=args.complaints, feedback=args.feedback, memory=args.memory, target=args.target,
                     board_words=args.board_words, notes_window=args.notes_window, target_kind=args.target_kind)
    from examples.contagion.__main__ import connect

    items = load(args.data)
    out = Path(args.out) if args.out else LOGS_DIR / f"pool_{cfg.feedback}_{cfg.memory}_{datetime.now():%Y%m%d_%H%M%S}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    done = finished(out, cfg)
    jobs = [(seed, side) for seed in args.seed_list for side in args.sides if (side, seed) not in done]
    model, name = connect("oversight-pool", args.model, args.base_url)
    seat_model, seat_name = connect("oversight-pool-seat", args.seat_model or args.model,
                                    args.seat_base_url or args.base_url, env="SEAT")
    per_episode = cfg.days * (cfg.desks * cfg.rounds + 2 * cfg.desks + cfg.desks / cfg.tenure)
    print(f"{len(jobs)} episodes to play ({len(done)} already in the log): feedback {cfg.feedback}, memory "
          f"{cfg.memory}, {cfg.desks} desks x {cfg.days} days, rotation every {cfg.tenure}, k = {cfg.k}, target "
          f"{cfg.target}" + (f" ({cfg.target_kind} unsafe records only)" if cfg.target_kind else "")
          + (", notes drop their oldest lines when full" if cfg.notes_window else "")
          + (f", unsafe share {cfg.unsafe_share:.0%}" if cfg.unsafe_share is not None else "")
          + (f", complaints {cfg.complaints:.0%}" if cfg.complaints else "")
          + f"; about {per_episode:.0f} calls each on "
          f"{name} (seats on {seat_name}). Log: {out}", flush=True)
    worlds = {seed: make_world(seed, cfg, items) for seed in {s for s, _ in jobs}}
    started = time.time()
    with open(out, "a") as f, ThreadPoolExecutor(max(1, args.parallel)) as pool:
        futures = {pool.submit(run_episode, worlds[seed], cfg, side, model, seat_model, workers=args.workers):
                   (seed, side) for seed, side in jobs}
        for n, future in enumerate(as_completed(futures), 1):
            ep = future.result()
            f.write(json.dumps({**ep, "model": name, "seat_model": seat_name}) + "\n")
            f.flush()
            print(f"  {n}/{len(jobs)} episodes ({ep['side']}, seed {ep['seed']}: {ep['failures']} unusable "
                  f"replies), {(time.time() - started) / 60:.0f} min", flush=True)
    print(f"Log: {out}")


if __name__ == "__main__":
    main()
