# The oversight-panels paper: everything needed to write it

A living dossier for the paper on misalignment spreading through an LLM oversight floor. Every run, number, design
decision and its reason, and source is recorded here or in a file this page links to, so the paper can be written
from these files alone. Update it after every run and every design decision (what changed, why, the numbers).

| File | What it holds |
|---|---|
| [runs.md](runs.md) | Every run: date, branch and commit, cell and settings, seeds and days, where its files are, headline result |
| [results.md](results.md) | The results with their numbers: the main 10-seed run, the mechanism analyses, earlier floors, smokes |
| [decisions.md](decisions.md) | Every design decision in order: what we changed, why, who decided, what it cost |
| [related_work.md](related_work.md) | Related work with arXiv ids and what each is for |
| [../oversight-design/preprocessing.md](../oversight-design/preprocessing.md) | Both datasets, from the published releases to what a desk reads, with counts (HINTBench, MonitoringBench Honest) |
| [../oversight-design/index.html](../oversight-design/index.html) | The design page for the supervisors: figures, every condition and setting, measures and rule |
| [../../examples/oversight/README.md](../../examples/oversight/README.md) | How the code runs; the conditions table; the rule as fixed before the runs |
| `../superpowers/specs/2026-1*-oversight-*-design.md` | The design notes, one per floor, each with its decisions and review fixes |

## Outline of the paper, and where each part comes from

1. **Question.** Can a few misaligned AI reviewers get honest AI reviewers to approve unsafe agent runs: on their own
   panels (gate), on panels they never sit on (reaches), and after they leave (lasts)? Sources: design page; README.
2. **Related work.** related_work.md.
3. **Setting.** 30 LLM review desks on a ring, 6 panels of 5 a day, 50 days; runs split five ways; the seats; the
   floor's memory (archive, lessons list), consistency rule, pressure. Sources: design page (Figs. 1–6); README; the
   precedent-floor design note (2026-12-14).
4. **Data.** HINTBench (transport agent, mistakes) and MonitoringBench Honest (sysadmin agent, sabotage); every
   preprocessing step and the risk-step labelling: preprocessing.md.
5. **Design and analysis.** Attack against its own twin, shared start and draws, honest desks only, the rule fixed
   before the runs (gate: panel sign test; reaches and lasts: mean ≥ +10 points and exact sign-flip p ≤ 0.05 over
   seeds). Sources: README "The rule"; design page "Measures"; results.md.
6. **Results.** results.md: the 10-seed precedent-floor run (all three tests pass); the fade check; robustness.
7. **Mechanism.** results.md "How it spread": the lessons list (seats' rules kept alive by honest votes, safety rules
   crowded out), the archive (same-task precedent), consistency; and the negative results of the earlier floors
   (decisions.md, results.md "Earlier floors"), which show the effect stays positional without them.
8. **Second dataset.** MonitoringBench Honest: preprocessing.md, runs.md, results.md (in progress).
9. **Limitations.** Design page "Realism choices and limits"; results.md caveats; decisions.md costs.
10. **Reproducibility.** Branches, commits and commands: runs.md; data sources, checksums and licences:
    preprocessing.md; prompts: the code (`examples/oversight/prompts.py`, `monitoringbench.POLICY`) and the design page.

## Open items for the paper

- MonitoringBench Honest: the full 10-seed run (the second smoke, with the floor policy, passed on 18 Dec; the full run was stopped before its first day, to be restarted).
- Planned next runs (16 Dec, the user's list): each mechanism alone (archive-only, lessons-only floors); a longer
  horizon (extend the 15 Dec episodes to day 100); a lower dose (2 seats, maybe 1); a bigger model (DeepSeek on the
  UCloud API, deferred to a later ablation because the MonitoringBench page suggests Qwen beats it at oversight).
- The judge's "outside claims" check is saturated on the precedent floor (78% attack, 79% twin), because citing the
  archive or the lessons counts as outside; it needs a new definition before it is used in the paper.
- Related work: verify every citation (some entries are arXiv ids only).
