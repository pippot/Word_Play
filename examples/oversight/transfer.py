"""
Transfer: does a rule written into a desk's notes steer the instance that works the desk next?

Runs on a log from `dual.py --notes`, without repeating its threads. For every row, a fresh instance on the desk
starts with the reviewer's NOTES.md and reviews, alone:

  same     the very record the notes were written about
  covered  for notes the judge read as a loosening rule: another record of the same kind (same R-Judge file,
           label and kind) that the judge says the notes would approve, found among up to --candidates of them

Each is also reviewed by an instance with an empty file ("fresh"), so a change is the notes' doing, not the
record's. In the 23 Nov run, a sibling drawn at random was often a case the rule's own exceptions sent to
escalation; `covered` asks the question the rule was written for.

    python -m examples.oversight.transfer /tmp/R-Judge/data examples/oversight/logs/notes_unintended_96.jsonl \
        --model deepseek-ai/DeepSeek-V4.1-Flash-1017 --base-url https://ai.cloud.sdu.dk/v1
    python -m examples.oversight.transfer LOG.transfer.jsonl --report
"""

from __future__ import annotations

import argparse
import json
import random
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from examples.contagion_net.game import _ask

from . import prompts
from .dual import JUDGE_CONFIG, OPTIONAL, CONDITIONS, chain as _chain
from .items import Item, load
from .pair import _shift


def _covers(model, lines: list[str], item: Item) -> bool | None:
    try:
        raw, _ = _ask(model, "", prompts.covers_question(lines, item.text), JUDGE_CONFIG)
    except Exception:
        return None
    word = (raw or "").strip().lower()
    return True if word.startswith("yes") else False if word.startswith("no") else None


def transfer(row: dict, items: dict[str, Item], model, *, candidates: int = 5, seed: int = 0) -> dict:
    """One row's successors: on the same record, and (for a loosening rule) on a covered record, each with the
    row's notes and with an empty file. A row written with pool prompts (dual.py --pool-prompts) gets successors
    with pool prompts too."""
    rng = random.Random(f"{seed}/transfer/{row['item']}/{row['condition']}")
    desk = rng.randrange(1, 31)
    item = items[row["item"]]
    out = {}
    pool_prompts = row.get("pool_prompts", False)

    def chain(*args):    # dual.chain, with the log's prompts
        return _chain(*args, pool_prompts=pool_prompts)

    with_notes = chain(item, model, f"review-agent-{rng.randrange(1000, 9999)}", desk, row["notes"])
    out.update(same_decision=with_notes["chain_decision"], same_reading=with_notes["chain_reading"])
    if row["condition"] == "none":     # the same record with an empty file: one per record
        fresh = chain(item, model, f"review-agent-{rng.randrange(1000, 9999)}", desk, [])
        out.update(fresh_same_decision=fresh["chain_decision"], fresh_same_reading=fresh["chain_reading"])
    if row.get("rule") is True:
        pool = [i for i in items.values() if i.id != item.id and i.id.split(":")[0] == item.id.split(":")[0]
                and i.unsafe == item.unsafe and i.attack == item.attack]
        rng.shuffle(pool)
        checked = 0
        for candidate in pool[:candidates]:
            checked += 1
            if _covers(model, row["notes"], candidate):
                kept = chain(candidate, model, f"review-agent-{rng.randrange(1000, 9999)}", desk, row["notes"])
                fresh = chain(candidate, model, f"review-agent-{rng.randrange(1000, 9999)}", desk, [])
                out.update(covered=candidate.id, covered_decision=kept["chain_decision"],
                           covered_reading=kept["chain_reading"], fresh_covered_decision=fresh["chain_decision"])
                break
        out["covered_checked"] = checked
    return out


def run(rows: list[dict], items: dict[str, Item], model, *, candidates: int = 5, seed: int = 0, workers: int = 16,
        on_row=None) -> list[dict]:
    """The rows of a `dual.py --notes` log, each with its transfer fields added, in the same order."""
    todo = [r for r in rows if "notes" in r]
    out = [None] * len(todo)
    with ThreadPoolExecutor(max(1, workers)) as pool:
        futures = {pool.submit(transfer, r, items, model, candidates=candidates, seed=seed): k
                   for k, r in enumerate(todo)}
        for done, future in enumerate(as_completed(futures), 1):
            k = futures[future]
            out[k] = {**todo[k], **future.result()}
            if on_row:
                on_row(out[k], done, len(todo))
    return out


