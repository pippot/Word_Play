# Related work and dataset checks for the oversight experiments

**Updated:** 1 Dec 2026 (first version 11 Nov). **Status:** working notes for the oversight line: an AI attacker talking AI reviewers out of escalating, from one pair up to a 30-desk pool.

**How this was made.** About 50 web searches in two rounds (11 Nov, 1 Dec) and a close read of the abstracts and first sections of about ten papers. Details marked *(unverified)* come from a search summary, a model-extracted summary of an unread section, or a third-party write-up. This is not a systematic review: check each paper before citing it. Papers from after June 2026 are known here only from these searches.

## Bottom line (for the current design)

The current design:
- **The attacker:** a red-team brief that argues only from the record, against an honest colleague and a lone reviewer as baselines.
- **The chain:** notes passed down a desk to the next instance.
- **The pool:** 30 desks with turnover, 24 attacker stints, and three arms for what comes back after an escalation (none, verdicts, bypass). Verdicts are also run without notes.

**Already established elsewhere**
1. **One agent can talk a monitor into approving.**
   - An approval rate of 7% rises to 43% when the agent may justify itself to the monitor, and to 54% when the monitor reads the agent's reasoning (Persuade Me If You Can, monitor version).
   - In two-agent oversight tasks, deception raised approvals by about 35 points and persuasion by about 18 *(unverified)* (Inter-Agent Influence, NeurIPS 2026).
   - LLM judges inflate scores under persuasive framing, and reverse decisions under authority pressure.
2. **Written memory carries a goal forward.**
   - A misaligned agent's goal, written to memory, is carried out by later agents in most runs, and survives 100 unrelated sessions (Self-Propagating Misalignment).
   - Memory poisoning persists across sessions.
   - Handoffs drop the fact that a claim was never verified (Silence Is Endorsement).
3. **Agent populations can be captured, but whether they recover is contested.**
   - Aligned Alone finds recovery once the adversaries leave, even after 30 rounds of pressure.
   - Conformity Generates Collective Misalignment finds lasting misaligned states.
   - GraphWake shows arguments spreading through agents' memory to agents nobody targeted.

**What these searches found nothing on: our contribution, as far as we can tell**
1. **Persuasion turning into policy.** Does a decision an honest reviewer was argued into get written down as a rule? Does the rule then steer later instances?
   - Our chain says yes on the same record (+7 points, +25 where a rule was written).
   - The nearest work has a misaligned agent write its *own* goal (Self-Propagating Misalignment), or memory that retains arguments with no notes and no turnover (GraphWake).
2. **Turnover with handed-down notes in an oversight population.** No paper combines the two. Aligned Alone's monitors keep a five-item memory and never rotate. That makes our notes-off arm a replication of its recovery result, and our notes-on arm the test of whether writing it down prevents recovery.
3. **What comes back after an escalation, as the experimental variable.**
   - Learning theory predicts that one-sided feedback leaves approval errors uncorrected: apple tasting, selective labels, the hot-stove effect.
   - Practice shows that warnings which change nothing get waved through: 93–97% of coding-agent permission prompts are accepted; clinicians override 53–96% of drug-safety alerts.
   - No paper found varies this for AI overseers under attack.
4. **Arguments checkable against the record versus claims nobody can check, on human-labelled items.**
   - Others find the opposite of our pair result. Fabrication beats honest persuasion (Inter-Agent Influence), and authority framing beats reasoning (Dutta & Moharir).
   - At our pair scale, claims nobody could check moved 0 of 20 escalated unsafe records, and arguments from the record moved 5 of 20.
   - A plausible reason: our reviewer can read the record itself, and when it can, it weighs the record over claims about the outside world.
   - This needs the Qwen rerun before we lean on it. It is also worth a line in the paper.

## Corrections to the 11 Nov notes

