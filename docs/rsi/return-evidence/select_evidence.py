"""Compare evidence from every historical selector with the same initial reviewer."""
from collections import Counter
import sys

from archive_client import HERE, document, need, pack, put, read, sha
from prior_pool import EARLIER
import teach_intake as stage
import match_editors as original
import full_wave
import replay_wave as replay
import teaching as train
import casebooks as cases

PREV = stage.projection.old.PREVIOUS
PLAN, SIX = original.PLAN, original.SIX
LOCK = HERE / "selectors.lock"
STATUS = HERE / "comparisons.json"
METHODS = ("SELECTION.md", "select_evidence.py", "test_select_evidence.py")
NAMES = ("missed", "harmful_install", "harmful_return", "other")


def kind(message):
    chosen, _, data = message
    fields = dict(zip(replay.COLUMNS, data, strict=True))
    need(fields["r"] in (0, 1000) and chosen in (0, 1, 2))
    option = 1 + fields["r"] // 1000
    need(fields["w"] == int(chosen == option) * 1000)
    if chosen == 0 and fields["y"] > 0:
        return NAMES[0]
    if chosen == option and fields["y"] < 0:
        return NAMES[option]
    return "other"


def describe(messages):
    need(len(messages) == 6)
    items = Counter(kind(m) for m in messages)
    return {key: items[key] for key in NAMES}


def composition(choices, lessons):
    """One row per writer and selector. Count only experiences visible in the message."""
    need(len(choices) == 12 and len(lessons) == 384)
    groups = []
    for j, block in enumerate(choices):
        need(set(block) == set(cases.ARMS))
        for arm in cases.ARMS:
            picked = block[arm]
            ids = [e.pair for e in picked]
            need(ids == sorted(set(ids)) and len(ids) == 6 and 0 <= min(ids) <= max(ids) < 384)
            numbers = cases.message(picked)
            tally = describe(numbers)
            groups.append(dict(block=j, arm=arm, counts=tally, distinct_examples=len(set(numbers)),
                               journals=len({lessons[k][0] for k in ids})))
    return groups


def assemble(key, series, rows):
    record = document(stage.CAPACITY, key)
    need(record["eligible"] is True and not record["unmet"])
    labels = document(stage.LABELS, record["seal"])
    x, y, groups = stage.matrices(labels["plan"])
    teaching = full_wave.lessons(groups, x, y)
    result = record["controls"]
    forms = [train.p.Polynomial.parse("rank", f) for f in result["formulas"]]
    common = train.common(forms)
    fit = train.fit_articles(teaching["fit"])
    score = full_wave.LargeWave(fit, teaching["first"])
    books, counts = full_wave.first_wave(common, score)
    need(pack(counts) == pack(record["teaching"]) and not counts["failed"])
    first = cases.selectors(series)
    plain = original.original(rows)
    need([{k: None if v is None else v.encode() for k, v in z.items()} for z in first] == plain)
    choices, audit = cases.compare(books, first)
    check = replay.History(x, y)
    recounted = replay.verify_first(check, result, groups, counts)
    neighbors = original.verify(recounted, plain, choices, audit)
    report = dict(**audit, adjacent=neighbors, policies=sha(pack(plain)),
                  experience=composition(choices, teaching["first"]),
                  persistence_possible=all(u["changed"] >= 6 for u in neighbors.values()))
    return report, (teaching, common, first, choices)


def spec(training, authors, delivery):
    status = document(stage.CAPACITY, training)
    need(status["eligible"] is True and not status["unmet"])
    need(document(PREV / "authoring.lock", authors)["plan"] == PLAN)
    need(document(PREV / "delivery.lock", delivery)["phase"] == SIX)
    old = {k: sha(read(PREV / k)) for k in ("verify_usage.py", "verify_clients.py")}
    current = {k: sha(read(HERE / k)) for k in METHODS}
    inherited = {k: sha(read(EARLIER / k)) for k in ("match_editors.py", "OUTCOMES.md")}
    return pack(dict(training=training, authors=authors, delivery=delivery,
                     readers=old, checks=current, inherited=inherited))


def compute(key):
    record = document(LOCK, key)
    inputs = [record[k] for k in ("training", "authors", "delivery")]
    need(pack(record) == spec(*inputs))
    result, data = assemble(inputs[0], *original.history(*inputs[1:]))
    return dict(lock=key, **result), data


def run(args):
    need(args and args[0] in ("--plan", "--record", "--check"))
    if args[0] == "--plan":
        need(len(args) == 4 and not STATUS.exists())
        print("selector plan", put(LOCK, spec(*args[1:])))
        return
    new = args[0] == "--record"
    need(len(args) == 2 and (not new or not STATUS.exists()))
    report, _ = compute(args[1])
    print("capacity", report["passed"], report["unmet"])
    print("differences", report["gaps"])
    print("adjacent", report["adjacent"])
    print("comparisons", put(STATUS, pack(report), new))


if __name__ == "__main__":
    run(sys.argv[1:])
