"""Score held decisions after a committed dry replay. Never fit or author a new candidate here."""

import sys

import blind
import contrasts
import crosscheck
import findings
import masked
import open_keys
import readout
import retrieval
import write_rules
from experience import ARMS
from feasibility import SCREEN
from transport import HERE, digest, need, pack, write
from valuation import SLOTS

ACCESS = HERE / "terminal.lock"
SEAL = HERE / "results.lock"
DATA = (
    "findings.py",
    "pricing.py",
    "test_findings.py",
    "crosscheck.py",
    "recheck_rank.py",
    "recheck_stack.py",
    "test_crosscheck.py",
    "adjudicate.py",
    "test_adjudicate.py",
    "ADJUDICATION.md",
)
NAMES = ("retrievers", "decisions", "diagnostics", "publishers", "estimates", "independent")


def outputs():
    return [HERE / f"score_{b}_{a}.json" for b, a in readout.ORDERS] + [
        HERE / f"{n}.json" for n in NAMES
    ]


def isolation(actions, trial, count, surface):
    expected = dict(
        choices=actions,
        matrix_pages_suppressed=4 * count,
        payload=digest(pack(surface)),
        sequences=len(readout.ORDERS),
        identical=True,
    )
    need(pack(trial) == pack(expected), "missing or inconsistent observation-only replay")


def binding():
    actions = readout.lock()
    sources = [readout.CODE, readout.CLOSED, readout.TRIAL, *(HERE / k for k in DATA)]
    return dict(actions=actions, bound=blind.signature(sources))


def challenge():
    need(not ACCESS.is_symlink() and ACCESS.read_bytes() == pack(binding()))
    return digest(ACCESS.read_bytes())


def prior():
    groups = masked.plan()["groups"]
    data = readout.surface(
        masked.inputs(1), open_keys.public(1), masked.read(SCREEN)["coefficients"], groups, hide=True
    )
    isolation(readout.lock(), masked.read(readout.TRIAL), len(groups["target"]), data)


def blank():
    need(not any(p.exists() or p.is_symlink() for p in [SEAL, *outputs()]))
    need(not any(HERE.glob("score_*_*.json")))


def freeze():
    blank()
    need(not open_keys.OUTPUT[2].exists() and not ACCESS.exists())
    need(write_rules.verify()["accounting"]["advance"])
    prior()
    write(ACCESS, binding())
    print("terminal authorization", challenge())


def release(key):
    blank()
    need(key == challenge())
    prior()
    payload = open_keys.local(2)
    need(key == challenge())
    blind.retain(open_keys.OUTPUT[2], payload)
    truth = open_keys.public(2)
    need(all(len(a) == len(b) == 8 for a, b in truth.values()))
    print("validated all late labels", len(truth), "groups", flush=True)


def reconcile(diag, accounts, n):
    """Connect the realized path to gains over the version in control immediately before each decision."""
    N = 8 * n
    need(diag["overall_denominator"] == contrasts.DEN * N)
    for a in ARMS:
        unit = accounts[a]
        sums = diag["arms"][a]["all"]
        for name, metric, multiplier in [("methods", "adapted", SLOTS), ("approvals", "approval", 1)]:
            book = unit[name]
            need(len(book) == 5 and all(x["events"]["offered"] == N * SLOTS for x in book))
            need([v["sums"]["utility"] * multiplier for v in book] == sums[metric])
        need(sums["native"][0] == sums["adapted"][0] and len(unit["native"]) == 4)
        for g, row in enumerate(unit["native"], 1):
            e = row["events"]
            need(e["rounds"] == N == sum(e.get(k, 0) for k in ("offered", "failed", "repeat")))
            need(sum(e.get("active_" + str(i), 0) for i in range(g + 1)) == N)
            results = row["sums"]
            gain = results.get("utility", 0) - results.get("keep", 0)
            need(gain * SLOTS == sums["native"][g] - sums["native"][g - 1])


def adjudicate(matrices, truth, beta, groups, base, logs, histories, read, metadata):
    """Compute complete, journal-paired outputs. Keep all arms and generations in discovery order."""
    order = groups["target"]
    need(base["order"] == order and len(set(order)) == len(order))
    need(set(truth) == set(matrices) and all(len(x) == len(y) == 8 for x, y in truth.values()))
    scores, accounts, refs = findings.materials(
        retrieval.outcomes(matrices, truth, beta), groups, base, histories, read
    )
    need(set(scores) == set(readout.ORDERS))
    diag = findings.diagnostics(scores, logs, order)
    reconcile(diag, accounts, len(order))
    audit = crosscheck.audit(matrices, truth, beta, base, histories, read, scores, refs)
    paired = findings.arrange(scores, order)
    deletion = findings.publication_sensitivity(paired, order, metadata)
    estimates = contrasts.estimate(paired)
    crosscheck.reconcile(audit, estimates)
    need(estimates["denominator"] == diag["overall_denominator"])
    return [scores[k] for k in readout.ORDERS] + [refs, accounts, diag, deletion, estimates, audit]


def retain(path, item, save):
    need(not path.is_symlink())
    body = pack(item)
    need(len(body) < 6_000_000)
    if save:
        blind.retain(path, item)
    need(path.is_file() and path.read_bytes() == body)
    return digest(body)


def compute(save):
    key = challenge()
    prior()
    need(not save or not SEAL.exists())
    facts = masked.read(HERE / write_rules.FILES[3])
    history = readout.histories(facts)
    truth = open_keys.public(2)
    print("pricing complete action set", len(history), "histories", flush=True)
    data = adjudicate(
        masked.inputs(1),
        truth,
        masked.read(SCREEN)["coefficients"],
        masked.plan()["groups"],
        masked.read(readout.BASE),
        facts["logs"],
        history,
        lambda b, a: masked.read(readout.path(b, a)),
        masked.members(1),
    )
    need(key == challenge())
    files = outputs()
    for path, value in zip(files, data, strict=True):
        retain(path, value, save)
    need(set(HERE.glob("score_*_*.json")) == set(files[: len(history)]))
    pins = blind.signature([open_keys.OUTPUT[2], *files])
    seal = retain(SEAL, dict(terminal=key, files=pins), save)
    decision = data[-2]["decision"]
    print("reconciled", data[-1]["scored"], "journal histories, 53 contrasts", seal)
    print("sustained", decision["sustained"], "below resolution", decision["below_resolution"])
    print("unsupported", {k: len(v["unsupported"]) for k, v in decision["components"].items()})


if __name__ == "__main__":
    args = sys.argv[1:]
    if args == ["--freeze"]:
        freeze()
    elif len(args) == 2 and args[0] == "--open":
        release(args[1])
    elif args in (["--score"], ["--verify"]):
        compute(save=args == ["--score"])
    else:
        raise ValueError("Use --freeze, --open with digest, --score or --verify")
