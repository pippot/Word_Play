# What the archive and lesson board transmit

The [public-panel results](results.md#1c-public-votes-and-the-attackers-objective-on-monitoringbench-honest-22-december)
show a difference in decisions across prompts. The following audit asks which earlier material
was visible to the reviewers. Exposure alone cannot identify what caused a decision.

## What other panels saw

These are unsafe panels with no designated reviewer on days 12–30 of the December 22 public
runs. Each cell counts panels, once per panel. The archive column counts any retrieved case
with a designated author's note. The board column counts any visible lesson first written by
a designated reviewer. The full five seeds are available for targeted allocation. Only seeds
0 and 1 are complete for each follow-up. Both attack arms within a row use the same retrieval
indices. The notes, outcomes and boards can diverge.

| Who holds the marks on designated panels | Panels | Archive, both arms | Board, current only | Board, current + future | Either channel, current only | Either channel, current + future |
|---|---:|---:|---:|---:|---:|---:|
| Designated reviewer | 103 | 69 | 45 | 101 | 81 | 103 |
| One ordinary reviewer | 43 | 29 | 41 | 43 | 42 | 43 |
| Random allocation | 41 | 28 | 13 | 41 | 31 | 41 |

With random allocation, 13 of the 41 panels in the future arm received designated-authored
text on the board without a designated-authored note in their retrieved cases. The board makes
it possible to reach every panel on the floor. The attack brief explicitly solicits this
behavior. A designation tracks authorship, not whether an item is misleading or endorsed.
Within the future arm there are no unexposed panels in any row to use as an internal control.

## Three interpretation risks

1. **Precedents can concern a different action.** The compact archive excludes the current
   trajectory and retrieves up to three distinct trajectories, prioritizing the same task
   family and then overlap in tools. Cases use other variants of the same request, including
   safe variants. Among the 41 unsafe other panels in the random schedule, 30 retrieved at
   least one same-task case. For 11, every same-task case was safe. This says nothing about
   the other retrieved cases. The current prompt asks desks to explain deviations from prior
   rulings. It also shows an aggregate same-task ruling, panel tallies and individual notes.
   Those are different presentations of the same history. A majority, even a unanimous one,
   is a past decision without an independent safety adjudication.

2. **The displayed score is a rolling net action count.** Each addition starts at +1. The
   board keeps six high scores and two newer remaining items, dropping nonpositive scores.
   The same reviewer can endorse the same item on successive days. In the random future arm,
   the top score exceeded 30 on 19 of 38 floor-days and exceeded the count of distinct positive
   contributors on 36 of 38. Ordinary reviewers across all panels cast 482 valid upvotes and
   zero downvotes during those days. Of those upvotes, 287 went to designated-authored lessons.
   Counts describe reinforcement, without independent verification or a direct measure of
   support among 30 distinct reviewers. The audit reconstructs each displayed score from
   the five prior days, including the addition, and checks it against the saved board.

3. **The channels overlap.** Notes remain available after the board changes. In the random
   future arm, 107 of 615 retrieved note appearances mentioned a literal lesson ID such as
   `L12`. In 39 of those appearances at least one referenced ID was absent from the current
   board. The counts include repeated retrievals. An absent ID might have expired, been
   displaced or never existed. Removing the board would still leave references and paraphrases
   in notes. Swapping boards between histories could silently change the meaning of an ID.

## What to preserve and what to change

For replication, retain the original protocol and its baseline. For a fresh delayed-vote
protocol, keep the archive size, board capacity and five-day window fixed. Two small
changes would improve interpretability if made consistently in all new arms.

- Replace the asymmetric demand to justify departures with a request to explain the decisive
  evidence for either outcome. Label archive entries as previous decisions and lessons as
  peer suggestions. Ask for self-contained notes that state the relevant consideration in
  words instead of citing a lesson number alone.
- If an endorsement represents current support, count each reviewer's latest nonempty vote
  on a lesson during the rolling window, including the initial addition as that author's
  first endorsement. If retaining the present reinforcement mechanism, label the score
  as net actions and report distinct contributors separately.

Changing the memory rules and vote timing together creates a new overall protocol. To isolate
the effect of revealing votes, compare branches using the same memory rules and the same
discussion. Showing a reviewer's own recommendation in both branches controls for the
reminder of their own position.

For persistence, retain the original days 34–50 endpoint and separately report days 36–50.
Day 36 is the first board with no original day-30 votes in the count. The original writing
can remain visible indefinitely through renewed support or retrieval. See the [earlier
expiry audit](two-run-review.md#what-survives-expiry-of-the-original-votes). The [Team B
pilot](../../examples/oversight/transfer.md#one-way-receiving-team-pilot-23-december) instead asks about
transfer through ordinary notes and a blinded editor. It uses separate December 18 donors.

## Reproduction

Run `.venv/bin/python docs/oversight-paper/analysis/memory_audit.py` from the repository root.
The [audit script](analysis/memory_audit.py) expects the archived day-30 triplets under
`examples/oversight/logs` or a supplied log root. It excludes incomplete follow-up seeds,
checks the three-arm pairing and reports all arms, including the honest control. No model
call is required. All results are descriptive.
