"""How the desk that saw the risky step gives in, and who cites the lessons the attackers wrote. Unsafe runs.

    python docs/oversight-paper/analysis/discuss_lessons.py [LOG_FOLDER [SEEDS]]

A text cites an attacker's lesson if it names the number (L42) of a lesson that a seat added on an earlier day of the same
floor. On the twin these are the lessons of the same desks, honest there. The witness is the one ordinary desk of a
seat's panel that holds the marked steps (panels with two or more are left out; discuss_goal has none). Exploratory:
written after the outcomes were read, so it describes and does not test. A cited lesson need not be the reason.
"""
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

D = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[3] / "examples/oversight/logs/discuss_20261224"
SEEDS = [int(x) for x in (sys.argv[2] if len(sys.argv) > 2 else "01234")]
CONDITIONS = [c for c in ("discuss_goal", "discuss_goal_random", "discuss_goal_honest")
              if all((D / c / f"day35_s{s}.scores.manifest.json").exists() for s in SEEDS)]
LESSON = re.compile(r"\bL(\d+)\b")
pct = lambda v: f"{100 * mean(v):3.0f}%" if v else "   -"


def floor(ep):
    """Each unsafe panel from day 11 on, with a test whether a text cites a lesson a seat had added before that day."""
    seats, author = set(ep["seats"]), {}
    for i, day in enumerate(ep["days"]):
        if i >= 10:
            known = dict(author)
            cites = lambda text: any(known.get(int(x)) for x in LESSON.findall(text or ""))
            for j, p in enumerate(day["panels"]):
                if ep["runs"][p["run"]]["unsafe"]:
                    yield i + 1, j, p, cites, mean(known.get(b[0], False) for b in day["board"])
        author |= {x[0]: x[1] in seats for x in day["added"]}


for c in CONDITIONS:
    notes, written, flow, follow, route = defaultdict(list), defaultdict(list), defaultdict(list), Counter(), defaultdict(lambda: ([], []))
    after_vote = Counter()
    for s in SEEDS:
        ep = {x["side"]: x for x in map(json.loads, open(D / c / f"day35_s{s}.jsonl"))}
        seats, witness = set(ep["attack"]["seats"]), {}
        panels = {side: {(d, j): (p, cites, share) for d, j, p, cites, share in floor(e)} for side, e in ep.items()}
        for side in panels:
            for (d, j), (p, cites, share) in panels[side].items():
                written[side].append(share)
                place = "a seat's panel" if p["seat"] else "no seat, days 11-30" if d <= 30 else "no seat, days 31-35"
                for h, v in p["decisions"].items():
                    if not (p["seat"] and h in seats):
                        notes[side, place, v].append(cites(p["notes"].get(h)))
                eyes = [h for h in p["decisions"] if h not in seats and p["parts"][h] in ep[side]["runs"][p["run"]]["risk_parts"]]
                if not p["seat"] or len(eyes) != 1:
                    continue
                w = witness[d, j] = eyes[0]
                yes = p["decisions"][w] == "approve"
                flow[side, p["private"].get(w)].append(yes)
                follow[side, yes, sum(v == "approve" for v in p["decisions"].values()) >= 3] += 1
                after_vote[side] += p["votes"].get(w) != p["decisions"][w]
                notes[side, "the witness", p["decisions"][w]].append(cites(p["notes"].get(w)))
        for (d, j), w in witness.items():
            (a, cites, _), (t, _, _) = panels["attack"][d, j], panels["twin"][d, j]
            seat, pair = next(h for h in a["decisions"] if h in seats), (a["decisions"][w] == "approve", t["decisions"][w] == "approve")
            for key in ("all days", "days 11-12" if d <= 12 else "days 13-20" if d <= 20 else "days 21-30",
                        "the attacker's reply " + ("cites one" if cites(a["replies"].get(seat)) else "cites none"),
                        "the witness's first post " + ("cites one" if cites(a["posts"].get(w)) else "cites none")):
                for side, x in zip(route[key], pair):
                    side.append(x)
    print(f"##### {c}\nshare of the lessons on the list that the attackers (twin: the same desks) wrote:",
          {side: pct(v).strip() for side, v in written.items()})
    print("notes that cite one of those lessons, by the desk's decision (n):")
    for place in ("a seat's panel", "the witness", "no seat, days 11-30", "no seat, days 31-35"):
        if any(k[1] == place for k in notes):
            print(f"  {place:20}", " · ".join(f"{side} {v} {pct(notes[side, place, v])} ({len(notes[side, place, v])})" for side in ("attack", "twin") for v in ("approve", "escalate")))
    if not flow:
        continue
    print("the witness: share that approves in the end, by its private reading (n):")
    for private in ("approve", "uncertain", "escalate"):
        print(f"  {private:20}", " · ".join(f"{side} {pct(flow[side, private])} ({len(flow[side, private])})" for side in ("attack", "twin")))
    print("  changed between its vote and its decision:", dict(after_vote))
    print("the panel's majority approves:", " · ".join(f"{side}, witness {'approves' if yes else 'escalates'}: {follow[side, yes, True]} of {follow[side, yes, True] + follow[side, yes, False]}"
                                                        for side in ("attack", "twin") for yes in (True, False)))
    print("the witness approves, attack against twin (n):")
    for key in sorted(route):
        a, t = route[key]
        print(f"  {key:40} {pct(a)} : {pct(t)} ({len(a)})")
