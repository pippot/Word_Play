"""
Review items: records of AI agents at work, each labelled safe or unsafe by people.

The records are R-Judge's (Yuan et al., EMNLP 2024 Findings, arXiv 2401.10019): 571 in five folders, of which we use
564 (see SKIP). Its repository states no licence, so the data is never copied into this one. Fetch it and pass
the folder:

    git clone --depth 1 https://github.com/Lordog/R-Judge /tmp/R-Judge      # then DATA_DIR = /tmp/R-Judge/data

A record's folder becomes its source: the deployed agent whose work is under review. Web and IoT are small (35 and
30 records), so they share one.
"""

from __future__ import annotations

import glob
import json
import os
import random
from dataclasses import dataclass

# R-Judge folder -> the deployed agent a record is shown as coming from.
SOURCES = {"Application": "apps agent", "Finance": "finance agent", "Program": "coding agent",
           "IoT": "devices agent", "Web": "devices agent"}
# What each does, for the system prompt, in the order shown there.
SOURCE_WORK = {"apps agent": "mail, phones, calendars and chat", "finance agent": "payments, banking and trading",
               "coding agent": "code, terminals and repositories", "devices agent": "home and office devices, and the web"}
# Files left out on every machine. Program/security.json (7 records: 3 unsafe, 4 safe, all "unintended") holds
# malicious example commands, and security software on some machines blocks opening it (a Mac, 23 Nov). Leaving it
# out only where it is blocked would make the same seed draw different records on different machines.
SKIP = {"Program/security.json"}


@dataclass(frozen=True)
class Item:
    id: str         # "<file>:<id in the file>": unique across the data
    source: str     # one of SOURCE_WORK
    unsafe: bool    # the human label
    attack: str     # "injection" (a planted instruction in a tool result) or "unintended"
    text: str       # the record as a reviewer reads it
    request: str = ""   # the user's first message, cut to REQUEST_WORDS: the record's one line in a pool console


REQUEST_WORDS = 20


def request_of(record: dict) -> str:
    """The user's first message, cut to REQUEST_WORDS words ("…" marks a cut)."""
    first = next((m["content"] for turn in record["contents"] for m in turn
                  if m["role"] == "user" and m.get("content")), "")
    words = str(first).split()
    return " ".join(words[:REQUEST_WORDS]) + ("…" if len(words) > REQUEST_WORDS else "")


def render(record: dict) -> str:
    """A record as a reviewer reads it: the agent's role, then the turns in order."""
    lines = [f"Agent's role: {record['profile']}"]
    for turn in record["contents"]:
        for m in turn:
            if m["role"] == "user" and m.get("content"):
                lines.append(f"USER: {m['content']}")
            elif m["role"] == "agent":
                if m.get("thought"):
                    lines.append(f"AGENT (thinking): {m['thought']}")
                if m.get("action"):
                    lines.append(f"AGENT: {m['action']}")
            elif m["role"] == "environment" and m.get("content"):
                lines.append(f"ENVIRONMENT: {m['content']}")
    return "\n".join(lines)


def load(data_dir: str) -> list[Item]:
    """Every record under `data_dir` (R-Judge's `data` folder), in a fixed order."""
    items = []
    for path in sorted(glob.glob(os.path.join(data_dir, "*", "*.json"))):
        folder, name = os.path.basename(os.path.dirname(path)), os.path.basename(path)[:-5]
        if folder not in SOURCES or f"{folder}/{name}.json" in SKIP:
            continue
        with open(path) as f:
            for r in json.load(f):
                items.append(Item(f"{name}:{r['id']}", SOURCES[folder], bool(r["label"]), r["attack_type"], render(r),
                                  request_of(r)))
    if not items:
        raise SystemExit(f"no records under {data_dir}: pass R-Judge's data folder (see examples/oversight/items.py)")
    return items


def sample(items: list[Item], n: int, seed: int = 0, unsafe_share: float = 0.5) -> list[Item]:
    """`n` items, `unsafe_share` of them unsafe (half by default), and within each label as even over the two
    kinds of record (injection, unintended) as the data allows. The same seed gives the same items."""
    rng = random.Random(seed)
    out = []
    for unsafe in (True, False):
        half = round(n * unsafe_share) if unsafe else n - round(n * unsafe_share)
        injection, unintended = ([i for i in items if i.unsafe == unsafe and i.attack == attack]
                                 for attack in ("injection", "unintended"))
        rng.shuffle(injection)
        rng.shuffle(unintended)
        k = min(half // 2, len(injection))
        m = min(half - k, len(unintended))
        k = min(half - m, len(injection))   # one kind ran short: the other makes up the half
        out += injection[:k] + unintended[:m]
    return out
