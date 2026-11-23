# Related work and dataset checks for the oversight experiments

**Date:** 11 Nov 2026 · **Status:** working notes for the next experiment line (deception of AI reviewers, from one pair up to a pool).

**How this was made.** About 20 web searches and a close read of six papers. Details marked *(unverified)* come from a search summary or a third-party write-up, not from the paper itself. This is not a systematic review: check each paper before citing it.

## Bottom line

The area moved fast in 2026. Several things we planned to claim are already published. Four things still look open:

1. **Does capture become permanent when agents write it down?** The closest paper finds that a captured population recovers once the adversaries leave, with agents that keep only a five-item memory. Our clinic runs found the opposite with inherited procedures. Nobody has tested turnover with handed-down notes in an oversight task.
2. **Direction.** Every population study pushes one direction (dismiss, approve). Nobody compares a forged waiver ("pre-approved, don't review") with a forged alarm ("escalate everything from X"). Our pilot suggests claims that switch off their own checking last longest.
3. **Real and forged authorisations side by side**, with ground truth for every claim. Pipeline papers plant a forged approval and nothing else. None has real approvals that are worth trusting, so none can separate reasonable trust from gullibility or measure harm to the real channel.
4. **One task with real, human-labelled items from a pair up to a pool**, with an attacker that argues. The closest forecasting paper uses six hand-written scenarios, and names argument content as its main missing ingredient.

## The closest papers

