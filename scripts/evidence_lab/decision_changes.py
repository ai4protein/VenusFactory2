"""Descriptive audit of changes in credit and the horizon of each mistake label."""
import argparse
from collections import Counter
import csv

from . import challenge

exp, score, credit = challenge.exp, challenge.score, challenge.credit


def sign(gain):
    return int(gain > credit.FLOOR) - int(gain < -credit.FLOOR)


def horizon(records):
    rows = []
    for g in ("all", "1", "2", "3", "4"):
        counts = Counter(sign(float(r["proposal_gain"])) * sign(float(r["feedback_gain"]))
                         for r in records if g in ("all", r["generation"]))
        rows.append(dict(generation=g, same=counts[1], opposite=counts[-1], any_tie=counts[0]))
    return rows


def margins(h, state):
    t = h["parent"]["threshold"]
    return {stage: credit.signal(h[stage]) + credit.correction(state, stage, h[stage])
            - (t/(1+t) if stage == "gate" else 0.0) for stage in ("gate", "audit")}


def changed_choices(base):
    trials, _ = challenge.run(base)
    _, states, _ = exp.run(base)
    data = challenge.read(base, final=True)
    choices = {}
    with (base / "challenge/decisions.csv").open(encoding="utf8") as stream:
        for row in csv.DictReader(stream):
            if row["decision"] == row["previous"]:
                continue
            key = row["slot"]
            if key not in choices:
                p, e = row["task"].split("-")
                specs = [exp.engine.FOUNDER]
                for n in exp.FOCUS:
                    h = trials[p, e, n]
                    specs.append(exp.engine.FOUNDER if h["error"] else h["proposed"])
                t = dict(parent=specs[int(row["parent"])], proposed=specs[int(row["candidate"])], error=None)
                choices[key] = exp.evaluate(t, data[p, e], credit.initial(), (2023, 2024, 2025))
            h = choices[key]
            g, d = int(row["generation"]), int(row["learner"])
            pre, post = states[d][g-1:g+1]
            exp.check(row["decision"] == score.score_decision(h, post)
                      and row["previous"] == score.score_decision(h, pre), "Wrong transition")
            a, b = margins(h, pre), margins(h, post)
            diff = score.shift(row["decision"], row["previous"]) * h["feedback"]["gain"]
            yield dict(slot=key, learner=d, generation=g, previous=row["previous"], decision=row["decision"],
                       parent_threshold=h["parent"]["threshold"], gate_before=a["gate"], gate_after=b["gate"],
                       audit_before=a["audit"], audit_after=b["audit"], feedback_gain=h["feedback"]["gain"],
                       contribution=diff / (len(states) * len(exp.ENDPOINTS) * 2 * 12))


def tables(base=exp.BASE):
    with (base / "decisions.csv").open(encoding="utf8") as f:
        rows = horizon(list(csv.DictReader(f)))
    changes = list(changed_choices(base))
    with (base / "challenge/contrasts.csv").open(encoding="utf8") as f:
        for r in csv.DictReader(f):
            if r["section"] == "all":
                value = sum(x["contribution"] for x in changes if x["generation"] == int(r["generation"]))
                exp.check(abs(value - float(r["vs_previous"])) < 1e-12, "Contributions do not sum")
    return {"horizon.csv": score.stats.as_csv(rows), "challenge/changes.csv": score.stats.as_csv(changes)}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    args = cli.parse_args()
    for name, data in tables().items():
        path = exp.BASE / name
        if args.write:
            with path.open("x", encoding="utf8", newline="\n") as f:
                f.write(data)
        else:
            exp.check(path.read_text(encoding="utf8") == data, "Changed table " + name)
        print("verified", name)
