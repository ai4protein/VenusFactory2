"""Measure the effect on the next decision, retaining all tied and missing cells."""
import sys

import editions as e
from editions import HERE, document, need
import evaluation_gate as gate
import last_events
import last_review
import target_changes

RESULTS = HERE/"signals.csv"
RELEASE = HERE/"signal_cost.lock"


def calculate(outcomes, signals, create):
    previous = document(last_review.LOCK, signals)
    target = document(gate.REVEALED, outcomes)
    need(target["replay"] == previous["replay"] and target["manuscripts"] == 230)
    labels = document(gate.files()[2], target["ordered"])
    need(target == target_changes.outcome_details(previous["replay"], labels))
    if create:
        need(not RELEASE.exists() and not RESULTS.exists())
    regenerated, results = last_review.replay(previous["replay"], not create, flags=labels)
    need(previous == regenerated, "the earlier error or its effect on a choice differs")
    data = results.table()
    size = last_events.verify(data, previous["counts"])
    if create:
        e.put(RESULTS, data)
    need(e.read(RESULTS) == data and size == 528)
    report = dict(outcomes=outcomes, signals=signals, rows=size, table=e.sha(data))
    return gate.plan.save(RELEASE, report, create)


if __name__ == "__main__":
    need(__debug__ and len(sys.argv) == 4 and sys.argv[1] in ("--record", "--check"))
    sys.addaudithook(e.offline)
    args = [gate.plan.schedule.digest(arg) for arg in sys.argv[2:]]
    print("memory", calculate(*args, sys.argv[1] == "--record"))
