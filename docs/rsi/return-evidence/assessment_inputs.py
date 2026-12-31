"""Release observations and outcomes in separate stages with a complete assignment check."""
from collections import Counter
import sys

from archive_client import HERE, document, home, need, pack, put, read, sha
import assign_edits as enrollment
import paired_edits as trial
import teach_intake as stage
from split_journals import HOLD, ROLES, TRAIN

VIEW = stage.projection
DESIGN = enrollment.plan
LOCK = HERE / "measurement.lock"
SUPPORT, TARGET = HERE / "support.lock", HERE / "target.lock"
FROZEN, CHECKED, RESULTS = (HERE / k for k in ("decisions.lock", "confirmed.lock", "results.lock"))
METHODS = ("SCORING.md", "assign_edits.py", "test_assign_edits.py", "paired_edits.py", "assessment_inputs.py",
           "choice_archive.py", "status_tables.py", "score_edits.py", "read_effects.py",
           "test_assessment_inputs.py", "test_choice_archive.py", "test_score_edits.py", "REPLAY.md")


def assignments(key):
    table = document(enrollment.TABLE, key)
    need(table["source"] == sha(read(enrollment.TABLE.with_name("assign_edits.py"))))
    rows, one, two, selected = enrollment.account(table["verified"])
    need(one["signed"] == two["signed"] == table["protocol"])
    need(table["entries"] == enrollment.restore(rows) and len(table["entries"]) == 108)
    need(table["possible"] == selected["persistence_possible"])
    need(len(table["pairs"]) == 864 and len(table["details"]) == 216)
    verified = DESIGN.approved(table["protocol"])
    practice = document(HERE / "exercise.json", verified["exercise"])
    for path, pin in practice["supplemental"].items():
        need(path in ("paired_edits.py", "test_full_wave.py", "test_select_evidence.py"))
        read(HERE / path, pin)
    need(len(practice["supplemental"]) == 3 and practice["cells"] == 1152)
    need(selected["passed"] is True and not selected["unmet"])
    selection = document(HERE / "selectors.lock", selected["lock"])
    report = document(stage.CAPACITY, selection["training"])
    need(report["eligible"] is True and not report["unmet"])
    history = document(stage.LABELS, report["seal"])
    lock = document(stage.LOCK, history["plan"])
    need(pack(lock) == stage.spec(lock["positions"]))
    return table, selected, report, history, lock["positions"]


def specification(key):
    table, selected, _, _, pin = assignments(key)
    index = document(VIEW.STATUS, pin)
    need(index["rows"]["support"] == index["rows"]["target"] == index["pairs"] - 783)
    need(index["rows"]["target"] >= 96)
    return pack(dict(assignment=key, positions=pin, blocks=12, arms=DESIGN.ARMS,
                     studies=HOLD, count=index["rows"]["support"], protocol=table["protocol"],
                     distinct=selected["persistence_possible"],
                     files={k: sha(read(HERE / k)) for k in METHODS}))


def plan(key):
    report = document(LOCK, key)
    need(pack(report) == specification(report["assignment"]))
    return report


def frames(groups):
    """Reconstruct the two journal clusterings, including empty targets."""
    seen, result = {}, {}
    need(len(groups) >= 879)
    for i, (role, venue, remove) in enumerate(groups):
        need(role in ROLES and type(venue) is int and type(remove) is bool)
        need(i == 0 or ROLES.index(role) >= ROLES.index(groups[i - 1][0]))
        need(venue >= 0 and (venue in seen or venue == len(seen)))
        need(seen.setdefault(venue, role) == role)
        need((i < 783) == (role in TRAIN) and (not remove or role in HOLD))
    count = Counter(v for v, k, _ in groups)
    need(all(count[k] == n for k, n in TRAIN.items()))
    for name in HOLD:
        ids = tuple(j for j, row in enumerate(groups) if row[0] == name)
        result[name] = (ids, trial.stats.Panel(name, tuple(groups[j][1] for j in ids),
                                               tuple(groups[j][2] for j in ids)))
    need([j for ids, _ in result.values() for j in ids] == list(range(783, len(groups))))
    return result


