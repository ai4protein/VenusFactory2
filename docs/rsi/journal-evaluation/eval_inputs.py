"""Numerical inputs for the journal decision experiment. No openings on import."""

from dataclasses import dataclass
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
HOME = HERE.parent / "journal-transfer"
sys.path.insert(0, str(HOME))
import journal_teacher as teacher  # noqa: E402
import journal_blind as blind  # noqa: E402
import journal_capacity as capacity  # noqa: E402
import journal_cohort as study  # noqa: E402
import retrieval  # noqa: E402
from experience import ARMS  # noqa: E402
from transport import digest, need, pack  # noqa: E402
import trial  # noqa: E402

need(teacher.first.ROOT == HOME)
BLOCKS = range(8)
SIZE = 661
LEARN = tuple(tuple(range(j, j + 6)) for j in range(500, 524, 6))
IDS = tuple(range(524, SIZE))
METHODS = tuple(range(8))
CLASSES = ("mrr", "reverse")


@dataclass(frozen=True)
class Author:
    offers: tuple
    aims: tuple
    levers: tuple


def scope_check(scope):
    need(type(scope) is int and scope in (4, 5))


def authors(archive, scope):
    """Preserve failures separately from evaluation of the carried draft."""
    scope_check(scope)
    need(set(archive) == {study.FIRST, study.NEXT})
    index = {(h, a): [] for h in BLOCKS for a in ARMS}
    for phase in (study.FIRST, study.NEXT):
        records = archive[phase]
        for slot, row in zip(
            (s for g in study.design.schedule(phase) for s in g), records, strict=True
        ):
            h, a, t = slot
            need(slot == (row["block"], row["arm"], row["generation"]))
            need(row["case"] == study.design.case(phase, *slot))
            slot_history = index[h, a]
            need(len(slot_history) == t - 1)
            incoming = slot_history[-1][0] if slot_history else trial.INITIAL
            proposal = row["proposal"]
            p = study.writers.program(proposal)
            need(
                row["status"] in study.writers.STATUS
                and (p is not None) == (row["status"] == "valid")
            )
            current = p or incoming
            need(pack(row["draft"]) == pack(current.export()))
            need(
                row["changed"]
                == [k for k in study.LEVERS if incoming.export()[k] != row["draft"][k]]
            )
            slot_history.append(
                (
                    current,
                    p,
                    *((None, None) if proposal is None else (proposal["aim"], proposal["lever"])),
                )
            )
    return {
        (h, a): Author(*map(tuple, zip(*(item[1:] for item in records[:scope]), strict=True)))
        for (h, a), records in index.items()
    }


def read_authors(scope):
    return authors(
        {p: blind.load(study.files(p)[3])["logs"] for p in (study.FIRST, study.NEXT)}, scope
    )


def design_check(groups):
    need(tuple(map(tuple, groups["support"])) == LEARN)
    need(tuple(groups["target"]) == IDS)
    need(retrieval.RANGE == METHODS and len(IDS) == 137)


def allowed(scope, terminal=False):
    scope_check(scope)
    return (
        ("early", "teacher", "support")
        + (("extra",) if scope == 5 else ())
        + (("test",) if terminal else ())
    )


def positions(material, releases, scope, terminal=False):
    """Verify all authorized commitments together, including inter-stage uniqueness."""
    manifest, _, commitments = material
    names = allowed(scope, terminal)
    need(set(releases) == set(names))
    need(
        manifest["size"] == SIZE and len(commitments) == len(set(commitments.values())) == 17 * SIZE
    )
    salts, occupied, seen = set(), set(), {}
    for phase in names:
        item = releases[phase]
        need(set(item) == {"phase", "rows", "plan"})
        need(item["phase"] == phase and item["plan"] == manifest["plan"])
        opened = blind.f.decode(item["plan"], phase, item["rows"], commitments, SIZE)
        need(manifest["openings"][phase] == len(opened))
        for j, s, q, k, salt in item["rows"]:
            need((j, s, q) not in seen and opened[j, s, q] == k)
            need((j, s, k) not in occupied and salt not in salts)
            salts.add(salt)
            occupied.add((j, s, k))
            seen[j, s, q] = k
    need(len(seen) == len(salts) == len(occupied) == sum(manifest["openings"][k] for k in names))
    return seen


def integers(seq, count):
    need(type(seq) in (tuple, list) and len(seq) == count)
    need(all(type(v) is int and 0 <= v <= trial.UNIT for v in seq))
    return tuple(seq)


def checked_panel(values):
    need(type(values) in (tuple, list) and len(values) == len(METHODS))
    return tuple(integers(m, 4) for m in values)


@dataclass(frozen=True)
class Evidence:
    batches: tuple
    targets: tuple
    data: dict
    extra: dict | None


def encode(evidence, plan):
    """This post-mask packet is the only observation source for the isolated action replay."""
    units = [j for ids in evidence.batches for j in ids] + list(evidence.targets)
    return dict(
        plan=plan,
        scope=4 + int(evidence.extra is not None),
        observations=[[j, *(evidence.data[k][j] for k in CLASSES)] for j in units],
        last=None if evidence.extra is None else [[j, evidence.extra[j]] for j in evidence.targets],
    )


def decode(packet, plan, scope, batches=LEARN, targets=IDS):
    scope_check(scope)
    need(packet["plan"] == plan and packet["scope"] == scope)
    units = [j for batch in batches for j in batch] + list(targets)
    need(len(set(units)) == len(units) and len(batches) == 4 and len(targets) > 1)
    data = {k: {} for k in CLASSES}
    for j, (u, ordinary, backwards) in zip(units, packet["observations"], strict=True):
        need(type(u) is int and u == j)
        count = 3 if j in targets else 4
        for k, v in zip(CLASSES, (ordinary, backwards), strict=True):
            need(len(v) == count)
            data[k][j] = tuple(map(checked_panel, v))
    last = None
    if scope == 5:
        last = {}
        for j, (u, v) in zip(targets, packet["last"], strict=True):
            need(type(u) is int and j == u)
            last[j] = integers(v, len(METHODS))
    evidence = Evidence(batches, targets, data, last)
    need(pack(packet) == pack(encode(evidence, plan)))
    return evidence


def evidence(material, releases, scope, beta):
    """Project before any ranking. On targets only 8+4 ordinary rows are retained."""
    seen = positions(material, releases, scope)
    matrices, keys = capacity.inputs("support", releases["support"], material)
    need(tuple(keys) == tuple(range(500, SIZE)))
    for j in IDS:
        need(matrices[j][1][4:] == [None] * 4 and len(keys[j][1]) == 4)
    outcomes = retrieval.outcomes(matrices, keys, beta)
    data = {k: outcomes[k] for k in CLASSES}
    last = None
    if scope == 5:
        last = {}
        for j in IDS:
            # One fifth approval query. It is never part of a four-query outcome.
            scores = retrieval.forecasts(material[1][j][1][4], beta)
            last[j] = tuple(retrieval.quality(v, seen[j, 1, 4])[0] for v in scores)
    out = Evidence(LEARN, IDS, data, last)
    return decode(encode(out, material[0]["plan"]), material[0]["plan"], scope)


def terminal_panels(material, releases, scope, beta):
    seen = positions(material, releases, scope, True)
    result = {}
    for j in IDS:
        rows = material[1][j][1][5:9]
        truth = tuple(seen[j, 1, k] for k in range(5, 9))
        metrics = retrieval.panel(rows, truth, beta)
        result[j] = dict(zip(retrieval.SCORES, map(checked_panel, metrics), strict=True))
    return result


def fingerprint(result):
    return digest(pack(result))
