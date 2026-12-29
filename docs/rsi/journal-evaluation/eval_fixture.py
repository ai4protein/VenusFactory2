"""Small artificial journals for deterministic tests. Does not open any file."""

from random import Random

import eval_inputs as ei
import retrieval
from transport import digest, pack
import trial

ARMS = ei.ARMS
UNITS = (80, 81, 82)
WAVES = ((1, 2), (3, 4), (5, 6), (7, 8))


def make_evidence(scope=5, constant=False):
    rng = Random(13291)

    def value():
        return 250000 if constant else rng.randrange(1, 1001) * 1000

    def panel():
        return tuple(tuple(value() for i in range(4)) for k in range(8))

    ids = [j for w in WAVES for j in w] + list(UNITS)
    data = {
        key: {j: tuple(panel() for t in range(3 if j in UNITS else 4)) for j in ids}
        for key in ei.CLASSES
    }
    extra = {j: tuple(value() for i in range(8)) for j in UNITS} if scope == 5 else None
    return ei.Evidence(WAVES, UNITS, data, extra)


def offers():
    def p(**kw):
        return trial.Program(dict(trial.INITIAL.export(), **kw))

    return (
        p(credit="j", approve=1),
        p(choose=["add", "m", "a"], approve=1),
        p(credit="j", weight="u", choose=["sub", "d", "s"], approve="r"),
        p(choose="h", partition="q", approve=1),
        p(weight=0, choose="a", approve=0),
    )


def make_author(scope=5, arm="matched"):
    p, q, r, s, t = offers()
    by_arm = {
        "matched": (p, q, r, s, t),
        "reassigned": (None, p, p, trial.INITIAL, q),
        "absent": (r, s, t, None, None),
    }
    items = by_arm[arm][:scope]
    return ei.Author(
        items,
        tuple(None if x is None else "learning" for x in items),
        tuple(None if x is None else "credit" for x in items),
    )


def archive():
    out = {}
    design = ei.study.design
    for phase in (ei.study.FIRST, ei.study.NEXT):
        records = []
        for batch in design.schedule(phase):
            for b, a, g in batch:
                seq = make_author(5, a)
                p = seq.offers[g - 1]
                current = [trial.INITIAL] + [s for s in seq.offers[: g - 1] if s is not None]
                proposal = (
                    None
                    if p is None
                    else dict(algorithm=p.export(), aim=seq.aims[g - 1], lever=seq.levers[g - 1])
                )
                old = current[-1].export()
                v = (p or current[-1]).export()
                records.append(
                    dict(
                        block=b,
                        arm=a,
                        generation=g,
                        case=design.case(phase, b, a, g),
                        status="valid" if p is not None else "failed_delivery",
                        draft=v,
                        proposal=proposal,
                        changed=[k for k in ei.study.LEVERS if old[k] != v[k]],
                    )
                )
        out[phase] = records
    return out


def synthetic_full(scope=5):
    """Constant, noninformative features and made-up commitment rows."""
    plan = "d" * 64
    methods = ei.blind.f
    openings = {p: [] for p in methods.STAGES}
    commitments = {}
    for name, rows in openings.items():
        for j, s, k in methods.addresses(ei.SIZE, name):
            nonce = digest(pack(["mock", j, s, k]))
            idx = (k + 5 * j + s) % 12
            rows.append([j, s, k, idx, nonce])
            commitments[j, s, k] = methods.bind(plan, j, s, k, idx, nonce)
    manifest = dict(plan=plan, size=ei.SIZE, openings={k: len(v) for k, v in openings.items()})
    row = [[0] * 12 for i in range(12)]
    matrix = {j: ([row] * 8, [row] * 9) for j in range(500, ei.SIZE)}
    answers = {k: dict(plan=plan, phase=k, rows=openings[k]) for k in ei.allowed(scope, True)}
    return (manifest, matrix, commitments), answers


def fake_scores(ids=UNITS, constant=False):
    rng = Random(419226)

    def value():
        return 250000 if constant else rng.randrange(1, 1001) * 1000

    return {
        j: {k: tuple(tuple(value() for t in range(4)) for m in range(8)) for k in retrieval.SCORES}
        for j in ids
    }
