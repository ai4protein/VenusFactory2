"""Paired early and late gains from two released monthly tables. See PACE.md."""
import argparse
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import re

import numpy as np


HERE = Path(__file__).resolve().parent
PROTOCOL = "6077be955e04ed7c232ae63c6fc3986d8a8e1741655cd506290ce377c4bd5255"
FIELDS = ("bioinformatics", "cancer_biology")
MONTHS = tuple(f"{2024+i//12:04}-{i%12+1:02}" for i in range(30))
ARMS = ("matched", "ordinary", "displaced", "withheld")
VIEWS = ("matched", *("matched_minus_"+a for a in ARMS[1:]))
STEPS = ("G2_G1", "G3_G2", "G4_G3", "G5_G4", "early", "late", "late_minus_early")
MEASURES = ("corrected_gain", "flag_gain", "review_gain")
PARTS = ("initial", "alignment", "size_penalty", "reference_loss", "corrected",
         "zero_credit", "credit_effect", "first_update", "update_effect")
VARIABLES = ("C", "D", "J", "M", "H", "K", "A", "T", "product", "square")
DRAWS, SEED = 50_000, 361701
UNIT = 1_000_000
OUTPUT = ("pace.csv", "pace.lock")


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(data):
    return sha256(data).hexdigest()


def checked(root, name, signature):
    path = root/name
    need(path.resolve() == path and path.is_file(), "Missing or redirected "+name)
    need(bool(re.fullmatch("[0-9a-f]{64}", signature)), "Invalid fingerprint")
    data = path.read_bytes()
    need(digest(data) == signature, "Changed "+name)
    return data


def history(block, arm, g):
    return f"alert36-{block:02}-{'shared' if g == 1 else arm}-{g}"


def read_months(data, field):
    """One row per month and distinct draft. G1 is a single shared row per block."""
    need(field in FIELDS, "Unknown field")
    reader = csv.DictReader(io.StringIO(data.decode("ascii"), newline=""), strict=True)
    header = reader.fieldnames
    need(header and len(set(header)) == len(header)
         and {"field", "month", "history", "n", *VARIABLES} <= set(header), "Monthly header")
    index = {month: {} for month in MONTHS}
    for row in reader:
        need(None not in row and None not in row.values(), "Uneven monthly row")
        need(row["field"] == field and row["month"] in index, "Unexpected field or date")
        rows = index[row["month"]]
        key = row["history"]
        need(key not in rows, "Duplicate history")
        n = int(row["n"])
        need(0 <= n <= 16, "Target count")
        if key == "fixed":
            rows[key] = n
            continue
        values = [int(row[v]) for v in VARIABLES]
        c, d, j, m, h, k, a, t, product, square = values
        need(all(0 <= x <= n*UNIT for x in (c, d, j, m, h, k, square)), "Loss outside range")
        need(abs(product) <= 2*n*UNIT and c-d == a == product-square and k-d == t, "Loss identity")
        rows[key] = n, values

    keys = {history(b, arm, g) for b in range(9) for arm in ARMS for g in range(1, 6)}
    need(len(keys) == 153, "Unexpected roster")
    sizes = np.empty(30, dtype=np.int64)
    cube = np.empty((4, 5, 30, 9, len(VARIABLES)), dtype=np.int64)
    for i, rows in enumerate(index.values()):
        need(rows.keys() == keys | {"fixed"}, "Missing or unexpected history")
        sizes[i] = rows["fixed"]
        need(all(rows[k][0] == sizes[i] for k in keys), "Unpaired counts")
        for a, arm in enumerate(ARMS):
            for j in range(5):
                for b in range(9):
                    cube[a, j, i, b] = rows[history(b, arm, j+1)][1]
    need(np.count_nonzero(sizes) >= 24 and int(sizes.sum()) >= 230, "Incomplete calendar")
    return sizes, cube


def changes(cube):
    """Integer arm contrasts and twice the gain per revision, in millionths."""
    need(cube.shape == (4, 5, 30, 9, 10) and cube.dtype == np.int64, "Dimensions")
    need(np.all(cube[:, 0] == cube[0, 0]), "Unpaired G1")
    paired = np.concatenate((cube[:1], cube[:1]-cube[1:]), axis=0)
    early = paired[:, 2]-paired[:, 0]
    late = paired[:, 4]-paired[:, 2]
    delta = np.concatenate((2*np.diff(paired, axis=1), np.stack((early, late, late-early), axis=1)), axis=1)
    c, d, j, m, h, k, a, t, product, square = np.moveaxis(delta, -1, 0)
    need(np.array_equal(a, product-square) and np.array_equal(-d, -c+product-square), "Correction")
    need(np.array_equal(t, k-d), "Reference")
    credit = m-j
    update = h-j
    need(np.array_equal(-j, -m+credit) and np.array_equal(-j, -h+update), "Review")
    values = np.stack((-d, t, -j), axis=-1)
    components = np.stack((-c, product, -square, k, -d, -m, credit, -h, update), axis=-1)
    return values, components


def draws(sizes, count=DRAWS):
    """Paired month and writing-block counts. Reject empty draws for both fields."""
    need(sizes.shape == (2, 30), "Two calendars required")
    rng = np.random.Generator(np.random.PCG64(SEED))
    block = rng.integers(9, size=(count, 9), dtype=np.int64)
    month = rng.integers(30, size=(count, 30), dtype=np.int64)

    def counts(array):
        out = np.zeros_like(array)
        np.add.at(out, (np.arange(count)[:, None], array), 1)
        return out

    b, m = counts(block), counts(month)
    denominators = 9*(m @ sizes.T)
    keep = (denominators > 0).all(axis=1)
    need(keep.any(), "No paired resamples")
    return m[keep], b[keep], denominators[keep]


