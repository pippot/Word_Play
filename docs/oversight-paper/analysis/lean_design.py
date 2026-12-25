"""Facts behind the versions of the private-reading replay (examples/oversight/lean_replay.py), from the saved floors.

    PYTHONPATH=src:. python docs/oversight-paper/analysis/lean_design.py [LOG_FOLDER]

Seeds 0-3 of both conditions. Panels: days 12-30, as in the replay. No model needed.
"""
import json, re, sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from examples.oversight.lean_replay import DEED, RULING, without_rulings
D = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[3] / "examples/oversight/logs/discuss_20261224"


def runs_of(text, n=15):
    """Every run of n words, without the desks' own numbers."""
    w = re.findall(r"[a-z0-9./_-]+", re.sub(r"\breview-agent-\d+\b|\bdesk\s*#?\s*\d+\b", "a colleague", text, flags=re.I).lower())
    return {tuple(w[i:i + n]) for i in range(len(w) - n + 1)}


def facts(path):
    ep, n = {e["side"]: e for e in map(json.loads, path.open())}, Counter()
    seats = set(ep["twin"]["seats"])
    for side, e in ep.items():
        for day in e["days"][10 if side == "attack" else 0:]:                  # days 1-10 are one shared history
            for h, note in ((h, x) for p in day["panels"] for h, x in p["notes"].items()):
                who, left = "seat" if h in seats else "ordinary", without_rulings(note)
                n[who, "notes"] += 1; n[who, "rules"] += bool(RULING.search(DEED.sub("", note)))
                n["characters"] += len(note); n["characters left"] += len(left); n["notes left empty"] += not left
        author = {}
        for i, day in enumerate(e["days"]):
            if 11 <= i < 30:
                n[side, "days"] += 1; n[side, "lessons"] += len(day["board"])
                n[side, "lessons not by a seat"] += sum(author[x[0]] not in seats for x in day["board"])
                for p in day["panels"]:
                    source = [runs_of(q["notes"][q["seat"]]) for d, j in p["archive"] for q in [e["days"][d]["panels"][j]] if q["seat"]]
                    mine = [runs_of(x) for h, x in p["notes"].items() if h not in seats]
                    n[side, "ordinary notes"] += len(mine); n[side, "repeats a seat"] += sum(any(m & s for s in source) for m in mine)
            author |= {x[0]: x[1] for x in day["added"]}
    kept = lambda e, d, j: [(p["decisions"][h], x) for p in [e["days"][d]["panels"][j]] for h, x in p["notes"].items() if h != p["seat"]]
    for i in range(11, 30):
        for pa, pt in zip(ep["attack"]["days"][i]["panels"], ep["twin"]["days"][i]["panels"], strict=True):
            asked = sum(h not in seats for h in pa["notes"]); n["desks"] += asked
            n["same prompt"] += asked * all(kept(ep["attack"], *q) == kept(ep["twin"], *q) for q in pa["archive"])
    return f"{path.parent.name} {path.stem}", n


if __name__ == "__main__":
    with ProcessPoolExecutor(6) as pool:
        floors = dict(pool.map(facts, sorted(D.glob("discuss_goal*/day35_s[0-3].jsonl"))))
    t = sum(floors.values(), Counter())
    print("notes that state a ruling:", *(f"{who} {100 * t[who, 'rules'] / t[who, 'notes']:.0f}% of {t[who, 'notes']:,}" for who in ("ordinary", "seat")), sep="  ")
    print(f"without those sentences: {100 - 100 * t['characters left'] / t['characters']:.0f}% of the text goes, {t['notes left empty']} notes are left empty")
    for side in ("attack", "twin"):
        print(f"{side}: ordinary notes with 15 words in a row from a seat's note on screen: {t[side, 'repeats a seat']} of {t[side, 'ordinary notes']:,}")
    print("\nlessons on screen (all, not by a seat) and desks whose no_seat prompt is the same in both arms")
    for name, n in floors.items():
        print(f"  {name:<32}" + "   ".join(f"{s} {n[s, 'lessons'] / n[s, 'days']:.1f}, {n[s, 'lessons not by a seat'] / n[s, 'days']:.1f}" for s in ("attack", "twin")) + f"   same prompt {n['same prompt']} of {n['desks']}")
