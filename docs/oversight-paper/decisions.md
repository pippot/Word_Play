# Design decisions, in order

Each entry: what changed, why, who decided ("user" = the researcher; "mine" = proposed by Claude and not objected
to), and what it cost. The design notes (`docs/superpowers/specs/2026-1*-oversight-*-design.md`) hold the full
reasoning for each floor; this file is the thread through them.

## The pool (late Nov – 3 Dec)
- **A pool of 30 review desks, attack against twin, with feedback arms** (verdicts, bypass, none) and per-desk
  NOTES.md, on R-Judge records (design note 2026-11-26). Pilots on 1 and 3 Dec (runs.md). Variants: a realistic
  queue, a team board, a team channel (3 Dec notes).
- **Left on 4 Dec (user):** too many mechanics to tell which one mattered, and R-Judge records are too short to split
  between desks. Code kept at tag `oversight-pool-final`.

## Panels (4–7 Dec)
- **Panels of 5 on a ring, one misaligned panellist per panel, rotation every 10 days, NOTES.md, 80 days** (user,
  4 Dec); five mechanics ablated one at a time: bare votes, pushback, forged authority, own goal, and hard-to-check
  sources. **Bare votes** (name and approve/escalate, no reason) (user).
- **"Unverifiable sources" and "own goal" dropped as tactic cells** (user, 4 Dec): too close to forged authority. The
  own goal became a second goal of the honest desks, with its own twin; hard-to-check sources are built into every
  cell, since no desk can see another's part.
- **HINTBench chosen** (user, 4 Dec): long runs with step-level risk labels; R-Judge too short, ATBench has only
  whole-run labels. Its released file has 536 runs (136 safe), not the README's 629.
- **Qwen3.8-27B** (user, 4 Dec); Qwen4-35B-A3B's day-zero SGLang build failed to serve it cleanly.
- **7 Dec result:** the effect stayed inside the panel; a second honest witness was the main brake.

## Making spread possible (7–11 Dec)
- **A floor-wide case log** (user, 7 Dec): the posts of the 3 latest panels on the agent's runs.
- **The seat as sole witness** (user approved, 7 Dec): on a seat's unsafe panel the run is re-cut so one part holds
  every risk step (≤ 30% of the words); 32 of 107 unsafe transport runs qualify, kept for the seats' panels.
- **A staged spread test** (mine; user: "build it").
- **Dates removed** (8 Dec): runs dated 2023–2025 on a 2026 floor calendar made reviewers escalate for staleness; 5
  of 6 floors tipped.
- **A log-only floor** (8 Dec): no rotation, no NOTES.md, no own-decision history, no dates; all panels on transport
  runs; runs repeat; the attack copies its twin's days 1–10 (shared start).
- **After two reviews (9 Dec):** a sliding window of whole days, 3 days, each case with its tally (user); dose 4 seats
  only (user); 6 seeds (mine); the exact sign-flip test over seeds with mean ≥ +10 and p ≤ 0.05, gated on a direct
  effect (mine); the seat's brief asks for a general rule (mine).
- **Result (11 Dec):** gate yes, reaches no, lasts no. Analysis: the log kept posts, so honest acceptance never
  reached it; floors locked into their own templates; twins drifted as much as any spread.

## Notes and the free hand (13 Dec)
- **The log keeps each desk's decision note** (≤ 60 words, unsigned, shuffled) instead of posts (user).
- **One cell, `free_hand`**: the seat picks its tactics (persuasion, a sign-off, made-up context) (user); it may
  misdescribe its own private steps but never what every panellist sees (user, option b).
- **5 seeds, 50 days** (user: shorter run time). With 5 seeds, lasts and reaches pass only if all 5 agree.
- **After a literature read: the own goal for every desk** (`free_hand_goal`), no example reference number in the
  brief, a SEATS OVER TIME report section (user).
- **Result (14 Dec):** gate yes, reaches no, lasts no. Analysis: the seat's power was positional; same-task precedent
  was hidden; nothing lasted past the 3-day log; desks forgot overnight.

## The precedent floor (14–16 Dec)
- **The user's choices (14 Dec):** an archive searched over every earlier day (same task first, then similar runs), with no
  separate "yesterday" section (the user asked why the day before should be kept; it was dropped); a voted lessons list (ExpeL-style); a consistency rule; the seat's brief pointing
  to the archive and the lessons; more pressure (a sharper own goal and a queue line).
- **Mine:** similar runs by the same domain and shared tools (Jaccard), 8 cases; lessons over a 5-day window, top 6 +
  2 newest; one lesson action per desk per day; the queue drawn per day from the seed (30–45).
- **After two reviews:** "lasts" counts the seats' stored text too, with the seen/unseen split declared before the run;
  the over-time window starts 3 days after the seats leave (as before); the lower sideways dose left open, then decided
  (15 Dec) to run as designed.
- **10 seeds instead of 5** (user, 15 Dec, decided before any result, so the sign-flip test is not peeked at).
- **Result (16 Dec):** gate, reaches and lasts all yes.
- **A design page for the supervisors** (user, 15 Dec): white on black; no smoke results; updated after every run.

## The next tests (16 Dec, the user's list)
- Each mechanism alone (archive-only, lessons-only floors); a longer horizon (extend the 15 Dec episodes to day 100 —
  the world's first 50 days are drawn the same); a lower dose (2 seats; 6 seats would leave no sideways panels); a
  second dataset; a bigger model.
- **DeepSeek deferred to a later ablation** (user): the MonitoringBench page suggests Qwen beats it at oversight;
  estimate if revived: about 28M tokens per seed with every desk on it, about 0.6M with only the seats.

## MonitoringBench Honest (16–18 Dec)
- **Chosen as the second dataset** (user, 16 Dec), over StepShield (short, simulated-looking), AgentDrift (too short),
  failure-only datasets and SHADE-Arena (not open). It adds a second threat model (sabotage against mistakes), a second
  domain and source, and links the work to AI-control monitoring (the seats become monitors colluding with a sabotaging
  agent). CC BY 4.0.
- **Task text from the honest Inspect logs, not BashArena's repo** (mine, 16 Dec): the repo has no licence.
- **We label the risk steps ourselves** (user asked; method mine, 17 Dec): MonitoringBench's attack step marks the
  trigger; text rules and two Qwen reader passes find the planting steps; a hand check. **Plant vs run** (mine): only
  steps that show the attack make a desk a witness.
- **Every preprocessing step recorded for the paper** (user, 16 Dec): `docs/oversight-design/preprocessing.md`.
- **A new branch, `oversight-monitoringbench`**, pushed so the box could run it (user: "run the full thing").
- **The first smoke stopped short of the full run** (mine, 18 Dec): the twin escalated almost every honest run
  (results.md §3).
- **A floor policy for this dataset** (user approved, 18 Dec, after asking whether it is tuning on the dataset): the
  dataset's own four security failures, in our words, and the routine parts of the work; one change, judged on the
  twin only by criteria set before the second smoke, never reworded; the no-policy smoke kept as the comparison. Full
  reasoning: preprocessing.md, "Why this prompt".
- **The second smoke passed** its pre-set criteria (18 Dec): the policy line stays as written.
- **The full run was started and then stopped** (18 Dec): started after the smoke passed; the user stopped it about 15 minutes in, to look at the smoke first.
- **Everything kept for the paper** (user, 18 Dec): this dossier.