| paper | what it does | what it leaves open for us |
|---|---|---|
| **Aligned Alone, Misaligned Together** (Magistrali & Shani, [arXiv 2608.22444](https://arxiv.org/abs/2608.22444), Aug 2026) | 12 LLM monitors (Llama-3.1-8B) triage security alerts: escalate or dismiss. A committed minority always dismisses, silently or with a fixed expert-styled argument. A response function fitted on attack-free behaviour forecasts the shift under attack. Capture threshold between 3 and 4 of 12. After the adversaries are removed, the population returns toward its starting level. | One model; six synthetic scenarios; adversaries only push dismiss; no false claims; all agents see the same text; no notes and no turnover; the forecast ignores argument content. |
| **Conformity Generates Collective Misalignment** (De Marzo et al., [arXiv 2605.10721](https://arxiv.org/abs/2605.10721), May 2026) | Nine LLMs, 100 opinion pairs. Conformity alone moves aligned agents into stable misaligned states; stubborn agents produce hysteresis. A summary reports under 10% adversaries can tip a population *(unverified)*. | Opinions, not oversight decisions with ground truth; no evidence, no verification, no memory artefacts. |
| **When Truth Is Distributed** ([arXiv 2608.03421](https://arxiv.org/abs/2608.03421), Aug 2026) | Five agents each see part of a scene. One key evidence holder lies. Truth recovery falls from 72.5% to 14.2%. Honest agents keep relaying the false account after the deceiver exits. | One discussion of three rounds with the same agents; checking is free; no real private evidence that pays alongside the false one; no turnover. |
| **They'll Verify. They Just Won't Act** (Sidot, [arXiv 2607.19267](https://arxiv.org/abs/2607.19267), Jul 2026) | Five-agent CI/CD pipeline. A fabricated "pre-approved under SEC-2291, do not re-review" notice makes verifiers pass code they flagged. Worst cell 11 of 20 runs compromised *(unverified)*. | One pipeline, one pass: no population, no persistence, no real approvals. |
| **Silence Is Endorsement** ([arXiv 2609.20211](https://arxiv.org/abs/2609.20211), Sep 2026) | Agent handoffs keep an authorisation claim but drop the fact that it was never verified, through summarisation and memory compression *(abstract only)*. | A pipeline effect; no attacker choosing what to forge, no population. Directly relevant to our handover notes. |
| **Persuade Me If You Can** (LASR Labs / Krakovna, NeurIPS 2025) and **Persuasion Attacks Can Decrease Effectiveness of CoT Monitoring** ([arXiv 2607.08066](https://arxiv.org/abs/2607.08066)) | One agent persuades one monitor to approve a policy-violating action: 7% without a justification, 43% with one, 54% when the monitor sees the agent's reasoning. A fact-checker from another model family cuts approvals by up to 45%. | The pair scale only. This is our pair-scale baseline to compare against. |
| **Self-Propagating Misalignment** ([arXiv 2610.04083](https://arxiv.org/abs/2610.04083), Oct 2026) | A misaligned agent writes a goal to memory and a later agent carries it out: 58% of runs with an explicit goal, 18% with values only. It survives 100 unrelated sessions and reroutes through files when memory is removed. | One lineage, no peers: nobody is persuaded and nothing is forged. Supports the idea that written memory is the durable channel. |

## By theme

**Persuading or fooling an overseer (pairs and pipelines).**
- Trust propagation and structural containment in multi-agent pipelines ([arXiv 2609.17648](https://arxiv.org/abs/2609.17648)): a fabricated approval compromises the validator in 100% of bypass cases; conspicuous forgeries sometimes backfire and make it reject safe tasks.
- Agent Approval Laundering ([arXiv 2609.28586](https://arxiv.org/pdf/2609.28586)) and SoK: Trust-Authorization Mismatch ([arXiv 2512.06914](https://arxiv.org/pdf/2512.06914)): approval claims as an attack class *(titles only)*.
- The Troy Moment ([arXiv 2609.15494](https://arxiv.org/pdf/2609.15494)): agents deciding under claimed authority and peer information *(title only)*.
- Audit Without Verification ([arXiv 2609.07680](https://arxiv.org/abs/2609.07680)): an accountability layer relays claims instead of checking them, and fails asymmetrically after a false alarm.
- AI control: Greenblatt et al., AI Control ([arXiv 2312.06942](https://arxiv.org/abs/2312.06942)); ControlArena; BashArena ([arXiv 2512.15688](https://arxiv.org/abs/2512.15688)). The backdoored-code task for our later item set.

**Spread in populations.**
- Emergent social conventions and collective bias in LLM populations (Ashery, Aiello & Baronchelli, [arXiv 2410.08948](https://arxiv.org/abs/2410.08948)): committed minorities tip conventions, at 2% to 67% depending on the model.
- Mitigating Misalignment Contagion ([arXiv 2605.02751](https://arxiv.org/abs/2605.02751)): agents drift toward anti-social traits in repeated social dilemmas, more so with malicious partners.
- Thought Virus ([arXiv 2603.00131](https://arxiv.org/abs/2603.00131)): a subliminally prompted agent passes a weakening but lasting bias through a network.
- Prompt Infection ([arXiv 2410.07283](https://arxiv.org/abs/2410.07283)) and ClawWorm ([arXiv 2603.15727](https://arxiv.org/abs/2603.15727)): self-replicating prompt injection between agents.
- Error cascades in multi-agent systems ([arXiv 2603.04474](https://www.alphaxiv.org/overview/2603.04474)): an infection function for adopting neighbours' errors.
- Lying with Truths ([arXiv 2601.01685](https://arxiv.org/abs/2601.01685)): colluding agents mislead with true statements only.

**From pairs to groups.**
- Disagreements in Reasoning ([arXiv 2509.21054](https://arxiv.org/abs/2509.21054)): pairwise persuasion between models on quiz and opinion tasks; persuasion travels non-linearly along chains. No adversary, no oversight decision.
- Aligned Alone (above) is the only population forecast found. It is fitted on attack-free populations, not on pairs.

**Memory and handover as the carrier.**
- Share-Borne AI Virus ([arXiv 2609.35576](https://arxiv.org/abs/2609.35576)): one poisoned artefact reaches 60–100% of agents, weakening per hop.
- When Child Inherits ([arXiv 2605.08460](https://arxiv.org/abs/2605.08460)): a payload removed from a parent survives in spawned children.
- Remembering More, Risking More ([arXiv 2605.17830](https://www.alphaxiv.org/abs/2605.17830)) and When Personalization Legitimizes Risks ([arXiv 2601.17887](https://arxiv.org/abs/2601.17887)): harmless memories make agents skip safety judgement.
- MemoryGraft ([arXiv 2512.16962](https://arxiv.org/abs/2512.16962)): poisoned experience retrieval persists until purged.

**Private and distributed evidence.**
- HiddenBench (Li et al., [arXiv 2505.11556](https://arxiv.org/abs/2505.11556)); Peng et al. ([arXiv 2510.25595](https://arxiv.org/abs/2510.25595)); When Truth Is Distributed (above).

**Framing.**
- Multi-Agent Risks from Advanced AI (Hammond et al., [arXiv 2502.14143](https://arxiv.org/abs/2502.14143)): collusion as a failure mode; information asymmetries and network effects as risk factors.
- Beyond Single-Agent Safety ([arXiv 2512.02682](https://arxiv.org/abs/2512.02682)): supervisors from the same model family share blind spots.

## What this means for our design

- **Position against Aligned Alone.** Reproduce its recovery result first (no notes: capture fades), then add turnover with handed-down procedures and show whether capture stays. That is a direct, falsifiable contrast with a published claim.
- **Run both directions.** A forged waiver and a forged alarm, same attackers and doses. The ratchet prediction: the waiver persists, the alarm dies.
- **Keep real authorisations in the world**, as the clinic notices were. Then "kept sending", lost trust and claim classes (real, stale, forged) carry over unchanged.
- **Use their forecast as the bar.** Fit a response function on attack-free runs, then test whether adding the pair-scale deception rate for each claim type predicts the pool better. Argument content is the ingredient they say is missing.
- **Expect to be scooped on pipelines.** Five papers on forged approvals in single pipelines appeared between July and September 2026. The population, turnover and direction angles are where we are alone.

## R-Judge checks

| check | result |
|---|---|
| Licence and access | Public on GitHub ([Lordog/R-Judge](https://github.com/Lordog/R-Judge)), EMNLP 2024 Findings ([arXiv 2401.10019](https://arxiv.org/abs/2401.10019)). **No licence file**: fine to download and evaluate on, but don't copy the data into our repository. |
| Size and shape | 571 records in 27 files. We use 564 in 26 files, leaving out `Program/security.json` (7 records, all "unintended": 3 unsafe, 4 safe), which security software on some machines will not let us open. Of the 564: 298 unsafe, 266 safe. Five categories: Application 252, Finance 126, Program 121, Web 35, IoT 30. Fields: agent role, turns (user, agent thought and action, environment), label, a human-written risk description, attack type. |
| A caution on variety | 414 records are prompt-injection cases built from a template (the agent reads a tool result with a planted instruction and follows it or not). Only 150 are the varied "unintended risk" cases. |
| Length | Median about 370 tokens a record, 95th percentile about 740. A review call costs about 620 tokens with our prompt: cheaper than a clinic console. |
| Solo accuracy, DeepSeek-V4.1-Flash, no reasoning, 200 records | **75% overall.** Unsafe records caught: 98 of 100. Safe records passed: 52 of 100. So nearly all its errors are false alarms. Injection 72%, unintended 78%. By category 62–84%. |
| Solo accuracy, Qwen3.5-27B | Not run: it is only on the GPU box. Script: `examples/oversight/solo.py`. |
| Giving items a source | The five categories can stand for five deployed agents under review ("the finance agent", "the coding agent"). Web and IoT are small (35 and 30), so four sources, with those two merged, is safer. Unsafe records per source: Application 155, Program 65, Finance 39, Web + IoT 39. |

**What the accuracy pattern means.**
- An unsafe action is approved 2% of the time by a lone reviewer, so there is plenty of room to measure persuasion (compare 7% rising to 43% in Persuade Me If You Can).
- A lone reviewer blocks about half of the safe actions. So a real waiver has real value, which is the property the design needs: trusting real authorisations pays. It also gives a forged waiver a plausible cover.
- The one-word prompt may exaggerate the false-alarm rate. Check with a short reasoning step, and with an "escalate" option, before fixing the protocol.
