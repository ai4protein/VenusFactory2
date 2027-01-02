"""Verify early and late gains using the public monthly sums and rational arithmetic."""
from collections import Counter
import csv
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
import io
import json
from pathlib import Path


FIELDS = ("bioinformatics", "cancer_biology")
MONTHS = [f"{2024+i//12:04}-{i%12+1:02}" for i in range(30)]
ARMS = ("matched", "ordinary", "displaced", "withheld")
BASIS = {
    "G2_G1": (-1, 1, 0, 0, 0), "G3_G2": (0, -1, 1, 0, 0),
    "G4_G3": (0, 0, -1, 1, 0), "G5_G4": (0, 0, 0, -1, 1),
    "early": (-1, 0, 1, 0, 0), "late": (0, 0, -1, 0, 1),
    "late_minus_early": (1, 0, -2, 0, 1),
}
COMPONENTS = ("initial", "alignment", "size_penalty", "reference_loss", "corrected",
              "zero_credit", "credit_effect", "first_update", "update_effect")


def data(root, file, checksum):
    path = root/file
    assert path.resolve() == path and path.is_file()
    buf = path.read_bytes()
    assert sha256(buf).hexdigest() == checksum
    return buf


def totals(records, subject, size):
    series = {a: [Counter() for _ in range(5)] for a in ARMS}
    expected = {(m, f"alert36-{i:02}-{a}-{g}"): (a, g-1)
                for m in MONTHS for i in range(9) for g in range(1, 6)
                for a in (("shared",) if g == 1 else ARMS)}
    counts = {}
    for row in csv.DictReader(io.StringIO(records.decode("ascii"), newline=""), strict=True):
        assert row["field"] == subject and row["month"] in MONTHS
        month, history = row["month"], row["history"]
        if history == "fixed":
            assert month not in counts
            counts[month] = int(row["n"])
            continue
        label, j = expected.pop((month, history))
        for arm in ARMS if label == "shared" else (label,):
            series[arm][j].update({k: int(row[k]) for k in
                                   ("n", "C", "D", "K", "J", "H", "M", "product", "square")})
    assert not expected and len(counts) == 30 and sum(counts.values()) == size
    for versions in series.values():
        for record in versions:
            assert record["n"] == 9*size
            assert record["C"]-record["D"] == record["product"]-record["square"]
    return series


def contrast(series, size, comparator, step):
    matched = series["matched"]
    weights = BASIS[step]
    divisor = 9*size*10**6*(1 if step.startswith("G") else 2)

    def change(name):
        def delta(i):
            reference = series[comparator][i][name] if comparator else 0
            return matched[i][name]-reference
        return Fraction(sum(w*delta(i) for i, w in enumerate(weights)), divisor)

    c, d, k, j, m, h = (change(label) for label in "CDKJMH")
    parts = {
        "corrected_gain": dict(initial=-c, alignment=change("product"), size_penalty=-change("square")),
        "flag_gain": dict(reference_loss=k, corrected=-d),
        "review_gain": dict(zero_credit=-m, credit_effect=m-j, first_update=-h, update_effect=h-j),
    }
    assert sum(parts["corrected_gain"].values()) == -d
    return {"corrected_gain": -d, "flag_gain": k-d, "review_gain": -j}, parts


def verify(root, statistics, key, source=None):
    if not __debug__:
        raise ValueError("Use Python with assertions enabled")
    if source is None:
        source = Path(__file__).resolve().parent
    meta = json.loads(data(root, "pace.lock", key))
    assert meta["statistics"] == statistics and meta["seed"] == 361701 and meta["resamples"] == 50000
    data(source, "pace.py", meta["method"])
    data(source, "PACE.md", meta["plan"])
    stats = json.loads(data(root, "statistics.lock", statistics))
    evidence = json.loads(data(root, "evidence.json", stats["outputs"]["evidence.json"]))
    lost = evidence["resampling"]["omitted"]
    assert meta["discarded"] == lost and meta["retained"]+lost == 50000
    answer = json.loads(data(root, "outcomes.lock", stats["outcomes"]))
    assert meta["targets"] == {f: answer["totals"][f]["n"] for f in FIELDS}
    expected = {}
    for field in FIELDS:
        size = meta["targets"][field]
        name = field+"_months.csv"
        series = totals(data(root, name, answer["statistics"][name]), field, size)
        for other in (None, *ARMS[1:]):
            view = "matched_minus_"+other if other else "matched"
            for step in BASIS:
                measures, components = contrast(series, size, other, step)
                for k, point in measures.items():
                    expected[field, view, step, k] = point, components[k]
    assert len(expected) == meta["rows"] == 168
    family = Fraction(meta["radius"])
    assert family >= 0
    tolerance = Fraction(1, 10**12)
    bands = 0
    raw = data(root, "pace.csv", meta["table"])
    for row in csv.DictReader(io.StringIO(raw.decode("ascii"), newline=""), strict=True):
        name = tuple(row[k] for k in ("field", "view", "step", "measure"))
        number, terms = expected.pop(name)
        assert abs(Fraction(row["estimate"])-number) <= tolerance/2
        assert Decimal(row["lower"]).is_finite() and Decimal(row["upper"]).is_finite()
        assert Fraction(row["lower"]) <= Fraction(row["upper"])
        for k in COMPONENTS:
            if k in terms:
                assert abs(Fraction(row[k])-terms[k]) <= tolerance/2
            else:
                assert row[k] == ""
        if row["step"] == "late_minus_early":
            bands += 1
            assert abs(Fraction(row["joint_lower"])-number+family) <= tolerance
            assert abs(Fraction(row["joint_upper"])-number-family) <= tolerance
        else:
            assert not row["joint_lower"] and not row["joint_upper"]
    assert not expected and bands == meta["joint_contrasts"] == 24
    return dict(estimates=168, simultaneous=bands, radius=meta["radius"], retained=meta["retained"])
