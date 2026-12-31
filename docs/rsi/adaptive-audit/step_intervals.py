"""Descriptive uncertainty for the 60 pre-existing adjacent-revision summaries."""
import csv
from hashlib import sha256
import io
from itertools import product
import json
import sys

import numpy as np

from table_review import ROOT, ARMS, UNIT, check, checked, records

SCALE = 5*UNIT
SERIES = ("draft", "judge", "native", "benefit")
KEYS = tuple(product(ARMS, SERIES, range(1, 6)))
OUTPUT = "step_intervals.csv"
SUMMARY = ("gained", "lost", "tied", "positive_units", "negative_units", "net_units")


def differences(meta):
    n = meta["journals"]
    check(96 <= n <= 384 and meta["blocks"] == 12, "dimensions")
    data = np.full((3, 4, 6, 12, n), -1, dtype=np.int64)
    for b in range(12):
        for r in records(f"cell_{b:02d}.csv", meta, "history generation journal_slot"):
            h = ARMS.index(r["history"])
            g, j = int(r["generation"]), int(r["journal_slot"])
            check(int(r["block"]) == b and 0 <= g < 6 and 0 <= j < n, "position")
            vals = [int(r[k]) for k in ("draft", "judge", "native", "judge_empty")]
            check(min(vals) >= SCALE//12 and max(vals) <= SCALE, "range")
            check(data[h, 0, g, b, j] == -1, "repeated cell")
            data[h, :, g, b, j] = vals
    check(np.min(data) >= 0 and np.all(data[:, :, :2] == data[:1, :, :2]), "paired start")
    data[:, 3] = data[:, 1] - data[:, 3]
    return np.diff(data, axis=2).reshape(len(KEYS), 12, n)


def counts(rng, size, rows):
    picks = rng.integers(size, size=(rows, size), dtype=np.int64)
    out = np.zeros((rows, size), dtype=np.int64)
    np.add.at(out, (np.arange(rows)[:, None], picks), 1)
    return out


def crossed(x, draws=50000, chunk=127):
    """Aggregate by sampled journals before weighting the paired writers."""
    k, writers, journals = x.shape
    check(x.dtype == np.int64 and writers == 12 and 2 <= journals <= 384, "matrix")
    check(np.max(x) <= 2*SCALE and np.min(x) >= -2*SCALE, "overflow bound")
    check(2*SCALE*writers*journals < 2**53 and chunk > 0 and draws > 0, "draws")
    wr, jr = [np.random.Generator(np.random.PCG64(i)) for i in (307294, 307295)]
    matrix = x.reshape(k*writers, journals).astype(np.float64)
    out = np.empty((k, draws), dtype=np.int64)
    for first in range(0, draws, chunk):
        m = min(chunk, draws-first)
        w, j = counts(wr, writers, m), counts(jr, journals, m)
        panels = (matrix @ j.T.astype(np.float64)).reshape(k, writers, m).astype(np.int64)
        out[:, first:first+m] = np.einsum("kwd,dw->kd", panels, w)
    return out


def components(x):
    pos, neg = x[x > 0], x[x < 0]
    return (pos.size, neg.size, x.size-pos.size-neg.size, int(pos.sum()), int(neg.sum()), int(x.sum()))


def render(meta):
    labels = "history series generation action"
    decomposed = {(r["history"], r["series"], int(r["generation"])):
                  tuple(int(r[name]) for name in SUMMARY)
                  for r in records("decomposition.csv", meta, labels) if r["action"] == "all"}
    check(set(decomposed) == set(KEYS), "step grid")
    x = differences(meta)
    for k, delta in zip(KEYS, x, strict=True):
        check(components(delta) == decomposed[k], "published decomposition")
    plan = json.loads(checked("estimates.json", meta["files"]["estimates.json"]))
    check(plan["draws"] == 50000 and plan["seed"] == 307294 and
          plan["bounds"] == [1250, 48749], "resampling contract")
    registered = {r["effect"]: r for r in plan["effects"]}
    bounds = np.sort(crossed(x), axis=1)[:, [1250, 48749]]
    denom = 12*meta["journals"]*SCALE
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(["history", "series", "from", "to", *SUMMARY, "denominator",
                     "low_units", "high_units", "mean", "low", "high"])
    for key, pair in zip(KEYS, bounds, strict=True):
        arm, series, g = key
        total = decomposed[key][-1]
        low, high = map(int, pair)
        if arm == "matched" and series == "benefit" and g >= 2:
            original = registered["benefit_step_" + str(g)]
            check((original["numerator"], original["denominator"]) == (total, denom)
                  and original["intervals"]["joint"][:2] == [low, high], "primary interval")
        writer.writerow([arm, series, g-1, g, *decomposed[key], denom, low, high,
                         *(f"{v/denom:.9f}" for v in (total, low, high))])
    return stream.getvalue().encode("ascii")


def run(args):
    check(len(args) == 2 and args[0] in ("--write", "--check"), "command")
    check(np.__version__ == "2.5.5", "NumPy version")
    meta = json.loads(checked("effects.lock", args[1]))
    payload = render(meta)
    path = ROOT/OUTPUT
    check(not path.is_symlink() and path.resolve() == path, "destination")
    if args[0] == "--write":
        with path.open("xb") as f:
            f.write(payload)
    check(path.read_bytes() == payload, "table differs")
    print("descriptive steps", len(KEYS), "journals", meta["journals"], sha256(payload).hexdigest())


if __name__ == "__main__":
    run(sys.argv[1:])
