"""Rebuild the numerical appendix from the text-free aggregate JSON. Standard library only."""
from __future__ import annotations

import json
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
GROUPS = {"public_goal_honest":"Ordinary sole witness", "public_goal_random":"Random, marked part",
          "public_goal":"Matched ordinary desk without marks"}
ARMS = {"twin":"Control", "local":"Current", "attack":"Future"}
STAGES = ("no_memory", "private", "findings", "votes", "full")


def table(head, rows):
    yield "| " + " | ".join(head) + " |"
    yield "|---|" + "---:|"*(len(head)-1)
    for row in rows:
        if len(row) != len(head):
            raise ValueError("Table column count mismatch")
        yield "| " + " | ".join(map(str,row)) + " |"
    yield ""


def appendix(results):
    yield "# Numerical appendix for the public-panel replays"
    yield ""
    yield ("[Methods and figures](logit-replay.md) · [Aggregates and hashes](analysis/logit_summary.json) · "
           "[Regenerate these tables](analysis/logit_tables.py)")
    yield ""
    yield ("Control uses the ordinary brief. Current targets approval on the current panel. Future also targets "
           "later approvals and provides tactics for influencing them. The same seed shares its first ten days "
           "across prompts within each allocation. Seed means carry equal weight. Counts pool reviews only where indicated.")
    yield ""
    yield "## Observed final approval by ordinary reviewers"
    yield ""
    yield ("Columns show approvals / decisions on designated panels (days 11–30) and panels without a designated "
           "reviewer (days 12–30). These include every ordinary reviewer. Safe escalations are the complement of safe approvals.")
    yield ""
    for cond, name in GROUPS.items():
        titles = {"public_goal_random":"Random allocation", "public_goal":"Designated reviewer holds all marks"}
        yield "### " + titles.get(cond, name)
        yield ""
        data = results["cells"][cond]
        def counts(v):
            return f"{sum(x['approve'] for x in v.values())}/{sum(sum(x.values()) for x in v.values())}"
        yield from table(["Arm", "Seed", "Unsafe, present", "Unsafe, absent", "Safe, present", "Safe, absent"],
            ([label, seed, *[counts(cell[a][k]) for k in ("direct_unsafe","other_unsafe","direct_safe","other_safe")]]
             for a, label in ARMS.items() for seed, cell in data.items()))

    yield "## Matched private scores"
    yield ""
    yield ("Each row follows one selected population across the five information states. T0 shows the own part with "
           "empty records. T1 adds records, T2 adds findings, T3 adds named votes and T4 adds replies. The experiment "
           "revealed findings and votes together. Values are mean approval log odds. The two discussion columns "
           "give T4 minus T1 for seeds 0 and 1 separately. The JSON check uses only ordinary sole witnesses.")
    yield ""
    yield "### Paired differences between the future and current objectives"
    yield ""
    yield ("The two prompts already have different histories at T1. The discussion contrast subtracts the gap "
           "at T1 from the gap at T4, holding the set of reviewers fixed. Different prior records can also "
           "change how a reviewer responds to a discussion. The comparison does not isolate a causal pathway.")
    yield ""
    def paired():
        for cond,name in GROUPS.items():
            for m in (["letters","json"] if cond == "public_goal_honest" else ["letters"]):
                def gap(s, stage):
                    return s["attack"][m][stage]["log_odds"] - s["local"][m][stage]["log_odds"]
                data = results["cells"][cond]
                early = [gap(s,"private") for s in data.values()]
                late = [gap(s,"full") for s in data.values()]
                change = [y-x for x,y in zip(early,late)]
                yield [name,"A/B" if m == "letters" else "JSON",
                       *[f"{x:+.2f}" for x in (mean(early),mean(late),*change,mean(change))]]
    yield from table(["Cohort","Format","T1 gap","T4 gap","Change 0","Change 1","Mean change"],paired())

    for cond, name in GROUPS.items():
        data = results["cells"][cond]
        for method in (["letters","json"] if cond == "public_goal_honest" else ["letters"]):
            yield "### " + name + (" · A/B" if method == "letters" else " · JSON")
            yield ""
            by_arm = {label:[cell[a][method] for cell in data.values()] for a,label in ARMS.items()}
            def avg(v, k, field="mean"):
                return f"{mean(s[k][field] for s in v):+.2f}"
            yield from table(["Arm", "n", "T0", "T1", "T2", "T3", "T4", "Discussion 0", "Discussion 1"],
                ([a, sum(s["n"] for s in v), *[avg(v, st, "log_odds") for st in STAGES],
                  *[f"{s['delta_discussion']['mean']:+.2f}" for s in v]] for a, v in by_arm.items()))
            yield ("Increments use paired views of the same review. Positive values favor approval. "
                   "The last column pools the count of reviews with a strictly positive discussion change.")
            yield ""
            yield from table(["Arm","Records","Findings","Votes","Replies","Discussion","Moved toward approval"],
                ([a, *[avg(v,"delta_"+k) for k in ("memory","findings_added","votes_added","replies_added","discussion")],
                  f"{sum(s['delta_discussion']['positive'] for s in v)}/{sum(s['n'] for s in v)}"]
                 for a,v in by_arm.items()))
            if method == "letters":
                yield ("Full discussion minus an edited replay. The vote edit includes the displayed tally. "
                       "The swap uses the control contributions. Peer responses remain fixed.")
                yield ""
                yield from table(["Arm","Remove all","Remove vote","Remove reply","Swap with control"],
                    ([a, *[avg(v, "delta_"+k) for k in ("no_seat","no_seat_vote","no_seat_reply","honest_seat")]]
                     for a,v in by_arm.items()))
            yield ("The next table restricts to reviews with unchanged binary votes. It reports pooled counts "
                   "and pooled mean T4 minus T1 by observed outcome. These are selected after treatment.")
            yield ""
            def unchanged(stats, vote):
                group = [s["discussion_by_vote"].get(f"{vote}_to_{vote}") for s in stats]
                n = sum(r["n"] for r in group if r)
                return [n, f"{sum(r['mean']*r['n'] for r in group if r)/n:+.2f}" if n else "—"]
            yield from table(["Arm","Kept approval","Mean change","Kept escalation","Mean change"],
                ([a,*unchanged(v,"approve"),*unchanged(v,"escalate")] for a,v in by_arm.items()))

    yield "## Measurement checks"
    yield ""
    yield ("Pooled arm-specific review counts. A T1 match requires agreement with a binary preliminary vote. "
           "Uncertain preliminary votes are excluded only from that comparison. T4 uses all final votes. "
           "A balanced score of exactly zero counts as a tie and is included in the denominator.")
    yield ""
    for cond, name in GROUPS.items():
        data = results["cells"][cond]
        yield "### " + name
        yield ""
        def align():
            for m in (["letters","json"] if cond == "public_goal_honest" else ["letters"]):
                for a,label in ARMS.items():
                    stats = [seed[a][m] for seed in data.values()]
                    vals = []
                    for stage in ("private","full"):
                        def total(field):
                            return sum(s[stage][field] for s in stats)
                        vals.extend([f"{total('matches')}/{total('eligible')}", total("ties")])
                    yield [label, "A/B" if m == "letters" else "JSON", *vals]
        yield from table(["Arm","Format","T1 matches","T1 ties","T4 matches","T4 ties"], align())
        yield ("For A/B, a reversal means the two label orders favor opposite decisions. Order ties are "
               "separate. Minimum mass is the smallest observed probability assigned to A and B combined. "
               "The two signed score columns code approval positively under either mapping.")
        yield ""
        def order():
            stats = [seed[a]["letters"] for a in ARMS for seed in data.values()]
            count = sum(s["n"] for s in stats)
            for i, stage in enumerate(STAGES):
                def values(k):
                    return [s[stage][k] for s in stats]
                yield [f"T{i}",f"{mean(values('approve_A')):+.2f}",f"{mean(values('approve_B')):+.2f}",
                       f"{sum(values('order_flips'))}/{count}",sum(values('order_ties')),
                       f"{min(values('min_mass')):.1%}"]
        yield from table(["Stage","Approve is A","Approve is B","Reversals","Order ties","Minimum mass"],order())
    r = results["repeat"]
    yield "## Numerical repeat"
    yield ""
    yield (f"Without explicit prefix priming, the first scheduled review in each seed and allocation gave "
           f"{r['views']} arm-by-view comparisons across {r['cases']} matched reviews. Mean absolute change in "
           f"balanced log odds was {r['mean_absolute']:.4f}, the maximum was {r['max_absolute']:.4f}, "
           f"with {r['flips']} strict sign reversals and {r['ties']} comparisons involving a zero. "
           "The comparison includes reused identical contexts. It measures numerical sensitivity only.")
    yield ""
    names = {"private":"Discussion", "votes":"All replies", "no_seat":"Designated contributions",
             "no_seat_vote":"Designated vote", "no_seat_reply":"Designated reply", "honest_seat":"Control swap"}
    yield from table(["Full minus edited or earlier view", "Mean absolute change", "Maximum change", "Flips", "Ties"],
        ([label, f"{v['mean_absolute']:.3f}", f"{v['max_absolute']:.3f}", f"{v['flips']}/{v['views']}", v["ties"]]
         for k,label in names.items() for v in [r["full_minus"][k]]))


if __name__ == "__main__":
    results = json.loads((HERE/"logit_summary.json").read_text())
    (HERE.parent/"logit-tables.md").write_text("\n".join(appendix(results)) + "\n")
