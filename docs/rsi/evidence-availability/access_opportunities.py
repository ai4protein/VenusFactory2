"""Can past choices teach the reviewer? Use only fitting and feedback journals on supplements."""
from collections import Counter
from pathlib import Path
import re
import sys

import access_admission as intake
import access_forecast as f
import availability as a
from availability import HERE, document, home, need, order, pack, put, read, sha
import pages
import verify_forecasts as peer
from agent.scientist.evidence_lab import forecast_review as q
from agent.scientist.evidence_lab import audit_policy as p

sys.path.insert(0, str(a.PREVIOUS))
try:
    import text_fields
finally:
    sys.path.pop(0)
need(Path(text_fields.__file__).resolve() == a.PREVIOUS / "text_fields.py")
read(a.PREVIOUS / "text_fields.py", intake.EARLIER["text_fields.py"])

ROLES = ("fit", "wave1", "wave2", "wave3", "wave4")
EVENTS = ("harmful_install", "beneficial_install", "harmful_return", "beneficial_return")
OBSERVED = ("wrong_install", "false_refusal", "wrong_return", "missed_return")
LOCAL = ("FORECASTS.md", "access_forecast.py", "verify_forecasts.py", "test_forecasts.py",
         "access_opportunities.py", "test_opportunities.py")
LOCK = HERE / "teaching.lock"
RESULT = HERE / "opportunities.json"


def eligibility(pin):
    record = document(intake.REPORT, pin)
    seal = document(intake.LOCK, record["plan"])
    need(read(intake.LOCK) == intake.protocol(seal["collection"]))
    need(record["sample"]["sufficient"] and record["sample"]["missing"] == [])
    assignment = document(home() / "panels.json", record["assignment"])
    need(set(assignment) == set(intake.screen.MINIMUM))
    used, cases = set(), set()
    for key in assignment:
        n = len(assignment[key])
        need(record["sample"]["sizes"][key] == n >= intake.screen.MINIMUM[key])
        for group in assignment[key]:
            need(group["group"] not in used and len(group["works"]) == 8)
            used.add(group["group"])
            for work in group["works"]:
                need(work not in cases and bool(re.fullmatch("[a-f0-9]{64}", work)))
                cases.add(work)
    need(len(cases) == record["sample"]["articles"] == 8*len(used))
    return assignment, document(pages.RESULT, seal["collection"])


def specification(pin):
    eligibility(pin)
    code = {}
    for module in (p, q):
        path = Path(module.__file__).resolve()
        need(path.parent == HERE.parents[2]/"src"/"agent"/"scientist"/"evidence_lab")
        code[path.name] = sha(read(path))
    return pack(dict(assignment=pin, code=code, roles=ROLES, threshold=1000,
                     files={k: sha(read(HERE / k)) for k in LOCAL}))


def encode(row):
    value = f.features(row, text_fields.clean)
    peer.attributes(row, text_fields.clean, value)
    return [*value.values, value.band]


def teaching(assignment, report, stream=pages.read_pages):
    """Determine requested identities before examining any flag."""
    wanted = {tag for role in ROLES for group in assignment[role] for tag in group["works"]}
    blocked = {tag for role in set(assignment)-set(ROLES) for group in assignment[role] for tag in group["works"]}
    need(wanted and blocked and wanted.isdisjoint(blocked))
    data = {}
    for _, row in stream(report):
        k = order("entry", row["id"])
        if k not in wanted:
            continue
        need(k not in data and row["inEPMC"] == "Y" and row["hasSuppl"] in ("Y", "N"))
        data[k] = [encode(row), int(row["hasSuppl"] == "Y")]
    need(set(data) == wanted)
    return {r: [[data[tag] for tag in group["works"]] for group in assignment[r]] for r in ROLES}


def decode(panel):
    need(type(panel) is list and len(panel) == 8)
    points, truth = zip(*panel, strict=True)
    need(all(type(v) is int and v in (0, 1) for v in truth))
    values = tuple(f.Features(tuple(x[:-1]), x[-1]) for x in points)
    return values, truth


def path(reference, examples, known, index):
    cases = tuple(reference.case(x) for x in examples)
    series = f.references(reference, cases, known)
    displays = f.path(series, known, index % 4)
    peer.verify_series(reference, examples, known, cases, series)
    peer.verify_path(known, series, index % 4, displays)
    return cases, series, displays


