"""Single assignment of alternatives, with separate adaptation and evaluation files."""

import secrets

import external_protocol as p

# isort: split
# The preceding module registers the frozen evaluators before import.
from external_protocol import digest, inputs, need, pack

f = inputs.blind.f
KEYS = p.PRIVATE / "order.json"
ENVELOPES = {phase: p.PRIVATE / (phase + ".json") for phase in p.PHASES}


def permute(source):
    indices = list(range(p.DIM))
    source.shuffle(indices)
    f.permutation(indices)
    return indices


def tag(plan, entry):
    j, s, k, value, pos, salt = entry
    return digest(pack(["journal-external-v1", plan, j, s, k, digest(pack(value)), pos, salt]))


def construct(plan, roster, data, rng, salt):
    need(len(roster) == p.TOTAL)
    orders, nonces = [], set()
    blocks = {name: [] for name in p.PHASES}
    for j, row in enumerate(roster):
        orders.append([permute(rng), permute(rng)])
        for s, (side, order) in enumerate(zip(row["panels"], orders[j], strict=True)):
            scores = f.score([data[loc] for loc in side], order, s)
            for k, q in enumerate(p.COLUMNS[s]):
                phase = "terminal" if (j >= 24 and s == 1 and k >= 4) else "visible"
                nonce = salt()
                need(f.hexadecimal(nonce) and nonce not in nonces)
                nonces.add(nonce)
                entry = [j, s, k, scores[q], order.index(q), nonce]
                blocks[phase].append(entry)
    counts = {k: len(rows) for k, rows in blocks.items()}
    need(counts == p.COUNT and len(nonces) == 4096)
    mask = {key: [tag(plan, row) for row in rows] for key, rows in blocks.items()}
    need(len({v for group in mask.values() for v in group}) == 4096)
    return orders, blocks, {"method": plan, "counts": counts, "commitments": mask}


def generate(plan):
    p.authenticate(plan)
    p.assert_clear([p.PRIVATE, p.MASK, p.REVIEW, p.OBS, p.CHECKED, p.RELEASE])
    roster = p.read(p.allocation.PANEL)["positions"]
    p.prevent([], [p.MASK, KEYS, *ENVELOPES.values()], allow_source=True)
    p.PRIVATE.mkdir(mode=0o700)
    material = inputs.blind.take(roster)
    orders, blocks, receipt = construct(plan, roster, material, secrets.SystemRandom(), lambda: secrets.token_hex(32))
    p.write(KEYS, {"method": plan, "orders": orders})
    for name in p.PHASES:
        p.write(ENVELOPES[name], {"method": plan, "phase": name, "rows": blocks[name]})
    return p.write(p.MASK, receipt)


def authorized(plan, phase, mask, rows, used=None):
    need(phase in p.PHASES and mask["method"] == plan and mask["counts"] == p.COUNT)
    need(set(mask) == {"method", "counts", "commitments"})
    need(set(mask["commitments"]) == set(p.PHASES))
    seen, occupied = (set(), set()) if used is None else used
    for address, entry, token in zip(p.vertices(phase), rows, mask["commitments"][phase], strict=True):
        j, s, k, matrix, pos, nonce = entry
        need(all(type(v) is int for v in entry[:3]) and tuple(entry[:3]) == address)
        need(type(pos) is int and 0 <= pos < 12 and (j, s, pos) not in occupied)
        need(f.hexadecimal(nonce) and nonce not in seen)
        f.check_matrix(matrix)
        need(tag(plan, entry) == token)
        seen.add(nonce)
        occupied.add((j, s, pos))
    need(len(rows) == p.COUNT[phase])
    return seen, occupied


def slice_rows(rows, i):
    return [r for r in rows if r[0] // 32 == i]


def external(plan, mask, phase, used=None, create=False):
    if create:
        bundle = p.read(ENVELOPES[phase])
        need(set(bundle) == {"method", "phase", "rows"})
        need(plan == bundle["method"] and phase == bundle["phase"])
        rows = bundle["rows"]
        authorized(plan, phase, mask, rows, used)
        for i, name in enumerate(p.shards(phase)):
            p.write(name, slice_rows(rows, i))
        return rows
    rows = []
    for i, name in enumerate(p.shards(phase)):
        group = p.read(name)
        need(group and group == slice_rows(group, i))
        rows.extend(group)
    authorized(plan, phase, mask, rows, used)
    return rows