def replicate(grid, months, blocks, denom):
    """Cross the counts in small batches. Each target has the same weight."""
    n = len(denom)
    need(len(months) == len(blocks) == n and np.all(denom > 0), "Unpaired draw")
    data = grid.transpose(2, 3, 0, 1, 4).reshape(30*9, -1)
    # Integer sums are exactly representable in float64 at the fixed sample caps.
    need(np.abs(data).max() * (30*9) < 2**53, "Inexact numerator")
    data = np.asarray(data, dtype=np.float64, order="C")
    out = np.empty((n, data.shape[-1]))
    for offset in range(0, n, 512):
        k = slice(offset, offset+512)
        w = (months[k, :, None]*blocks[k, None, :]).reshape(-1, 30*9)
        out[k] = (w @ data)/(denom[k, None]*(2*UNIT))
    return out.reshape(n, len(VIEWS), len(STEPS), len(MEASURES))


def summarize(panels, count=DRAWS):
    need(tuple(panels) == FIELDS, "Subject order")
    sizes = np.stack([panel[0] for panel in panels.values()])
    m, b, n = draws(sizes, count)
    largest = np.zeros(len(m), dtype=np.float64)
    estimates = {}
    for i, (field, (_, cube)) in enumerate(panels.items()):
        grid, parts = changes(cube)
        scale = 9*int(sizes[i].sum())*(2*UNIT)
        points = grid.sum(axis=(2, 3))/scale
        pieces = parts.sum(axis=(2, 3))/scale
        samples = replicate(grid, m, b, n[:, i])
        deviations = np.abs(samples[:, :, -1, :]-points[None, :, -1, :])
        largest = np.maximum(largest, deviations.max(axis=(1, 2)))
        lo, hi = np.quantile(samples, [0.025, 0.975], axis=0, method="linear", overwrite_input=True)
        estimates[field] = points, pieces, lo, hi
        del deviations, samples
    return estimates, float(np.quantile(largest, 0.95, method="linear")), len(m)


def decimal(x):
    return f"{float(x):.12f}"


def render(estimates, radius):
    columns = ("field", "view", "step", "measure", "estimate", "lower", "upper",
               "joint_lower", "joint_upper", *PARTS)
    text = io.StringIO(newline="")
    writer = csv.DictWriter(text, fieldnames=columns, lineterminator="\n")
    writer.writeheader()
    for field in FIELDS:
        center, parts, lo, hi = estimates[field]
        for i, view in enumerate(VIEWS):
            for j, step in enumerate(STEPS):
                for k, measure in enumerate(MEASURES):
                    x = center[i, j, k]
                    row = dict(field=field, view=view, step=step, measure=measure,
                               estimate=decimal(x), lower=decimal(lo[i, j, k]), upper=decimal(hi[i, j, k]))
                    if step == "late_minus_early":
                        row.update(joint_lower=decimal(x-radius), joint_upper=decimal(x+radius))
                    for pos in (range(3), range(3, 5), range(5, 9))[k]:
                        row[PARTS[pos]] = decimal(parts[i, j, pos])
                    writer.writerow(row)
    return text.getvalue().encode("ascii")


def analyze(folder, pin):
    checked(HERE, "PACE.md", PROTOCOL)
    lock = json.loads(checked(folder, "statistics.lock", pin))
    schedule = json.loads(checked(folder, "outcomes.lock", lock["outcomes"]))
    panels = {}
    for field in FIELDS:
        name = field+"_months.csv"
        panel = read_months(checked(folder, name, schedule["statistics"][name]), field)
        need(int(panel[0].sum()) == schedule["totals"][field]["n"], "Released target count")
        panels[field] = panel
    estimates, radius, retained = summarize(panels)
    table = render(estimates, radius)
    source = Path(__file__).read_bytes().replace(b"\r\n", b"\n")
    metadata = dict(statistics=pin, method=digest(source), plan=PROTOCOL, table=digest(table),
                    resamples=DRAWS, seed=SEED, retained=retained, discarded=DRAWS-retained,
                    joint_contrasts=24, radius=decimal(radius), rows=168,
                    targets={f: int(v[0].sum()) for f, v in panels.items()})
    return table, (json.dumps(metadata, sort_keys=True, separators=(",", ":"))+"\n").encode("ascii")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Directory containing public monthly tables and locks")
    parser.add_argument("statistics", help="Expected SHA-256 of statistics.lock")
    parser.add_argument("--write", type=Path, metavar="NEW_DIR", help="Export to a new directory")
    args = parser.parse_args()
    root = args.folder.resolve(strict=True)
    outputs = analyze(root, args.statistics)
    if args.write is not None:
        dest = args.write.absolute()
        need(dest.resolve() == dest and not dest.exists(), "Use a new directory")
        dest.mkdir()
        for name, data in zip(OUTPUT, outputs, strict=True):
            with (dest/name).open("xb") as stream:
                need(stream.write(data) == len(data), "Short write")
    else:
        dest = root
    for name, data in zip(OUTPUT, outputs, strict=True):
        need(checked(dest, name, digest(data)) == data, "Different output")
    print("Paired changes", 168, "simultaneous limits", 24, "summary", digest(outputs[1]))


if __name__ == "__main__":
    main()
