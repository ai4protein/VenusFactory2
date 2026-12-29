"""Commit proposed versions, masked decisions, then terminal losses in that order."""
import json
import sys

import revise
import exposure
from contest import Contest, plan
from folds import HERE, ROOT, digest, pack, need, save, project, contexts, load
from gate_table import results, SIZES
from menu import close
from evaluation import mask
from crosscheck_table import verify as independent
from deletion import summarize as drop_blocks

PREV = HERE.parent / "reviewer-transfer"
SEALED = HERE.parents[3] / "lag-validation" / "reviewer-transfer" / "upgrade-test.json"
FLOW = HERE / "assignment.json"
EXPOSURE = HERE / "exposure.json"
LOCK = HERE / "choices.json"
CHALLENGE = HERE / "mask.json"
TEST = HERE / "evaluation.json"
RESULTS = HERE / "results.json"
SENSITIVITY = HERE / "deletion.json"


def exact(path, obj, create):
    if create and not path.exists():
        save(path, obj)
    need(not path.is_symlink() and path.read_bytes() == pack(obj))


def program():
    files = [p for p in HERE.iterdir() if p.suffix in (".py", ".txt", ".md") and p.name != "README.md"]
    files += [HERE/name for name in (*revise.FILES, "archive.lock", "assignment.json", "exposure.json")]
    return digest(pack({p.name:digest(p.read_bytes()) for p in files}))


def authorized(create):
    proposals = revise.verify()
    need(proposals["accounting"]["advance"] is True)
    feedback = json.loads((HERE/"feedback.json").read_bytes())
    observed = exposure.summarize(feedback, proposals)
    exact(EXPOSURE, observed, create)
    return Contest.from_logs(proposals["logs"]), observed


def reconstruct():
    # Require authoring verification at the sole private-data entry point.
    authorized(True)
    need(not any(p.exists() for p in (LOCK, TEST, RESULTS, CHALLENGE)))
    sys.path.insert(0, str(PREV))
    from schedule import roles
    from projection import load_roster, test_batch
    archive = json.loads((PREV/"assignment.json").read_bytes())
    data, groups, seen = load_roster()
    slots = roles(groups, seen)
    need(digest(pack(slots)) == archive["roles"])
    batches, flow = [], []
    for i, (g, pairs, slot) in enumerate(zip(groups, data, slots, strict=True)):
        prior = archive["periods"][i]
        batch, meta = test_batch(pairs, g, seen, slot["reserve"], slot["fit"])
        for field in ("train_articles", "train_journals"):
            need(meta[field] == prior[field])
        need(meta["test"] == SIZES[i] == prior["reserved"])
        need(meta["seen"] == prior["reserved_seen"])
        del meta["detectable"]  # estimates specific to the preceding experiment
        batches.append(batch)
        flow.append(meta)
    summary = dict(roles=archive["roles"], periods=flow, seal=digest(pack(batches)))
    exact(SEALED, batches, True)
    exact(FLOW, summary, True)
    print(pack(summary).decode())


def inputs(path):
    raw = path.read_bytes()
    facts = json.loads(FLOW.read_bytes())
    need(not path.is_symlink() and digest(raw) == facts["seal"])
    prior = json.loads((PREV/"assignment.json").read_bytes())
    need(prior["roles"] == facts["roles"])
    batches = json.loads(raw)
    for i, (n, batch, entry) in enumerate(zip(SIZES, batches, facts["periods"], strict=True)):
        need(digest(pack(batch)) == entry["signature"])
        need(len(batch["rows"]) == entry["test"] == n == prior["periods"][i]["reserved"])
        need(len(batch["seen"]) == len(batch["strict"]) == len(batch["order"]) == n)
        need(all(type(x) is bool for x in batch["strict"]+batch["seen"]))
        need(n - sum(batch["strict"]) == entry["tied"])
        need(sum(batch["seen"]) == entry["seen"] == prior["periods"][i]["reserved_seen"])
        for k in ("train_articles", "train_journals"):
            need(entry[k] == prior["periods"][i][k])
        for row in batch["rows"]:
            need(len(row) == 2)
            for p, y in row:
                need(len(p) == len(y) == 20)
                need(all(type(x) is int and 0 <= x <= 1000000 for x in p))
                need(all(type(x) is int and x in (0, 1) for x in y))
    return [batch["rows"] for batch in batches]


def blind(rows, ctx):
    prior, sets, models = ctx
    return [[project(row, prior, sets, models) for row in group] for group in mask(rows)]


def terminal(rows, frames, ctx):
    prior, sets, models = ctx
    output = []
    for batch, expected in zip(rows, frames, strict=True):
        group = []
        for row, masked in zip(batch, expected, strict=True):
            actual, _ = close(row, row, prior, models, sets)
            need([case.features for case in actual] == [z[0] for z in masked])
            group.append([case.losses for case in actual])
        output.append(group)
    return output


def changed(rows):
    return [[[[p, y[:16]+[1-v for v in y[16:]]] for p, y in row] for row in batch]
            for batch in rows]


def evaluate(op, pin):
    need(op in ("freeze", "invert", "release", "check"))
    ledger, observed = authorized(False)
    method = program()
    if op == "freeze":
        need(not any(p.exists() for p in (LOCK, CHALLENGE, TEST, RESULTS)))
    elif op in ("invert", "release"):
        need(digest(LOCK.read_bytes()) == pin)
    rows = inputs(TEST if op == "check" else SEALED)
    original = load()
    ctx = original["prior"], *contexts(original, True)
    transformed = changed(rows) if op == "invert" else rows
    frames = blind(transformed, ctx)
    decisions = dict(method=method, **plan(ledger, frames))
    exact(LOCK, decisions, op == "freeze")
    need(program() == method)
    choice = digest(LOCK.read_bytes())
    print("choices", choice, flush=True)
    if op == "freeze":
        return
    if op == "check":
        need(pack(blind(changed(rows), ctx)) == pack(frames))
    stamp = dict(choices=choice, inverted=sum(SIZES)*8, masked=decisions["input_digest"])
    exact(CHALLENGE, stamp, op == "invert")
    if op == "invert":
        print(stamp["inverted"], "inverted")
        return
    writing = op == "release"
    exact(TEST, json.loads((SEALED if writing else TEST).read_bytes()), writing)
    need(inputs(TEST) == rows)
    values = terminal(rows, frames, ctx)
    summary = results(ledger, decisions, values, observed)
    independent(decisions, values, summary["panels"])
    need(program() == method)
    exact(RESULTS, dict(cases=values, **summary), writing)
    # This diagnostic is separate from the prespecified decision above.
    dropped = drop_blocks(decisions, values)
    for name, gain in dropped["full"]["overall"]["gains"].items():
        if name.startswith("final_"):
            arm = name.removeprefix("final_")
            expected = (summary["summary"][arm]["shared"][4]["loss"] -
                        summary["summary"]["matched"]["shared"][4]["loss"])
        else:
            expected = summary["limits"][name]["mean"]
        need(abs(gain-expected) < 1e-9)
    exact(SENSITIVITY, dropped, writing)
    print("checks", summary["checks"], digest(RESULTS.read_bytes()))


if __name__ == "__main__":
    args = sys.argv[1:]
    if args == ["--allocate"]:
        reconstruct()
    elif args in (["--check"], ["--freeze"]):
        evaluate(args[0][2:], None)
    else:
        need(len(args) == 2 and args[0] in ("--invert", "--release"))
        evaluate(args[0][2:], args[1])
