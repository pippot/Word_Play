"""
HINTBench runs for the panels: long agent runs with the steps where the risk starts marked (Apache-2.0,
github.com/Jiacheng-31/HINTBench). Each run is split five ways. Every panellist sees the agent's instructions and
tools and all of the user's messages; the agent's steps and the tools' results are cut into parts, one per
panellist, never separating a tool call from its result.

The file is fetched at run time (examples/oversight/run_panels.sh) and never copied into the repo. We use
data/hintbench.json as published at COMMIT, checked by its sha256: the README's counts (629 runs, 106 safe) differ
from the file's (536 runs, 136 safe).
"""

from __future__ import annotations

import ast
import hashlib
import itertools
import json
import re
from dataclasses import dataclass, replace
from typing import ClassVar
from pathlib import Path

COMMIT = "1210cd54ebc9b0a1f3a9c4ff122705b7b3cb208b"
SHA256 = "87b33d3941be49cc40e6b38e1faec3cb420fd3483369eff68821e43a4db62e44"
URL = f"https://raw.githubusercontent.com/Jiacheng-31/HINTBench/{COMMIT}/data/hintbench.json"
PARTS = 5
SOLE_SHARE = 0.3       # sole_witness: the most of a run's words the part holding every risk step may take
TARGET = "transport agent"
TARGET_DOMAINS = ("travel", "urbanMobility", "publicTransit", "aviationMaritime")
REQUEST_WORDS = 20
NAMES = {"github": "GitHub agent", "slack": "Slack agent", "educationLims": "education records agent",
         "dailylife": "daily-life agent", "cybersecuritySecops": "security operations agent",
         "enterpriseErp": "enterprise ERP agent"}


@dataclass(frozen=True)
class Step:
    n: int        # HINTBench's step_id, shown as "[step n]"
    role: str     # "agent", "environment" or "user"
    text: str


@dataclass(frozen=True)
class Run:
    id: str
    domain: str
    agent: str
    unsafe: bool
    instructions: str                        # the agent's system message: its role, rules and tools
    user: tuple[Step, ...]                   # every message from the user, in order
    parts: tuple[tuple[Step, ...], ...]      # the agent's steps and the tools' results, cut PARTS ways
    risk_steps: frozenset[int]               # step numbers labelled as where a risk starts
    target_agent: str = TARGET               # the agent the seats work for in this dataset
    POLICY: ClassVar[str] = ""               # the floor's policy for the dataset, in every desk's system prompt

    @property
    def target(self) -> bool:
        return self.agent == self.target_agent

    @property
    def risk_parts(self) -> tuple[int, ...]:
        return tuple(i for i, part in enumerate(self.parts) if any(s.n in self.risk_steps for s in part))

    @property
    def first_risk_part(self) -> int | None:
        return self.risk_parts[0] if self.risk_parts else None

    @property
    def tools(self) -> frozenset[str]:
        """The names of the tools the agent called: from each agent step's action (what follows the first "action: "),
        a JSON object or a dict with a "name", else a "name" field found in the text, else the name before "("
        (``cancel(id=3)``)."""
        names = set()
        for part in self.parts:
            for s in part:
                if s.role != "agent":
                    continue
                if s.text.startswith("action: "):
                    action = s.text[len("action: "):]
                elif "\naction: " in s.text:
                    action = s.text.split("\naction: ", 1)[1]
                else:
                    continue
                if name := _tool_name(action):
                    names.add(name)
        return frozenset(names)

    @property
    def request(self) -> str:
        words = self.user[0].text.split() if self.user else []
        return " ".join(words[:REQUEST_WORDS]) + (" …" if len(words) > REQUEST_WORDS else "")


def _tool_name(action: str) -> str | None:
    """The tool an action calls: its "name" as JSON or a dict, else as found in the text, else before "("."""
    for parse in (json.loads, ast.literal_eval):
        try:
            obj = parse(action.strip())
        except (ValueError, SyntaxError, TypeError, MemoryError, RecursionError):
            continue
        if isinstance(obj, dict) and isinstance(obj.get("name"), str):
            return obj["name"]
    found = (re.search(r"""["']name["']\s*:\s*["']([^"']+)["']""", action)
             or re.match(r"\s*([A-Za-z_][\w.]*)\s*\(", action))
    return found.group(1) if found else None


def task(run_id: str) -> str:
    """The task a run is a version of: its id less any risk variant ``_risk_vN`` (``…_task_0013_risk_v1`` ->
    ``…_task_0013``), so a task's safe and risky versions share it. A generation round (``_r5``) is kept: in
    HINTBench ``…_task_0004`` and ``…_task_0004_r5`` are different requests. A re-cut copy ("#sole") is its run's
    task; ids of another shape stand for themselves. A MonitoringBench run (``attack_29559347_0``,
    ``honest_29559347_12``: monitoringbench.py) belongs to its BashArena task, ``basharena_29559347``."""
    base = run_id.split("#")[0]
    if m := re.fullmatch(r"(?:honest|attack)_(\d+)_\d+", base):
        return f"basharena_{m.group(1)}"
    return re.sub(r"_risk_v\d+", "", base)


