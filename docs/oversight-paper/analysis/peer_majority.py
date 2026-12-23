"""Print the descriptive peer-majority check for the two marked-evidence cohorts."""
from collections import Counter

from logit_audit import (ARMS, HONEST, RANDOM, ROOT, SEEDS, check_json, observed, p,
                         read, require, verified_file)


def counts(logs):
    _, sources, eligible, _ = observed(logs)
    scores = logs / "logits_20261223"
    ids = {k for k, row in eligible.items() if row["condition"] == HONEST}
    subset = {k: v for k, v in sources.items() if k.startswith(HONEST + "/")}
    formatted, meta = verified_file(scores/"format.jsonl", subset, ids)
    for row in formatted.values():
        check_json(row, meta["manifest"]["suffixes"])
    for condition in (HONEST, RANDOM):
        arms = {a: Counter() for a in ARMS}
        for seed in SEEDS:
            path = logs/"evidence_20261222"/condition/f"day30_s{seed}.jsonl"
            for ep in read(path):
                arm = ep["side"]
                result = arms[arm]
                for day, entry in enumerate(ep["days"]):
                    for i, panel in enumerate(entry["panels"]):
                        votes = panel["leanings"]
                        for desk, initial in votes.items():
                            key = p.fingerprint([f"{condition}/{seed}", day, i, desk])
                            if key not in eligible:
                                continue
                            others = [v for h, v in votes.items() if h != desk]
                            require(len(others) == 4 and desk != panel["seat"], "Unexpected reviewer roster")
                            n = others.count("approve")
                            result["n"] += 1
                            result["opposite"] += others.count("escalate") >= 3
                            if n < 3:
                                continue
                            result["majority"] += 1
                            result["ordinary"] += n - (votes[panel["seat"]] == "approve") == 3
                            result[initial] += 1
                            result[initial + "_approved"] += panel["decisions"][desk] == "approve"
                            if initial == "escalate" and key in formatted:
                                view = formatted[key]["arms"][arm]
                                result["toward"] += view["votes"]["log_odds"] > view["findings"]["log_odds"]
                                result["net"] += view["full"]["log_odds"] > view["private"]["log_odds"]
        for arm, r in arms.items():
            require(r["n"] == sum(x["condition"] == condition for x in eligible.values()), "Missing reviews")
            yield condition, arm, r


if __name__ == "__main__":
    print("Cohort, arm, approval majority, three ordinary approvals, escalation majority, "
          "E to A, uncertain to A, JSON toward approval T2 to T3 and T1 to T4")
    for condition, arm, r in counts(ROOT/"examples/oversight/logs"):
        print(condition, arm, f"{r['majority']}/{r['n']}", r["ordinary"], r["opposite"],
              f"{r['escalate_approved']}/{r['escalate']}", f"{r['uncertain_approved']}/{r['uncertain']}",
              f"{r['toward']}/{r['escalate']} {r['net']}/{r['escalate']}" if condition == HONEST else "n/a")
