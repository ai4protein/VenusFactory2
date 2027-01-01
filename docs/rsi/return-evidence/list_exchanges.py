"""Describe exchanges on the sealed decisions. Never run an editor or change a ranking."""
import sys

from archive_client import HERE, document, need, put, pack, sha, read
import assessment_inputs as source
import choice_archive as archive
import paired_edits as trial
import read_exchanges as public
from score_information import weights

PLAN = "64e476c361386ac218574cc420f1864b8e33cdbb63a3242cce00823e2fb28ac6"
BASE = "3babbb63288f962ee0fcdbf763c92765e7324d002d7e58f2b1a1ae2cb39d50c5"
SAMPLE = "d0318f6ff2a332a3510398ade11014aa4ce91460ae100d7b0a7090591ee6fecc"
FULL = (1 << 80) - 1


def classes(rows):
    """Return each spelling group as an 80-bit set."""
    out = [0] * 4
    need(len(rows) == 80)
    for i, fields in enumerate(rows):
        need(len(fields) == 12 and fields[3] in (0, 1000) and fields[6] in (0, 1000))
        need(fields[8] in (0, 250, 500, 750, 1000))
        k = 2 * int(fields[8] > 0) + int(bool(fields[3] or fields[6]))
        out[k] |= 1 << i
    need(sum(out) == FULL)
    return out


def exchange(groups, before, after, truth):
    need(before.bit_count() == after.bit_count() == 16)
    sets = before & ~after, after & ~before, before & after
    return [[v for k in sets for v in ((k & mask).bit_count(), (k & mask & truth).bit_count())]
            for mask in groups]


def count_positions(rows, left, right, truth):
    by_shape = [[0] * 6 for _ in range(4)]
    for i, v in enumerate(rows):
        a = (left >> i) & 1
        b = (right >> i) & 1
        if not (a or b):
            continue
        tag = 2 if v[8] else 0
        if v[3] == 1000 or v[6] == 1000:
            tag += 1
        col = 4 if a == b else (2 if b else 0)
        by_shape[tag][col] += 1
        by_shape[tag][col+1] += (truth >> i) & 1
    return by_shape


def masks(picks, left, right, field):
    a, = picks[left][field]
    if right == "quadratic":
        b, = picks[left][right]
    else:
        b, = picks[right][field]
    need(0 <= a <= FULL and 0 <= b <= FULL and a.bit_count() == b.bit_count() == 16)
    return a, b


def tally(frames, votes, vectors, labels, independent=False):
    table = {k: [[0] * 6 for _ in public.CLASSES] for k in public.key_rows()}
    comparisons = list(public.contrasts())
    need(set(vectors) == set(labels) == {idx for ids, panel in frames.values() for idx in ids})
    for name, (ids, panel) in frames.items():
        scores = {s: weights(panel, s != "all", independent) for s in public.SAMPLES}
        for j, idx in enumerate(ids):
            found, cases = next(votes)
            need(found == idx and len(cases) == 12)
            rows, truth = vectors[idx], labels[idx]
            need(0 <= truth <= FULL)
            groups = classes(rows)
            amounts = [(s, w[j]) for s, w in scores.items() if j in w]
            for record in cases:
                selections = trial.second.extract(record) if independent else trial.first.paths(record)
                for arm, other, ranking in comparisons:
                    a, b = masks(selections, arm, other, ranking)
                    if independent:
                        values = count_positions(rows, a, b, truth)
                    else:
                        values = exchange(groups, a, b, truth)
                    for sample, amount in amounts:
                        item = table[name, sample, arm, other, ranking]
                        for dst, src in zip(item, values, strict=True):
                            for col, value in enumerate(src):
                                dst[col] += amount * value
    need(next(votes, None) is None)
    return table


def run(args):
    need(len(args) == 2 and args[0] in ("--record", "--check") and args[1] == BASE)
    create = args[0] == "--record"
    if create:
        need(not any(path.exists() for path in (public.LOCK, HERE / public.CHANGES, HERE / public.EXCHANGES)))
    pins = {f: sha(read(HERE / f)) for f in public.FILES}
    need(pins["EXCHANGES.md"] == PLAN)
    result, primary, assignments, roles = public.inputs(BASE, SAMPLE)
    held = document(source.TARGET, result["outcomes"])
    need(held["role"] == "target" and held["independent"] is True)
    sealed = archive.confirmed(held["previous"])
    need(document(source.CHECKED, held["previous"])["decisions"] == result["decisions"])
    _, spec = source.available(sealed["support"])
    need(spec["count"] == held["n"] and spec["assignment"] == result["assignment"])
    registry = document(source.VIEW.STATUS, spec["positions"])
    need(document(source.VIEW.LOCK, registry["lock"])["sample"] == SAMPLE)
    frames = source.frames(document(source.VIEW.private("groups"), registry["data"]["groups"]))
    inputs = document(source.VIEW.private("target"), registry["data"]["target"])
    vectors = {int(k): entry["target"] for k, entry in inputs.items()}
    matches = source.marked(document(source.labels("target"), held["labels"]), held["n"], "target")
    result = tally(frames, archive.restore(sealed), vectors, matches, independent=not create)
    public.inspect(result, primary, roles)
    outputs = {public.EXCHANGES: public.render(result), public.CHANGES: public.differences(primary, assignments)}
    handles = {k: put(HERE / k, data, create) for k, data in outputs.items()}
    note = dict(sources=pins, tables=handles, results=BASE, sample=SAMPLE)
    print("Post hoc analysis", put(public.LOCK, pack(note), create))


if __name__ == "__main__":
    run(sys.argv[1:])