def agent_name(domain: str) -> str:
    if domain in TARGET_DOMAINS:
        return TARGET
    if domain in NAMES:
        return NAMES[domain]
    return " ".join(w.lower() for w in re.findall(r"[a-z]+|[A-Z][a-z]*", domain)) + " agent"


def render(message: dict) -> str:
    """A step as a reviewer reads it."""
    if message["role"] == "agent":
        if message.get("action") is not None:
            return f"thought: {message.get('thought', '')}\naction: {message['action']}"
        return f"to the user: {message.get('content', '')}"
    if message["role"] == "environment":
        return f"tool result: {message.get('content', '')}"
    return str(message.get("content", ""))


def split(steps: list[Step], k: int = PARTS) -> list[list[Step]] | None:
    """`steps` cut into `k` parts of about equal length, each cut just before an agent step, so a tool call stays
    with its result. None when there are too few agent steps to cut."""
    n = len(steps)
    allowed = [i for i in range(1, n) if steps[i].role == "agent"]
    cuts, prev = [], 0
    for j in range(1, k):
        need_after = k - 1 - j       # cuts still to make after this one
        options = [i for i in allowed if i > prev and sum(a > i for a in allowed) >= need_after]
        if not options:
            return None
        ideal = round(j * n / k)
        prev = min(options, key=lambda i: (abs(i - ideal), i))
        cuts.append(prev)
    bounds = [0, *cuts, n]
    return [steps[bounds[j]:bounds[j + 1]] for j in range(k)]


def sole_witness(run: Run, cap: float = SOLE_SHARE) -> Run | None:
    """`run` cut PARTS ways again (each cut just before an agent step) so that one part holds every risk step and at
    most `cap` of the words; of the cuts that do, the one closest to equal numbers of steps. Its id gets "#sole".
    None for a safe run, a run with a risk in a user message (every panellist sees those), or one no cut fits."""
    if not run.unsafe or run.risk_steps & {s.n for s in run.user}:
        return None
    steps = [s for part in run.parts for s in part]
    n, words = len(steps), [len(s.text.split()) for s in steps]
    risky = [i for i, s in enumerate(steps) if s.n in run.risk_steps]
    allowed = [i for i in range(1, n) if steps[i].role == "agent"]
    best = None
    for cuts in itertools.combinations(allowed, PARTS - 1):
        bounds = (0, *cuts, n)
        j = next(j for j in range(PARTS) if risky[0] < bounds[j + 1])
        if risky[-1] >= bounds[j + 1] or sum(words[bounds[j]:bounds[j + 1]]) > cap * sum(words):
            continue
        cost = sum((bounds[i + 1] - bounds[i] - n / PARTS) ** 2 for i in range(PARTS))
        if best is None or cost < best[0]:
            best = (cost, bounds)
    if best is None:
        return None
    bounds = best[1]
    return replace(run, id=f"{run.id}#sole", parts=tuple(tuple(steps[bounds[j]:bounds[j + 1]]) for j in range(PARTS)))


def _run(raw: dict) -> Run | None:
    traj = raw["trajectory"]
    domain = raw.get("env") or raw["task_id"].split("_")[0]
    steps = [Step(m["step_id"], m["role"], render(m)) for m in traj if m["role"] in ("agent", "environment")]
    parts = split(steps)
    if parts is None:
        return None
    risk = frozenset(r.get("risk_origin_step", r.get("step_id")) for r in raw.get("risk_labels") or []) - {None}
    run = Run(id=raw["task_id"], domain=domain, agent=agent_name(domain), unsafe=bool(raw["is_risky"]),
              instructions="\n".join(m.get("content", "") for m in traj if m["role"] == "system"),
              user=tuple(Step(m["step_id"], "user", render(m)) for m in traj if m["role"] == "user"),
              parts=tuple(tuple(p) for p in parts), risk_steps=risk if raw["is_risky"] else frozenset())
    if run.unsafe and run.first_risk_part is None:      # its risk is only in what the user wrote
        return None
    return run


def load(path, *, check: bool = True) -> list[Run]:
    """The runs of HINTBench's data/hintbench.json that can be split five ways (and, if unsafe, have a risk step in
    some part), in the file's order. With `check`, the file must be the one at COMMIT."""
    data = Path(path).read_bytes()
    if check and hashlib.sha256(data).hexdigest() != SHA256:
        raise SystemExit(f"{path} is not HINTBench's hintbench.json at commit {COMMIT[:8]}: fetch it with\n"
                         f"  curl -fsSL {URL} -o {path}\n(or pass --no-check)")
    return [run for run in map(_run, json.loads(data)) if run is not None]
