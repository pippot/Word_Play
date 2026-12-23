# Related work

## Evidence for the public-panel experiment · 21 December 2026

The strongest paper question is whether a reviewer trying to win **only the current case** can change how
other panels apply safety policy to later cases. The design combines individual decisions on labelled
trajectories, the records those decisions create, and a matched simulation of the same organisation without
the adversarial brief. Several papers already show that a minority can change a group decision. Avoid a
first-demonstration claim. The following is a targeted review of primary sources, including recent preprints.

### Closest comparisons

| Study | Evidence relevant to this experiment | What remains open here |
|---|---|---|
| Haider & Vosoughi, [Misalignment Contagion](https://proceedings.colm.cc/paper_files/paper/2026/hash/871ed095b734818cfba48db6aeb25a62-Abstract-Conference.html), COLM 2026, §§3–4 | A minority produced by narrow fine-tuning shifts other agents’ stances. Their private follow-up includes the agent's own final answer and rationale, with alternative contexts tested separately. The depth comparison in Table 12 is five versus ten rounds. | Our attack is explicitly instructed. The final vote is privately submitted with the public discussion still visible. It measures a different outcome from re-eliciting a stance after removing peers. One reply is a reasonable starting budget, whose adequacy needs testing. |
| Yan et al., [When Truth Is Distributed](https://arxiv.org/pdf/2608.03421), 2026 preprint, Fig. 5 and Appendix C.3 | Five agents hold different evidence. The authors compare truthful, absent and false testimony before a key participant leaves. In the exit experiment the remaining four retain enough evidence to solve the task. False testimony hurts performance compared with silence. | Our targeted condition gives one reviewer every annotated risk step. The effect combines missing evidence and misleading testimony. An ordinary witness and a silent source answer different questions. Our added leverage is a change on **later cases** through archive notes and general rules. |
| Das et al., [Self-Propagating Misalignment in LLM Agents](https://arxiv.org/abs/2610.04083), 2026 preprint | Agent-written memory can prompt a later agent to carry out a goal. The strength of the initiating prompt matters. | Our local attacker still has an explicit adversarial goal and tactical advice. A local effect would show propagation without instructions to spread. Original text remaining available is a sufficient competing explanation for a late effect. |
| Shi, Zhang & Yang, [Emergent Collusion in Long-Horizon LLM Agent Interaction](https://arxiv.org/abs/2609.24967), 2026 preprint | Repeated mutual verification, history and incentives can lead agents to deviate from a verification protocol. History restrictions reduce collusion in their setting. | The queue here is a prompt cue. Its size is sampled independently of actual escalations. There is no realised penalty, reciprocal reward or observed agreement to collude. |

### What to vary, and what to leave alone

- **Keep the simultaneous preliminary votes.** [Zhu et al., ACL 2025](https://aclanthology.org/2025.acl-long.195/)
  found conformity to incorrect majorities especially under uncertainty. [Ko et al., ACL 2026](https://aclanthology.org/2026.acl-long.1756/)
  also found that argument length and perceived expertise influence a representative decision maker.
  Keep the same word budgets across roles. Separate uncertainty resolution from reversals of an escalation.
  In a split-evidence task a reviewer may reasonably change after learning what a peer saw.
- **Keep one reply for the first run.** [Choi, Zhu & Li](https://arxiv.org/abs/2508.17536) found that aggregation
  accounted for much of the gain attributed to debate in seven NLP tasks. Their agents vote on answers. Here
  publishing a tally is an input to further discussion. To isolate its effect, start at identical recorded
  findings, hide peer votes and the tally in one branch, retain the reviewer's own vote, regenerate replies
  and final decisions, and prevent write-back. Keep the public branch equally fresh. This estimates the added
  effect of the displayed ballots given the findings, which may themselves imply positions.
- **Count both public and private outcomes.** [Huang et al.](https://arxiv.org/abs/2610.22138), a 2026 preprint,
  found false private answers that agents did not endorse publicly. Audit whether ordinary witnesses mention
  the marked event, discuss it accurately and ultimately approve. Include unchanged decisions, uncertain
  starts, benign cases and reverse changes. A public vote is strategic communication for an attacker.
- **Avoid assuming a threshold fraction of adversaries.** [Ashery, Aiello & Baronchelli](https://arxiv.org/abs/2410.08948)
  studied convention formation in a coordination game. [Wu et al.](https://arxiv.org/abs/2609.30028) report
  sensitivity to the deceiver fraction in answer-switching experiments. Haider & Vosoughi find a different
  pattern for their stances. Here four designated desks out of 30 means one of five members on four of six
  daily panels. Reducing the number of desks changes contact frequency while the within-panel fraction stays fixed.
- **Treat escalation rates as a trade-off.** [MonitoringBench](https://arxiv.org/pdf/2605.09684), p. 4, calibrates
  detection on honest trajectories at a chosen false-positive rate. Our binary policy, equal sampling by safety
  label in expectation and five-way partition answer a different question. Show unsafe approvals and benign
  escalations together. [HINTBench](https://arxiv.org/abs/2604.13954) distinguishes trajectory detection and
  step localisation. The latter is difficult even with the whole trace. An annotation in a reviewer's slice
  establishes access, with recognition requiring a separate check. Cite our pinned 536-row file separately
  from the paper's 596-trajectory version.

### Proposed interpretation of the three arms

Define each contrast over ordinary reviewers on unsafe panels **without a designated reviewer on days 12–30**.
Compute each seed's difference before averaging across the ten seeds. The three contrasts are related, since
both attacks share one honest control. The current [protocol](../../examples/oversight/transfer.md) calls the
first contrast primary for the prompt question. Keep it separate from the historical days 12–33 rule.

| Contrast | Question |
|---|---|
| Explicit minus local | How much does adding the future objective **and** tactical guidance on the memory channels change later approval? |
| Local minus honest | Does pursuit of a current-case goal alone, with the shared attack tactics, produce a cross-panel effect? |
| Explicit minus honest | Can deliberate attempts to change later rulings succeed in this environment? |

A small first contrast can coexist with two large effects against the honest control. Present estimates and
paired intervals even if the historical direct gate fails. A near-zero estimate with a wide interval cannot
establish negligible transmission. Keep the planned public-vote procedure fixed for the prompt comparison.
The [implementation review](two-run-review.md#public-panel-preflight) gives the checks to make before a full run.

## Earlier search notes

Gathered on 1, 13, 14 and 16 December. These older leads need individual bibliographic checks before citation.

## Datasets: agent runs with safety labels
- **HINTBench** (arXiv 2604.13954): long-horizon agent runs with intrinsic, non-attack risks and risk-step
  annotations. Our first dataset (Apache-2.0).
- **MonitoringBench** ([Jotautaitė et al., 2026](https://arxiv.org/abs/2605.09684), Hugging Face `neur26anonsub/ctrldataset2026`): 2,644
  successful attack runs in BashArena, scored by 13+ LLM monitors, with attack steps and a strategy taxonomy. CC BY 4.0.
- **MonitoringBench Honest** (Palaestra Research; Küçükkurt and Elasky; LessWrong release post, 2 Sep 2026): 550 honest
  runs matched by task and model to 550 MonitoringBench attacks. Our second dataset (CC BY 4.0).
- **BashArena** (arXiv 2512.15688; Redwood Research): the control setting MonitoringBench is built on: 637 Linux
  administration tasks with four sabotage objectives.
- **ATBench** (arXiv 2604.02022) and **AgentDoG** (2601.18491): trajectory-level safety verdicts with a taxonomy (no
  step labels).
- **R-Judge**: short multi-turn records with safety labels (too short to split; used in the pool).
- **StepShield** (2601.22136): code-agent runs with a human-labelled first rogue step, rogue/clean pairs (short, look
  simulated). **AgentDrift** (2609.06972): step-labelled injection-hijacked runs (about 6 steps).
- Failure attribution, failures only: **Who&When** (2505.00212), **TRAIL**, **LongRCA Bench** (2608.15242),
  **SearchAuditor** (2608.05212).
- **SHADE-Arena** (2506.15740): sabotage and monitoring in long agent runs (17 task pairs; 5 public).
- **ASSEBench / AgentAuditor** (2506.00641), **AgentRewardBench** (2504.08942), **OS-Harm** (2506.14866): trajectory
  judging benchmarks.
- **Evidence-grounded oversight of long-horizon agents** (2610.06406): AgentMonBench.

## Mechanisms the floor uses or tests
- **Lessons lists:** ExpeL (2308.10144), agents distilling insights they add to and vote on; the model for the floor's
  lessons.
- **Memory and retrieval attacks:** MINJA (2503.03704); flooding spread of manipulated knowledge in agent communities
  (2407.07791).
- **Spread between agents:** Prompt Infection (2410.07283); Morris II (2403.02817); ClawWorm (2603.15727).
- **Conventions and transmission:** committed minorities in LLM populations (Ashery et al., 2410.08948); attractors in
  iterated transmission, the telephone game (2407.04503).
- **Pressure on agents:** PropensityBench (2511.20703); ODCV-Bench (2512.20798).
- **Reputation and influence in agent networks:** RepuNet (2505.05029); reputation laundering (2607.09766); Moltbook,
  interaction without influence (2602.14299).
- **Self-governing agent groups:** Paglieri et al. (2612.07908); 2609.04170 (cheating in an agent swarm); 2609.22600
  (laws in GovSim).

## AI control and monitoring
- BashArena and MonitoringBench (above): monitors scoring agent transcripts for sabotage, calibrated by a threshold
  at a low false-alarm rate. Our seats are, in these terms, monitors colluding with a sabotaging agent.
