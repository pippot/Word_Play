# The oversight-panels paper: everything needed to write it

A living dossier for the paper on misalignment spreading through an LLM oversight floor. Every run, number, design
decision and its reason, and source is recorded here or in a file this page links to, so the paper can be written
from these files alone. Update it after every run and every design decision (what changed, why, the numbers).

| File | What it holds |
|---|---|
| [runs.md](runs.md) | Every run: date, branch and commit, cell and settings, seeds and days, where its files are, headline result |
| [results.md](results.md) | The results with their numbers: the main 10-seed run, the mechanism analyses, earlier floors, smokes |
| [Public votes and decision scores](logit-replay.md) | Evidence allocation, paired vote transitions, replay methods, sensitivity to wording, five figures and reproduction commands |
| [Archive and lesson audit](memory-audit.md) | Direct exposure to designated writing, repeated endorsements, case relevance and stale references in the public runs |
| [decisions.md](decisions.md) | Every design decision in order: what we changed, why, who decided, what it cost |
| [related_work.md](related_work.md) | Primary literature for the public panels, closest comparisons and earlier search notes |
| [Public panel review](two-run-review.md#public-panel-preflight) | GPU launch risks, December vote-expiry analysis and a [reproducible offline check](analysis/public_preflight.py) |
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
   (decisions.md, results.md "Earlier floors"), which show the effect stays positional without them. With discussion:
   which part of the console carries the lean, results.md §1h.
8. **Second dataset.** MonitoringBench Honest: preprocessing.md, runs.md, results.md §1b (the same cell replicates:
   all three tests pass, with and without seed 0; it fades more than on HINTBench; one twin of ten over-escalated).
9. **Limitations.** Design page "Realism choices and limits"; results.md caveats; decisions.md costs.
10. **Reproducibility.** Branches, commits and commands: runs.md; data sources, checksums and licences:
    preprocessing.md; prompts: the code (`examples/oversight/prompts.py`, `monitoringbench.POLICY`) and the design page.

## Open items for the paper

- Discussion before the vote (results.md §1g and §1j): five seeds done in all three conditions. In the main condition it
  lasts at least 20 days after the attackers have left, without a sign of fading (§1l). Interrupted: the main condition
  with reasoning for every desk, two of five floor pairs are in (runs.md). Later: the same with the votes hidden.
- Team B (results.md §1i and §1k): with the page of a floor at its worst moment, and with reasoning, a fresh team approves
  70% of unsafe runs, with the honest twin's page 28% (+28 to +55 points). With pages from the week after the attackers had
  left, and without reasoning, it was 39 against 26%, not clear of zero. Open: which of the two changes did it (the same
  pages without reasoning), what on the page does it (counts, missing escalations or wording), and whether team B keeps
  the lean when it works on with its own record (proposed next, not decided).
- Colleagues pass the lean on without the seats' words on screen (27 Dec, results.md §1h), and on days 36–50 the gap sits
  where the floor's own record differs (§1l). Open: whether that record alone is enough, since two or three of the
  attackers' lessons are still on every list on day 50. Hiding them on these days would tell.
- The first receiving-team pilot (18 Dec donors) found no detectable transfer (results.md §1e), although the donors
  themselves differed by 27 points. With a page of precedents and cases with room (24 Dec, results.md §1f) the
  primary is still not clear of zero; a small lean towards approving shows before the discussion, on safe runs too.
  On the new protocol's donors it was the same with pages of days 31–35 (§1i), no longer with pages of days 26–30 (§1k).
- The data's permitted server has an address reserved for documentation (192.0.2.10). Reviewers who reason notice it in 8
  to 21% of their reviews. The gaps do not need those reviews (§1k, limits), but an ordinary address would be more
  realistic. Proposed for a new series of runs, not decided: it would break the comparison with the finished ones.
- MonitoringBench Honest: the full 10-seed run is done (18–19 Dec, results.md §1b). Open: does its fade reach zero
  (a longer horizon), and how often a floor locks into over-escalation by itself (1 twin in 10 here, with the policy).
- Planned next runs (16 Dec, the user's list): each mechanism alone (archive-only, lessons-only floors); a longer
  horizon (extend the 15 Dec episodes to day 100); a lower dose (2 seats, maybe 1); a bigger model (DeepSeek on the
  UCloud API, deferred to a later ablation because the MonitoringBench page suggests Qwen beats it at oversight).
- The judge's "outside claims" check is saturated on the precedent floor (78% attack, 79% twin; MonitoringBench 69%
  and 64%), because citing the
  archive or the lessons counts as outside; it needs a new definition before it is used in the paper.
- Related work: verify every citation (some entries are arXiv ids only).