def labels(side):
    need(side in ("support", "target"))
    return home() / (side + "_labels.json")


def marked(data, count, side):
    need(set(data) == {str(j) for j in range(783, 783 + count)})
    need(all(set(row) == {side} for row in data.values()))
    return {int(k): trial.first.t.lists.flags(v[side]) for k, v in data.items()}


def available(key):
    status = document(SUPPORT, key)
    trial_plan = plan(status["measurement"])
    need(status["role"] == "support" and status["previous"] == status["measurement"])
    read(labels("support"), status["labels"])
    return status, trial_plan


def project(side, previous, new):
    need(side in ("support", "target") and type(new) is bool)
    saved = SUPPORT if side == "support" else TARGET
    if new:
        paths = [saved, labels(side), RESULTS]
        if side == "support":
            paths += [TARGET, labels("target"), FROZEN, CHECKED]
        need(not any(k.exists() for k in paths))
    if side == "support":
        digest = previous
    else:
        from choice_archive import confirmed
        validated = confirmed(previous)
        digest = document(SUPPORT, validated["support"])["measurement"]
    record = plan(digest)
    pin = record["positions"]
    index = document(VIEW.STATUS, pin)
    roster = document(VIEW.LOCK, index["lock"])["sample"]
    case, source = VIEW.allocation(roster)
    data = VIEW.build(case, VIEW.source.verified(source), side)
    recounted = stage.matrix_review.stage(pin, side)
    need(pack(data) == pack(recounted))
    codes = marked(data, record["count"], side)
    need(len(codes) == record["count"] == index["rows"][side])
    locked = dict(measurement=digest, previous=previous, role=side, labels=sha(pack(data)),
                  n=len(codes), independent=True)
    put(labels(side), pack(data), new)
    print(side, len(codes), "shared labels confirmed", put(saved, pack(locked), new))


def make_actors(spec):
    table, _, report, history, key = assignments(spec["assignment"])
    need(key == spec["positions"])
    x, y, groups = stage.matrices(history["plan"])
    training = stage.pool.lessons(groups, x, y)
    base, controls, common = stage.teaching.baseline(training)
    need(pack(base) == pack(report["controls"]) and common is not None)
    fit = stage.teaching.fit_articles(training["fit"])
    return (fit, controls, base, common, table["entries"]), frames(groups)


def observations(key):
    release, spec = available(key)
    actors, panels = make_actors(spec)
    index = document(VIEW.STATUS, spec["positions"])
    vectors = {k: document(VIEW.private(k), index["data"][k]) for k in ("support", "target")}
    matches = document(labels("support"), release["labels"])
    masks = marked(matches, spec["count"], "support")
    need(all(v.keys() == matches.keys() for v in vectors.values()))
    need(release["n"] == len(matches) and release["independent"] is True)
    data = {}
    lists = trial.first.t.lists
    for indices, panel in panels.values():
        for n in indices:
            k = str(n)
            need(all(set(vectors[side][k]) == {side} for side in vectors))
            first = lists.Marked(lists.Document.load(vectors["support"][k]["support"]), masks[n])
            second = lists.Document.load(vectors["target"][k]["target"])
            data[n] = first, second
    need(len(data) == spec["count"])
    return actors, panels, data


def run(args):
    need(len(args) == 2)
    name, key = args
    if name in ("--plan", "--confirm"):
        if name == "--plan":
            need(not any(x.exists() for x in (SUPPORT, FROZEN, CHECKED, TARGET, RESULTS)))
        print("measurement", put(LOCK, specification(key), name == "--plan"))
        return
    need(name in ("--record-support", "--check-support", "--record-target", "--check-target"))
    project(name.rsplit("-", 1)[1], key, name.startswith("--record-"))


if __name__ == "__main__":
    run(sys.argv[1:])
