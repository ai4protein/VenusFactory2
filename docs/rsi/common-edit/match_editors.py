"""Check whether later editors actually receive different worked comparisons."""
from collections import Counter
import sys

from literature_http import HERE, document, need, pack, put, read, sha
import prepare_training as stage
import teaching as train
import casebooks as cases
import read_casebooks as replay

PREV = stage.projection.old.PREVIOUS
PLAN = "fb7cbbc2c823bc6cb8ac689297cdf68880e627b7560ec4c9f5f6f8def4dfabb0"
SIX = "0ec3e0b3219b287df09abfa9eaad463191a0f9361ac92cc7715669c43c41a7db"
LOCK = HERE / "selectors.lock"
STATUS = HERE / "comparisons.json"
KEYS = ("shared", "paired2", "paired3", "paired4", "paired5")


def history(key, delivery):
    # No assessment, journal labels or scores from the predecessor are inputs.
    import verify_usage
    import verify_clients
    need(verify_usage.PLAN == PLAN and verify_clients.SIX == SIX)
    verify_usage.run([key])
    verify_clients.run([key, delivery])
    ledger = document(PREV / "authoring.lock", key)
    entries = ledger["records"]
    data = document(PREV / "programs.json", entries["programs.json"])
    rows = verify_usage.artifact("slots.jsonl", entries["slots.jsonl"])
    need(len(rows) == 156 and len(data["series"]) == 36)
    return data["series"], rows


def original(rows):
    by = {}
    for rec in rows:
        label = rec["case"]
        root, b, a, g = label.split("-")
        need(root == "index25" and a in ("shared", "matched", "displaced", "withheld") and int(b) < 12)
        need((g == "1") == (a == "shared") and 1 <= int(g) <= 5 and (rec["rule"] is None) ==
             (rec["status"] != "valid"))
        if rec["rule"] is not None:
            by[int(b), a, int(g)] = rec["rule"]["select"]

    def current(b, arm, g):
        for k in range(g, 0, -1):
            key = (b, arm if k > 1 else "shared", k)
            if key in by:
                return by[key]
        return "100ee 100jj"
    return [dict(initial="100ee 100jj", regret=None, shared=current(b, "matched", 1),
                 displaced5=current(b, "displaced", 5), withheld5=current(b, "withheld", 5),
                 **{"paired" + str(g): current(b, "matched", g) for g in range(2, 6)}) for b in range(12)]


def verify(banks, plain, subset, audit):
    need(len(banks) == len(plain) == len(subset) == len(audit["selections"]) == 12)
    keys = ("shared", "displaced5", "withheld5", "initial", "regret")
    total = {name: [] for name in keys}
    neighbors = {name: [] for name in KEYS[1:]}
    for b, bank in enumerate(banks):
        messages = {}
        for k, rule in plain[b].items():
            receipt, shown = replay.highest(bank, rule)
            need(pack(receipt) == pack(audit["selections"][b][k]))
            need(pack(shown) == pack(cases.message(subset[b][k])))
            messages[k] = Counter(shown)
        for k in keys:
            total[k].append(sum((messages["paired5"] - messages[k]).values()))
        for left, right in zip(KEYS, KEYS[1:]):
            neighbors[right].append(sum((messages[right] - messages[left]).values()))
    unmet = []
    for k, nums in total.items():
        valid = [q for q in range(12) if nums[q] > 1]
        recent = len(set(range(6, 12)) & set(valid))
        need(audit["gaps"][k] == dict(different=nums, sufficient=len(valid), recent=recent))
        if len(valid) < (6 if k == "shared" else 4):
            unmet.append("weak_" + k)
        if k == "shared" and recent < 3:
            unmet.append("weak_recent")
    need(audit["unmet"] == unmet and audit["passed"] == (unmet == []))
    return {k: dict(different=v, changed=sum(t != 0 for t in v)) for k, v in neighbors.items()}


def assemble(key, series, rows):
    record = document(stage.CAPACITY, key)
    need(record["eligible"] is True and not record["unmet"])
    labels = document(stage.LABELS, record["seal"])
    x, y, groups = stage.matrices(labels["plan"])
    teaching = train.lessons(groups, x, y)
    result = record["controls"]
    forms = [train.p.Polynomial.parse("rank", f) for f in result["formulas"]]
    common = train.common(forms)
    fit = train.fit_articles(teaching["fit"])
    score = train.Scores(fit, teaching["first"])
    books, counts = cases.first_wave(common, score)
    need(pack(counts) == pack(record["teaching"]) and not counts["failed"])
    first = cases.selectors(series)
    plain = original(rows)
    need([{k: None if v is None else v.encode() for k, v in z.items()} for z in first] == plain)
    choices, audit = cases.compare(books, first)
    check = replay.History(x, y)
    recounted = replay.verify_first(check, result, groups, counts)
    neighbors = verify(recounted, plain, choices, audit)
    report = dict(**audit, adjacent=neighbors, policies=sha(pack(plain)),
                  persistence_possible=all(u["changed"] >= 6 for u in neighbors.values()))
    return report, (teaching, common, first, choices)


def spec(training, authors, delivery):
    need(document(stage.CAPACITY, training)["eligible"] is True)
    need(document(PREV / "authoring.lock", authors)["plan"] == PLAN)
    need(document(PREV / "delivery.lock", delivery)["phase"] == SIX)
    old = {k: sha(read(PREV / k)) for k in ("verify_usage.py", "verify_clients.py")}
    current = {k: sha(read(HERE / k)) for k in ("OUTCOMES.md", "match_editors.py", "test_match_editors.py")}
    return pack(dict(training=training, authors=authors, delivery=delivery, readers=old, checks=current))


def compute(key):
    record = document(LOCK, key)
    inputs = [record[k] for k in ("training", "authors", "delivery")]
    need(pack(record) == spec(*inputs))
    result, data = assemble(inputs[0], *history(*inputs[1:]))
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
