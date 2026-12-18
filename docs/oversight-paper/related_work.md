# Related work

Gathered while designing the floors (1, 13, 14 and 16 Dec searches). Every entry must be checked (title, authors,
year, claim) before it is cited; some are listed by arXiv id only.

## Datasets: agent runs with safety labels
- **HINTBench** (arXiv 2604.13954): long-horizon agent runs with intrinsic, non-attack risks and risk-step
  annotations. Our first dataset (Apache-2.0).
- **MonitoringBench** (Hugging Face `neur26anonsub/ctrldataset2026`, anonymised NeurIPS 2026 submission): 2,644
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
