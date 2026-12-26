"""Audit the two frozen arms and build a follow-up list isolated from runtime policy."""
import argparse
import json

from history_control import series
from verify_series import BASE, check, check_series, crosscheck, engine, replay


def classify(pooled):
    cohorts = ("original", "external")
    keys = {(c, i) for c in cohorts for i in range(4)}
    lookup = {(r["cohort"], r["checkpoint"]): r for r in pooled}
    check(keys == set(lookup) and len(pooled) == len(keys), "Incomplete checkpoint comparison")
    return {
        "triage": "follow_up" if all(lookup[c, 3]["gain"] > 0 for c in cohorts) else "archive",
        "strictly_increasing_point_estimates": {
            c: all(lookup[c, i]["adjacent"] > 0 for i in (1, 2, 3)) for c in cohorts
        },
        "final_gain": {c: lookup[c, 3]["gain"] for c in cohorts},
    }


def build():
    rows, _ = check_series(True)
    output = {"automatic_promotion": False, "topics": {}}
    for topic in sorted(engine.TOPICS):
        evidence = [r for r in rows if r["topic"] == topic]
        primary = classify([r for r in evidence if r["field"] == "all"])
        records = json.loads((BASE / (topic + ".json")).read_text(encoding="utf-8"))
        _, _, history = replay(records)
        contrasts = list(series(topic, BASE / "no_trial_history"))
        primary.update(
            researcher_question=records[-1]["response"]["next_question"],
            scientist_id=records[-2]["id"], policy=history[-1]["active"],
            actions=[h["decision"] for h in history],
            history_minus_control_gain={r["cohort"]: r["history_gain"]
                                        for r in contrasts if r["generation"] == 3},
            field_diagnostics=[{"cohort": r["cohort"], "field": r["field"], "n": r["n"],
                                "vs_founder": r["gain"], "vs_g2": r["adjacent"],
                                "se_vs_founder": r["se"], "se_vs_g2": r["adjacent_se"]}
                               for r in evidence if r["field"] != "all" and r["checkpoint"] == 3],
        )
        output["topics"][topic] = primary
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    results = build()
    path = BASE / "leads.json"
    if args.write:
        with path.open("x", encoding="utf-8", newline="\n") as f:
            json.dump(results, f, indent=2, sort_keys=True, ensure_ascii=False)
            f.write("\n")
    else:
        check(crosscheck.compare(results, json.loads(path.read_bytes()), "triage") < 1e-15,
              "Unexpected triage output")
    for topic, record in results["topics"].items():
        print(topic, record["triage"])


if __name__ == "__main__":
    main()