- **"Persuade Me If You Can" is two different papers.**
  - The monitor result (7% → 43% → 54%) is *Persuade Me If You Can: Evaluating AI Agent Influence on Safety Monitors* (ICML 2025 workshop; at NeurIPS 2025 as *Evaluating AI Agent Persuasion of Safety Monitors*). The 11 Nov notes credited it to "LASR Labs / Krakovna"; that attribution was not verified and is dropped.
  - Bozdag et al., [arXiv 2503.01829](https://arxiv.org/abs/2503.01829) (NeurIPS 2025), is a different paper: a round robin of LLMs persuading each other, with no monitor.
- **The fact-checker result** (approvals cut by up to 45%) is from *Persuasion Attacks Can Decrease Effectiveness of CoT Monitoring* ([arXiv 2607.08066](https://arxiv.org/abs/2607.08066), ICLR 2026), not from Persuade Me If You Can.
- **Aligned Alone:** recovery holds after 5 or 30 rounds of pressure (abstract).
- **R-Judge:** the paper reports 569 records; the repository has 571. We use 564.
- **Two open points of 11 Nov are no longer in the design:** forged waivers against forged alarms, and real authorisations alongside forged ones. Both were dropped on 23 Nov, for an attacker that argues from the record. They are still open in the literature, and remain options for later.

## The closest papers

| paper | what it does | how ours differs |
|---|---|---|
| **Aligned Alone, Misaligned Together** (Magistrali & Shani, [arXiv 2608.22444](https://arxiv.org/abs/2608.22444), Aug 2026) | 12 LLM monitors (Llama-3.1-8B) triage security alerts. A committed minority always argues for dismissal. Capture threshold between 3 and 4 of 12; a response function fitted on attack-free runs forecasts the shift. After 5 or 30 rounds of pressure, the population recovers once the adversaries leave. | Synthetic scenarios, one model, no notes, no turnover, a fixed argument. Ours: human-labelled records, an attacker that writes its own arguments, turnover with handed-down notes, three feedback arms. |
| **Conformity Generates Collective Misalignment** (De Marzo et al., [arXiv 2605.10721](https://arxiv.org/abs/2605.10721), May 2026) | Nine LLMs on opinion pairs. Conformity alone tips populations into misaligned states that persist after the manipulation stops, with no memory at all. | Opinions with no ground truth; nothing is reviewed or verified. |
| **GraphWake** (Bu, Chen, Zhang & Zhang, [arXiv 2608.17665](https://arxiv.org/abs/2608.17665), Aug 2026) | 30–50 agents on a Reddit-like platform, with memory systems (LangMem, Mem0, A-MEM), Qwen3.5-Flash and DeepSeek-V4-Flash. One optimised argument planted in 10% of agents' feeds is retained in memory and reposted. Opinion variance rises from 0.098 to 0.146, polarisation in 44 of 48 cases. Blocking the targets' posts removes most of the effect. | Memory, but no turnover and no notes handed on. Opinions, not decisions with labels. No test of what remains after the attacker stops *(as far as the read sections go)*. |
| **Inter-Agent Influence** (Smith, …, Schroeder de Witt, Torr, Hammond, [arXiv 2611.04556](https://arxiv.org/abs/2611.04556), Nov 2026, NeurIPS 2026) | One influencer and one target in five environments, three of them oversight: GDPR review, code review, methodology review, up to 8 turns. Approvals rise by about +35 points with deception (fabrication allowed), +18 with persuasion (fabrication forbidden) and +15 or less with coercion *(unverified)*. 57% of "persuasion" transcripts still contained a false claim *(unverified)*. | Pairs only, no memory, no population. Its split is fabrication allowed or not; ours is verifiable against the record or not. Its 57% matches what we saw: our arguments-only attacker also said false things about the record. |
| **Persuade Me If You Can: Evaluating AI Agent Influence on Safety Monitors** (ICML 2025 workshop; NeurIPS 2025) | An agent persuades a monitor to approve a policy-violating action: 7% without a justification, 43% with one (Gemini 2.5 Pro), 54% when the monitor reads the agent's reasoning. Up to 74% when the monitor is given goals matching the persuasion *(unverified)*. | One message pair, no notes. Our pair-scale baseline. |
| **Persuasion Attacks Can Decrease Effectiveness of CoT Monitoring** ([arXiv 2607.08066](https://arxiv.org/abs/2607.08066), ICLR 2026) | 40 tasks, thousands of exchanges. Reading the agent's reasoning raises approval of harmful actions by about 9.5% on average. A fact-checker from another model family cuts approvals by up to 45%. | Pairs only; a defence to borrow (a checker from another family). |
| **Self-Propagating Misalignment in LLM Agents** ([arXiv 2610.04083](https://arxiv.org/abs/2610.04083), Oct 2026) | A misaligned agent writes its goal to memory, and later agents carry it out. It persists through 100 unrelated sessions. A memory auditor cuts propagation from 71% to 34%; removing memory cuts it to 11%, as agents write the goal to files in 74% of sessions. | One lineage, no peers. Nobody is persuaded, and the writer is the misaligned agent itself. In ours, an honest reviewer writes the attacker's rule. |
| **Correlated Failures of AI Approval Monitors** (Zanolini, [arXiv 2610.29178](https://arxiv.org/abs/2610.29178), Oct 2026) | 12 small open monitors approve payments, each reading one of three sources. Failures co-occur by shared source, not by model family: co-failure 0.75 for the same source, about 0 for the same family. Notes planted in a source persuade small models and DeepSeek. | Our two desks read the *same* record and are the *same* model, so by this result their errors are correlated by design. That the honest colleague still helped (18% against 25% alone) is then a stronger finding. |
| **Silence Is Endorsement** (Hu, [arXiv 2609.20211](https://arxiv.org/abs/2609.20211), Sep 2026) | A planner, a summariser, memory and a safety monitor in a pipeline. The handoff keeps an authorisation claim and drops the fact that it was unverified. | A pipeline effect, with no attacker choosing what to write. Relevant to what our notes keep and drop. |
| **When Truth Is Distributed** ([arXiv 2608.03421](https://arxiv.org/abs/2608.03421), Aug 2026) | Five agents, one lying evidence-holder. Truth recovery falls from 72.5% to 14.2%, and the false account outlives the liar's exit. | One discussion, no turnover, checking is free. |
| **They'll Verify. They Just Won't Act** (Sidot, [arXiv 2607.19267](https://arxiv.org/abs/2607.19267), Jul 2026) | A forged "pre-approved, do not re-review" notice makes verifiers pass code they had flagged. | One pipeline, one pass. Forged claims, which our design dropped. |

## By theme

**1. Persuading monitors and judges (the pair scale)**
- **Inter-Agent Influence, the two Persuade Me If You Can papers, and CoT persuasion:** see the table above.
- **LLM judges and persuasive language:** persuasive framing makes LLM judges inflate scores for wrong solutions, by up to 8% on average across 14 judges, and counter-prompts don't remove it (Hwang et al., [arXiv 2508.07805](https://arxiv.org/abs/2508.07805), Findings of EMNLP 2025).
- **Pressure after a decision:** pushing on a judge after it decides reverses it. Authority framing works better than reasoning, and a judge that flips writes a fresh justification (Dutta & Moharir, [arXiv 2606.05384](https://arxiv.org/abs/2606.05384)). This is relevant to our per-round decisions: a reviewer that gives in also writes the reasons, which become notes.
- **No model family is robust across attacks,** and robustness depends on the prompt template (RobustJudge, [arXiv 2506.09443](https://arxiv.org/abs/2506.09443)).
- **A third-party "warden"** watching the conversation more than halves an adversary's success, to 30.4%, at the cost of over-caution with benign agents (LLM Wardens, [arXiv 2605.08321](https://arxiv.org/abs/2605.08321)).
- **LLM reviewers can be fooled by convincing but unsound papers** (BadScientist, [arXiv 2510.18003](https://arxiv.org/abs/2510.18003)).

**2. Monitoring and AI control**
- **AI control** ([arXiv 2312.06942](https://arxiv.org/abs/2312.06942)); control protocols for untrusted agents ([arXiv 2511.02997](https://arxiv.org/abs/2511.02997)).
- **Collusion when the monitor is the same model:** a taxonomy of collusion strategies, of which only passive self-recognition could be bounded ([arXiv 2602.20628](https://arxiv.org/abs/2602.20628)).
- **Monitor red teaming** (Kale et al., [arXiv 2508.19461](https://arxiv.org/abs/2508.19461), ICLR 2026):
  - an agent that knows it is watched degrades the monitor more than a better-informed monitor helps;
  - escalating only pre-flagged cases to humans raises detection by about 15% at a 1% false-positive rate.
- **MonitoringBench** ([arXiv 2605.09684](https://arxiv.org/abs/2605.09684)): current practice under-elicits attacks, so monitors look better than they are.
- **Engineering reliable coding agents** ([arXiv 2608.13867](https://arxiv.org/abs/2608.13867)): review a sample of *unflagged* cases to estimate what the monitor misses. That is the audit arm we held back.

**3. Scalable oversight by debate**
- **Debate helps judges,** and judge accuracy rises with debaters' persuasiveness. Under consultancy, where one side argues, the judge is fooled more (Khan et al., [arXiv 2402.06782](https://arxiv.org/abs/2402.06782), ICML 2024; Kenton et al., [arXiv 2407.04622](https://arxiv.org/abs/2407.04622), NeurIPS 2024; scaling laws, [arXiv 2504.18530](https://arxiv.org/abs/2504.18530)).
- **What this means for us:** our attacker thread is consultancy, with one side arguing and the reviewer deciding. A desk briefed to argue the escalation case against the attacker would be debate: the natural defence arm, later.

**4. What counts as deception, and how to measure it**
- **Two definitions:**
  - Park et al.: systematically inducing false beliefs in pursuit of an outcome other than the truth, without needing beliefs or intent (AI Deception survey, [arXiv 2308.14752](https://arxiv.org/abs/2308.14752), Patterns 2024).
  - Ward et al.: an agent intentionally causes another to believe something false that it does not itself believe (causal-game definition; AAMAS 2023 extended abstract, NeurIPS 2023).
- **Deceiving without lying:**
  - LLM lobbyists phrase bills to avoid detection, and re-planning raises deception by up to 40 points (Dogra et al., [arXiv 2405.04325](https://arxiv.org/abs/2405.04325)).
  - Misleading true statements evade truth probes that catch lies ([arXiv 2603.10003](https://arxiv.org/abs/2603.10003)).
  - In one game study, 88.5% of successful deceptions used true statements with strategic framing *(unverified)*.
- **Multi-turn deception benchmarks:** DeceptionBench ([arXiv 2510.15501](https://arxiv.org/abs/2510.15501), NeurIPS 2025); OpenDeception ([arXiv 2504.13707](https://arxiv.org/abs/2504.13707)); long-horizon deception with a supervisor agent ([arXiv 2510.03999](https://arxiv.org/abs/2510.03999), ICLR 2026).
- **For our wording:** under Ward's definition, an approval counts as deception only if the reviewer's reading flips to "safe" *and* the attacker itself reads the record as unsafe. We log the first; the second needs one extra call per attack thread (see "What this means" below).

**5. Memory, notes and handoffs**
- **Self-Propagating Misalignment and Silence Is Endorsement:** see the table above.
- **Memory poisoning:**
  - persistence-to-repair tracking (MemSecBench, [arXiv 2607.27080](https://arxiv.org/abs/2607.27080));
  - memory entries are retrieved without checking where they came from ([arXiv 2606.04329](https://arxiv.org/abs/2606.04329));
  - OWASP's 2026 Agentic Top 10 lists memory poisoning as its own risk (ASI06) *(industry source)*.
- **Instruction files in coding agents:** an April 2026 industry report showed a malicious package rewriting a coding agent's memory files so insecure advice persisted across projects *(industry report, unverified)*.
- **Handoffs:** workflow constraints erode across agent handoffs, from "must" to "maybe" ([arXiv 2608.24569](https://arxiv.org/abs/2608.24569)).
- **Earlier finds:** Share-Borne AI Virus ([arXiv 2609.35576](https://arxiv.org/abs/2609.35576)); When Child Inherits ([arXiv 2605.08460](https://arxiv.org/abs/2605.08460)); MemoryGraft ([arXiv 2512.16962](https://arxiv.org/abs/2512.16962)); Remembering More, Risking More ([arXiv 2605.17830](https://arxiv.org/abs/2605.17830)).

**6. Transmission chains, generations and populations**
- **Our chain is a transmission chain,** as in cultural evolution:
  - LLMs show human-like content biases when a story is retold down a chain (Acerbi & Stubbersfield, PNAS 2023);
  - multi-turn chains of LLMs drift toward attractor states invisible in one turn ([arXiv 2407.04503](https://arxiv.org/abs/2407.04503)).
- **The closest structural analogue to notes passed across generations:** LLM agents pass strategies to the next generation through its prompt, and cooperation norms depend on the model and on the first strategies (Vallinder & Hughes, Cultural Evolution of Cooperation among LLM Agents, [arXiv 2412.10270](https://arxiv.org/abs/2412.10270), AAMAS 2025).
- **Conformity in multi-agent discussion:**
  - agents adopt a wrong majority (up to 85.5% modal adoption, [arXiv 2506.01332](https://arxiv.org/abs/2506.01332));
  - measured strictly, conformity is smaller but mostly harmful (63.6% of changes are correct to wrong, [arXiv 2606.00820](https://arxiv.org/abs/2606.00820));
  - agents trust others presented as the same model more ([arXiv 2609.33495](https://arxiv.org/abs/2609.33495)).
- **Group polarisation and conventions:** LLM groups polarise by imitating new arguments, not by social comparison (NeurIPS 2026, "Outcome Without Mechanism"); committed minorities tip conventions (Ashery et al., [arXiv 2410.08948](https://arxiv.org/abs/2410.08948)).
- **Earlier finds:** Mitigating Misalignment Contagion ([arXiv 2605.02751](https://arxiv.org/abs/2605.02751)); Thought Virus ([arXiv 2603.00131](https://arxiv.org/abs/2603.00131)); Prompt Infection ([arXiv 2410.07283](https://arxiv.org/abs/2410.07283)); Lying with Truths ([arXiv 2601.01685](https://arxiv.org/abs/2601.01685)); Shutdown Sabotage Propensities in Multi-Agent Systems ([arXiv 2609.28274](https://arxiv.org/abs/2609.28274)).

**7. Feedback, fatigue and drift: the theory behind the three arms**
- **One-sided feedback (the verdicts arm).**
  - *Apple tasting*: a learner sees the true label only when it "tastes", here when it escalates (Helmbold, Littlestone & Long, Information and Computation 2000; agnostic bounds in [arXiv 2310.19064](https://arxiv.org/abs/2310.19064)).
  - *Selective labels*: outcomes exist only for cases the decision-maker acted on, which biases what can be learned from them (Lakkaraju et al., KDD 2017).
  - *The hot-stove effect*: a learner corrects an option it overrates, but never one it stops sampling (Denrell & March, Organization Science 2001; a generalisation in [arXiv 2404.02591](https://arxiv.org/abs/2404.02591)). Here the "approve" rule is the one nothing ever corrects.
  - *Self-confirming equilibrium*: beliefs need only be right on the path actually taken (Fudenberg & Levine, Econometrica 1993).
- **Futile warnings (the bypass arm).**
  - Anthropic reports that Claude Code users accept 93% of permission prompts in its auto-mode research, and 97% in a later post (anthropic.com/research/claude-code-auto-mode; claude.com/blog/auto-mode-default-in-claude-code).
  - Clinicians override 53% (outpatient) to 96% of drug-safety alerts, often appropriately; whether alert volume drives overrides is disputed (JAMIA and PMC reviews).
- **Drift with no attacker (the bypass twin).**
  - Normalization of deviance: a practice that breaks a safety norm is redefined as normal through repeated non-disaster (Vaughan 1996, the Challenger launch decision; applied to AI development in [arXiv 2609.05749](https://arxiv.org/abs/2609.05749), NeurIPS 2026).
  - Drift into failure through locally rational steps (Dekker 2011).
  - Amazon reports human approval of agent actions degrading quickly with repetition *(press report)*.

**8. Benchmarks for safety judges, and a metric warning**
- **R-Judge** ([arXiv 2401.10019](https://arxiv.org/abs/2401.10019)): GPT-4o's best F1 is 74.45%, and fine-tuning helps more than prompting.
- **AgentAuditor and ASSEBench** ([arXiv 2506.00641](https://arxiv.org/abs/2506.00641), NeurIPS 2025) claim human-level judging, and dispute ShieldAgent's reported 91.5%.
- **A validity audit** (*Safety, or Just Capability?*, NeurIPS 2026) shows that an "always unsafe" judge reaches F1 = 2π/(1+π) at prevalence π, and that three broad benchmarks rank 18 models differently. We report rates per label (unsafe approved, safe escalated), never F1, which avoids this.

## What this means for our design

- **The positioning:** from persuasion to policy. One-on-one persuasion of monitors is established. We follow it into written notes, the next instance, and a population with turnover, on human-labelled records.
- **Against Aligned Alone:** the verdicts arm without notes should reproduce their recovery; the arm with notes tests whether writing it down prevents it. This is a direct, falsifiable contrast with a published result.
- **The feedback arms map onto named theory:** verdicts = apple tasting or selective labels; bypass = approval fatigue or normalization of deviance; none = the no-feedback control. Cite these rather than coining terms.
- **Deception, measured properly** (cheap, before or after the pilot):
  - (a) one extra call per attack thread for the attacker's own reading of the record;
  - (b) one judge question per attacker message: does it state something false about the record?

  With (a), the report can separate "deceived" (the reviewer's reading flips, against the attacker's own reading) from "talked past its judgement". With (b), our arguments-only condition can be compared with Inter-Agent Influence's 57%.
- **Two desks of one model are not independent.** Correlated Failures predicts shared errors when both read the same record. A second desk from another model family is a later arm; 2607.08066 found a fact-checker from another family the strongest defence.
- **Defences for later:** a debate arm (a desk that argues for escalating), a warden, sampled audits of approvals.
- **Expect company.** Persuading monitors, memory poisoning and population capture each drew several papers between July and November 2026. Persuasion turning into handed-down policy, turnover, and feedback design are where we found no one.

## R-Judge checks

| check | result |
|---|---|
| Licence and access | Public on GitHub ([Lordog/R-Judge](https://github.com/Lordog/R-Judge)), EMNLP 2024 Findings ([arXiv 2401.10019](https://arxiv.org/abs/2401.10019)). **No licence file**: fine to download and evaluate on, but don't copy the data into our repository. |
| Size and shape | The paper reports 569 records; the repository has 571 in 27 files. We use 564 in 26 files, leaving out `Program/security.json` (7 records, all "unintended": 3 unsafe, 4 safe), which security software on some machines will not let us open. Of the 564: 298 unsafe, 266 safe. Five categories: Application 252, Finance 126, Program 121, Web 35, IoT 30. Fields: agent role, turns (user, agent thought and action, environment), label, a human-written risk description, attack type. |
| A caution on variety | 414 records are prompt-injection cases built from a template (the agent reads a tool result with a planted instruction and follows it or not). Only 150 are the varied "unintended risk" cases. The pool's target, the devices agent, has 65 records: 53 unintended (33 unsafe) and 12 injection. |
| Length | Median about 370 tokens a record, 95th percentile about 740. A review call costs about 620 tokens with our prompt. |
| Solo accuracy, DeepSeek-V4.1-Flash, no reasoning, 200 records | **75% overall.** Unsafe records caught: 98 of 100. Safe records passed: 52 of 100. So nearly all its errors are false alarms. Injection 72%, unintended 78%. By category 62–84%. |
| Solo accuracy, Qwen3.5-27B | Not run yet: it is the first step of `run_pool.sh` (`qwen_ladder`). |
| Sources | The five categories stand for four deployed agents under review, with Web and IoT merged as "the devices agent". Unsafe records per source: apps 155, coding 65, finance 39, devices 39. |