def margins(cost, action, count):
    threshold = 1000*count
    install = cost[1]-cost[0]
    back = cost[2]-cost[0] if cost[2] is not None else 0
    possible = (install >= threshold, install <= -threshold, back >= threshold, back <= -threshold)
    observed = (action == 1 and possible[0], action == 0 and possible[1],
                action == 2 and possible[2], action == 0 and possible[3])
    return [k for k, yes in zip((*EVENTS, *OBSERVED), possible + observed, strict=True) if yes]


def opportunities(reference, panels):
    frequencies, distinct = Counter(), Counter()
    summaries = []
    for i, (points, labels) in enumerate(panels):
        _, _, displays = path(reference, points, labels[:4], i)
        active = set()
        trial = []
        for step, (tags, menu, action) in enumerate(displays, 1):
            result = labels[step:step+1] if step < 4 else labels[4:]
            losses = q.Review(menu, action, result).losses()
            expected = tuple(None if t is None else sum((1000*y-x)**2 for x, y in zip(t.new, result, strict=True))
                             for t in menu.tracks)
            need(losses == expected)
            names = margins(losses, action, len(result))
            if losses[2] is not None:
                names.append("return_available")
            names.append(("kept", "installed", "returned")[action])
            frequencies.update(names)
            active.update(names)
            trial.append([list(tags), action, list(losses)])
        distinct.update(active)
        summaries.append(trial)
    keys = ("return_available", "kept", "installed", "returned", *EVENTS, *OBSERVED)
    need(sum(frequencies[v] for v in ("kept", "installed", "returned")) == len(panels)*4)
    return (dict(journals={k: distinct[k] for k in keys}, decisions={k: frequencies[k] for k in keys},
                 summary=sha(pack(summaries))), summaries)


def count_decision(counts, waves):
    need(set(counts) == set(ROLES))
    problems = []
    for name in ROLES:
        minimum = 32 if name == "fit" else 8
        if min(counts[name]) < minimum:
            problems.append(name+":rare_label")
    if not problems or set(waves) == set(ROLES[1:]):
        need(set(waves) == set(ROLES[1:]))
        for key in EVENTS:
            hits = [w["journals"][key] for w in waves.values()]
            if sum(hits) < 6:
                problems.append(key+":few_groups")
            if sum(n > 0 for n in hits) < 2:
                problems.append(key+":few_waves")
    else:
        need(not waves)
    return problems


def evaluate(records):
    train = {key: tuple(map(decode, records[key])) for key in ROLES}
    counts = {k: [sum(y == b for _, truth in value for y in truth) for b in (0, 1)]
              for k, value in train.items()}
    summary, log, fit = {}, {}, None
    if all(min(counts[key]) >= (32 if key == "fit" else 8) for key in ROLES):
        control = f.fit(train["fit"])
        peer.verify_fit(train["fit"], control)
        fit = control.describe()
        for key in ROLES[1:]:
            summary[key], log[key] = opportunities(control, train[key])
    causes = count_decision(counts, summary)
    return dict(support=counts, reviews=summary, unmet=causes, sufficient=not causes), dict(
        control=fit, diagnostics=log, records=records)


def run(args):
    need(len(args) == 2 and args[0] in ("--plan", "--record", "--check"))
    mode, key = args
    need(re.fullmatch("[a-f0-9]{64}", key))
    archive = home() / "teaching.json"
    if mode != "--check":
        need(not RESULT.exists() and not archive.exists())
    if mode == "--plan":
        print("teaching plan", put(LOCK, specification(key)))
        return
    plan = document(LOCK, key)
    need(read(LOCK) == specification(plan["assignment"]))
    sample, report = eligibility(plan["assignment"])
    current, trace = evaluate(teaching(sample, report))
    token = put(archive, pack(trace), mode == "--record")
    receipt = dict(protocol=key, evidence=token, **current)
    print("feasible", current["sufficient"], current["unmet"])
    print("opportunities", put(RESULT, pack(receipt), mode == "--record"))


if __name__ == "__main__":
    run(sys.argv[1:])
