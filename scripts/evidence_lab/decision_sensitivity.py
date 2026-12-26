"""Exploratory action audit conditional on received proposals and their actual parents."""
from itertools import product
import statistics

if __package__:
    from . import analyze_feedback as analysis
else:
    import analyze_feedback as analysis

runner = analysis.runner
fb = runner.fb


def shadow(h):
    """Hold the nonreplication probability at its initial value, leaving other guards unchanged."""
    if h["decision"] == "failed":
        return "failed"
    rule = {"gate_z": h["parent"]["threshold"], "audit_z": 1.0}
    if not fb.admission(h["gate"], rule):
        return "reject"
    return "accept" if fb.audit_reason(h["audit"], rule) == "replicated" else "rollback"


def summarize(histories, outcomes, checks):
    by_slot = {h["slot"]: h for history in histories.values() for h in history}
    groups = []
    outcomes = [dict(d) for d in outcomes]
    for d in outcomes:
        h = by_slot[d["slot"]]
        d["previous_rule"] = shadow(h)
    result = next(r for r in analysis.policy_contrasts(outcomes, checks) if r["comparator"] == "previous_rule")
    result["comparator"] = "static_nonreplication"
    for dimension in ("reason", "generation", "arm"):
        values = sorted({d[dimension] for d in outcomes})
        for label in values:
            selected = [d for d in outcomes if d[dimension] == label]
            valid = [d for d in selected if d["decision"] != "failed"]
            g = [d["next_gain"] for d in valid]
            groups.append(dict(grouping=dimension, name=label, slots=len(selected), valid=len(g),
                               repeated=sum(x["reason"] == "repeated_policy" for x in selected),
                               helped_if_adopted=sum(x > fb.FLOOR for x in g),
                               hurt_if_adopted=sum(x < -fb.FLOOR for x in g),
                               tied=sum(abs(x) <= fb.FLOOR for x in g),
                               average_next_gain=statistics.fmean(g) if g else None,
                               action_changed=sum(d["decision"] != d["previous_rule"] for d in valid)))
    by_path = {(row["task"], row["draw"], row["generation"], row["arm"]): row for row in outcomes}
    sensitivity = []
    for g in range(2, 5):
        pairs = []
        same_parent = 0
        for task in runner.SERIES:
            key = ("-".join(task[:2]), task[2], g)
            shown, hidden = [by_path[(*key, arm)] for arm in fb.ARMS]
            same_parent += by_slot[shown["slot"]]["parent"] == by_slot[hidden["slot"]]["parent"]
            if "failed" not in (shown["decision"], hidden["decision"]):
                pairs.append(shown["proposal_gain"] - hidden["proposal_gain"])
        sensitivity.append(dict(generation=g, paired_slots=len(runner.SERIES), equal_parents=same_parent,
                                valid_pairs=len(pairs), visible_wins=sum(x > fb.FLOOR for x in pairs),
                                masked_wins=sum(x < -fb.FLOOR for x in pairs),
                                ties=sum(abs(x) <= fb.FLOOR for x in pairs),
                                conditional_difference=statistics.fmean(pairs) if pairs else None))
    return {"static_comparison.csv": [result], "reasons.csv": groups, "valid_pairs.csv": sensitivity}


def audit(base):
    histories, receipts = runner.run(base)
    data = {(p, e): fb.load(base, p, e, locked=True) for p, e in product(fb.PANELS, fb.ENDPOINTS)}
    outcomes, _, _, _, checks = analysis.rows_and_effects(histories, receipts, data)
    return summarize(histories, outcomes, checks)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    for name, rows in audit(runner.BASE).items():
        path = runner.BASE / name
        text = analysis.as_csv(rows)
        if args.write:
            with path.open("x", encoding="utf8", newline="\n") as f:
                f.write(text)
        else:
            runner.check(path.read_text(encoding="utf8") == text, "Unexpected diagnostic: " + name)
        print(name, text, sep="\n")
