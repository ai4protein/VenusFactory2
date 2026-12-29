"""Commit observation-only choices before release of B2. Fully offline after writer verification."""

from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
import sys

import blind
import masked
import open_keys
import write_rules as writers
from decisions import World
from experience import ARMS
from feasibility import SCREEN
from retrieval import outcomes
from transport import HERE, digest, need, pack, write

CODE = HERE / "readout.lock"
CLOSED = HERE / "actions.lock"
TRIAL = HERE / "mask_test.json"
BASE = HERE / "common_actions.json"
ORDERS = tuple((b, a) for b in range(8) for a in ARMS)
DATA = ("decisions.py", "readout.py", "test_readout.py", "READOUT.md")


def path(b, arm):
    need((b, arm) in ORDERS)
    return HERE / f"actions_{b}_{arm}.json"


def antecedents():
    ident = writers.identity()
    need(
        (HERE / writers.ARCHIVE).read_bytes()
        == pack(dict(method=ident, outputs=writers.signature_local(HERE)))
    )
    source = [writers.METHOD, *(HERE / name for name in (writers.ARCHIVE, *writers.FILES, *DATA))]
    return blind.signature(source)


def signature():
    seal = pack(antecedents())
    need(not CODE.is_symlink() and CODE.read_bytes() == seal)
    return digest(seal)


def files():
    return [BASE, *(path(*o) for o in ORDERS)]


def header():
    need({p for p in HERE.glob("actions_*_*.json")} == set(files()[1:]))
    return dict(
        method=signature(),
        observations=digest(open_keys.OUTPUT[1].read_bytes()),
        choices=blind.signature(files()),
    )


def lock():
    seal = pack(header())
    need(CLOSED.read_bytes() == seal and not CLOSED.is_symlink())
    return digest(seal)


def freeze():
    need(not any(p.exists() for p in [CODE, CLOSED, TRIAL, *files(), *open_keys.OUTPUT[1:]]))
    need(writers.verify()["accounting"]["advance"])
    write(CODE, antecedents())
    print("observation authorization", signature())


def release(key):
    need(key == signature() and not open_keys.OUTPUT[2].exists())
    need(not any(p.exists() for p in [CLOSED, TRIAL, *files()]))
    need(writers.verify()["accounting"]["advance"])
    data = open_keys.local(1)
    need(key == signature())
    blind.retain(open_keys.OUTPUT[1], data)
    opened = open_keys.public(1)
    print("B indices disclosed", sum(len(pair[1]) for pair in opened.values()), "records", len(opened))
    print(
        "later paper 4",
        sum(len(pair[1]) == 4 for pair in opened.values()),
        "later paper 8",
        sum(len(pair[1]) == 8 for pair in opened.values()),
    )


def surface(matrix, keys, beta, groups, hide=False):
    """Do not use any sealed answer to build, train or select a policy."""
    targets = groups["target"]
    support = [j for b in groups["support"] for j in b]
    need(set(keys) == set(matrix) == set(targets) | set(support))
    need(len(set(keys)) == len(targets) + len(support))
    need(all(len(keys[j][1]) == 4 for j in targets))
    need(all(len(keys[j][1]) == 8 for j in support))
    if hide:
        matrix = matrix.copy()
        for j in targets:
            a, b = matrix[j]
            matrix[j] = [a, [*b[:4], None, None, None, None]]
    data = outcomes(matrix, keys, beta)
    return {k: data[k] for k in ("mrr", "reverse")}


def histories(facts):
    need(facts["accounting"]["advance"])
    logs = facts["logs"]
    need(len(logs) == 96)
    seen = {}
    for log in logs:
        key = log["block"], log["arm"]
        seq = seen.setdefault(key, [])
        need(key in ORDERS and log["generation"] == len(seq) + 1)
        need(log["case"] == writers.case(*key, log["generation"]))
        seq.append(log["proposal"])
    need(set(seen) == set(ORDERS) and all(len(x) == 4 for x in seen.values()))
    return seen


def build(block, observations, groups, offers, save):
    """One process owns a block. No shared mutable state or provider calls."""
    world = World(observations, groups)
    base = pack(world.base())
    if block == 0 and save:
        blind.retain(BASE, world.base())
    hashes = []
    for arm in ARMS:
        row = world.trajectory(offers[block, arm])
        p = path(block, arm)
        if save:
            blind.retain(p, row)
        buf = pack(row)
        need(len(buf) < 6_000_000 and buf == p.read_bytes() and not p.is_symlink())
        hashes.append(digest(buf))
    return digest(base), hashes


def compute(workers, save=False):
    key = signature()
    need(type(workers) is int and 1 <= workers <= 4)
    if save:
        need(not open_keys.OUTPUT[2].exists() and not CLOSED.exists() and not TRIAL.exists())
    else:
        lock()
    offers = histories(masked.read(HERE / writers.FILES[3]))
    groups = masked.plan()["groups"]
    obs = surface(
        masked.inputs(1),
        open_keys.public(1),
        masked.read(SCREEN)["coefficients"],
        groups,
        hide=not save,
    )
    print("verified observation payload", digest(pack(obs)), flush=True)
    with ProcessPoolExecutor(max_workers=workers, mp_context=get_context("spawn")) as pool:
        pending = [pool.submit(build, b, obs, groups, offers, save) for b in range(8)]
        for b, future in enumerate(pending):
            check, hashes = future.result()
            need(digest(BASE.read_bytes()) == check)
            need(hashes == [digest(path(b, v).read_bytes()) for v in ARMS])
            print("block", b, "three histories verified", flush=True)
    need(key == signature())
    if save:
        need(not open_keys.OUTPUT[2].exists())
        write(CLOSED, header())
        print("sealed actions", lock())
    else:
        result = dict(
            choices=lock(),
            matrix_pages_suppressed=4 * len(groups["target"]),
            payload=digest(pack(obs)),
            sequences=len(offers),
            identical=True,
        )
        if not TRIAL.exists():
            need(not open_keys.OUTPUT[2].exists())
        blind.retain(TRIAL, result)
        print("identical with hidden matrices unavailable", result["matrix_pages_suppressed"])


if __name__ == "__main__":
    args = sys.argv[1:]
    if args == ["--freeze"]:
        freeze()
    elif len(args) == 2 and args[0] == "--observe":
        release(args[1])
    elif len(args) == 2 and args[0] in ("--record", "--replay"):
        compute(int(args[1]), save=args[0] == "--record")
    else:
        raise ValueError("Use --freeze, --observe with digest or --record/--replay with worker count")