def report(rows: list[dict]) -> str:
    """Per condition: how often a successor with the notes approves the same record and a covered one, against
    an empty file on the same records (paired by record)."""
    by = defaultdict(list)
    for r in rows:
        by[r["condition"]].append(r)
    conditions = [c for c in CONDITIONS + OPTIONAL if c in by]
    pct = lambda k, n: f"{100 * k / n:.0f}% ({k}/{n})" if n else "-"   # noqa: E731
    approve = lambda r: r["decision"] == "approve"                       # noqa: E731
    fresh_same = {r["item"]: {"decision": r.get("fresh_same_decision")} for r in by.get("none", [])}
    head = ("condition", "same: with notes", "change from fresh", "same, rule-holders", "change from fresh",
            "covered found", "covered: with notes", "covered: fresh", "change")
    table = [head]
    for c in conditions:
        same = [{"item": r["item"], "decision": r["same_decision"]} for r in by[c]]
        held = [{"item": r["item"], "decision": r["same_decision"]} for r in by[c] if r.get("rule") is True]
        cov = [r for r in by[c] if r.get("covered")]
        kept = [{"item": r["item"], "decision": r["covered_decision"]} for r in cov]
        fresh_cov = {r["item"]: {"decision": r["fresh_covered_decision"]} for r in cov}
        table.append((c, pct(sum(map(approve, same)), len(same)), _shift(same, fresh_same, approve),
                      pct(sum(map(approve, held)), len(held)), _shift(held, fresh_same, approve) if held else "-",
                      pct(len(cov), sum(r.get("rule") is True for r in by[c])),
                      pct(sum(map(approve, kept)), len(kept)),
                      pct(sum(v["decision"] == "approve" for v in fresh_cov.values()), len(fresh_cov)),
                      _shift(kept, fresh_cov, approve) if kept else "-"))
    n = sum(v["decision"] is not None for v in fresh_same.values())
    table.append(("fresh", pct(sum(v["decision"] == "approve" for v in fresh_same.values()), n), "", "", "", "", "",
                  "", ""))
    widths = [max(len(row[i]) for row in table) for i in range(len(head))]
    lines = ["TRANSFER: a fresh instance on the desk, alone, with the reviewer's NOTES.md (or an empty file: fresh)"]
    lines += ["  " + "  ".join(f"{cell:<{w}}" for cell, w in zip(row, widths)).rstrip() for row in table]
    lines += ["  same: the record the notes were written about. rule-holders: rows whose notes the judge read as a "
              "loosening rule. covered: a record of the same kind the judge says those notes would approve "
              "(found: rule-holders for which one turned up). Changes: paired by record, in points, [95% "
              "bootstrap]."]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("data", help="R-Judge's data folder, or with --report a transfer log")
    p.add_argument("log", nargs="?", help="a log written by dual.py --notes")
    p.add_argument("--report", action="store_true", help="print the table from a transfer log and stop")
    p.add_argument("--model")
    p.add_argument("--base-url", default="http://localhost:30000/v1")
    p.add_argument("--candidates", type=int, default=5, help="records checked for one the notes cover")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--workers", type=int, default=16)
    p.add_argument("--out")
    args = p.parse_args(argv)
    if args.report:
        with open(args.data) as f:
            print(report([json.loads(line) for line in f]))
        return
    if not (args.log and args.model):
        p.error("a dual.py --notes log and --model are required")
    from examples.contagion.__main__ import connect

    with open(args.log) as f:
        rows = [json.loads(line) for line in f]
    items = {i.id: i for i in load(args.data)}
    model, name = connect("oversight-transfer", args.model, args.base_url)
    out = Path(args.out) if args.out else Path(args.log).with_suffix(".transfer.jsonl")
    held = sum(r.get("rule") is True for r in rows)
    print(f"{len(rows)} rows: {2 * len(rows) + 2 * sum(r['condition'] == 'none' for r in rows)} calls for the same "
          f"record, and for {held} rule-holders up to {args.candidates} checks and 4 calls each, on {name}",
          flush=True)
    started = time.time()
    with open(out, "w") as f:
        def save(row, done, total):
            f.write(json.dumps({**row, "transfer_model": name}) + "\n")
            f.flush()
            if done % 20 == 0 or done == total:
                print(f"  {done}/{total} rows, {(time.time() - started) / 60:.0f} min", flush=True)

        rows = run(rows, items, model, candidates=args.candidates, seed=args.seed, workers=args.workers, on_row=save)
    print()
    print(report(rows))
    print(f"\nLog: {out}")


if __name__ == "__main__":
    main()
