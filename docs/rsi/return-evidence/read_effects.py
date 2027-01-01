"""Public resampling checks. Requires a checkout and NumPy only."""
from base64 import b64decode, b64encode
import csv
from io import StringIO
import sys
import zlib

from archive_client import HERE, document, need, read, sha
from prior_pool import EARLIER
import edit_statistics as stats
import read_statistics as second
from edit_contrasts import TESTS, ARMS, ERRORS
import read_quality as independent
import numpy as np

CELLS = {"keyword": "keyword_effects.json", "title": "title_effects.json"}
FILES = (*CELLS.values(), "estimates.json", "changes.json", "contrasts.csv", "decisions.csv", "means.csv")


def encode(panel, differences):
    """Each integer is the exact effect for one writer and pair in units of 1/80."""
    need(differences.dtype == np.int64 and np.max(np.abs(differences)) <= 320)
    need(differences.shape == (12, len(panel.groups), 60))
    raw = differences.astype("<i2").tobytes(order="C")
    return dict(role=panel.endpoint, groups=panel.groups, omit=panel.omit, shape=differences.shape,
                comparisons=[v.description for v in TESTS], unit=80, digest=sha(raw),
                format="int16-le-zlib-base64", differences=b64encode(zlib.compress(raw, 6)).decode())


def decode(obj, endpoint):
    need(set(obj) == {"role", "groups", "omit", "shape", "comparisons", "unit", "digest", "format", "differences"})
    need(endpoint == obj["role"] and endpoint in CELLS)
    need(obj["format"] == "int16-le-zlib-base64" and obj["unit"] == 80)
    need(obj["comparisons"] == [v.description for v in TESTS])
    panel = stats.Panel(endpoint, tuple(obj["groups"]), tuple(obj["omit"]))
    n = len(obj["groups"])
    need(48 <= n <= 14273 and list(obj["shape"]) == [12, n, 60])
    stream = zlib.decompressobj()
    data = stream.decompress(b64decode(obj["differences"], validate=True), 12 * n * 60 * 2 + 1)
    need(stream.eof and not stream.unconsumed_tail and not stream.unused_data)
    need(sha(data) == obj["digest"] and len(data) == n * 1440)
    cells = np.frombuffer(data, dtype="<i2").reshape(12, n, 60).astype("int64")
    need(np.max(np.abs(cells)) <= 320)
    return panel, cells


def csv_bytes(fields, rows):
    out = StringIO(newline="")
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(fields)
    for row in rows:
        need(len(fields) == len(row))
        writer.writerow(row)
    return out.getvalue().encode("ascii")


def effects(reports):
    fields = ("measure group contrast estimate min_effect first_six last_six no_shared_author "
              "low95 high95 writer_lower journal_lower crossed_lower min_omit_writer min_omit_journal "
              "effect_ok author_ok cohort_ok deletion_ok draws_ok passed").split()
    rows = []
    for report in reports:
        for row in report["tests"]:
            ci, parts = row["intervals"], row["checks"]
            rows.append([report["endpoint"], row["group"], row["name"], row["estimate"],
                         row["lower_limit"], row["first_six"], row["last_six"], row["no_shared_author"],
                         ci["crossed"]["low95"], ci["crossed"]["high95"],
                         *[ci[k]["lower"] for k in ("writer", "journal", "crossed")],
                         row["omit_writer"]["low"], row["omit_journal"]["low"],
                         *[int(parts[k]) for k in ("effect", "authors", "unaffected", "leave_out", "quantiles")],
                         int(row["passed"])])
    need(len(rows) == 120)
    return csv_bytes(fields, rows)


def decisions(detail):
    labels = ("turns keep install return installations_available returns_available keep_dominated "
              "installation_loss_possible return_loss_possible optimal missed harmful_install harmful_return "
              "other empty flat chosen_hits keep_hits best_hits regret").split()
    names = [*ERRORS, *[s + "_given_risk" for s in ERRORS]]
    rows = []
    for endpoint in CELLS:
        for arm in ARMS:
            tables = detail[endpoint]["errors"][arm]
            need(len(tables) == 12)
            for mode, counts in sorted(tables.items()):
                values = {k: counts.get(k, 0) for k in labels}
                n = values["turns"]
                need(n == detail[endpoint]["cells"] * (4 if mode.endswith("authority") else 5))
                need(n == sum(values[k] for k in ("keep", "install", "return")))
                need(n == sum(values[k] for k in (*ERRORS, "other", "optimal")))
                need(values["best_hits"] - values["chosen_hits"] == values["regret"])
                actual = [values[k] for k in ERRORS]
                risk = [values[k] for k in ("keep_dominated", "installation_loss_possible", "return_loss_possible")]
                need(all(0 <= a <= b <= n for a, b in zip(actual, risk, strict=True)))
                rows.append([endpoint, arm, mode, *values.values(), *(k / n for k in actual),
                             *(k / d if d else None for k, d in zip(actual, risk, strict=True))])
    fields = ["reference", "selector", "comparison", *labels, *[n + "_rate" for n in names]]
    return csv_bytes(fields, rows)


def means(detail):
    rows = []
    for endpoint in CELLS:
        for kind in ("all", "no_shared_author"):
            estimates = detail[endpoint]["means"][kind]
            for arm in ARMS:
                for name, number in sorted(estimates[arm].items()):
                    rows.append([endpoint, kind, arm, name, number])
    return csv_bytes(["reference", "sample", "selector", "quantity", "mean"], rows)


def verify(data, detail, table, limits):
    reports = data["panels"]
    need([item["endpoint"] for item in reports] == list(CELLS))
    for report in reports:
        name = report["endpoint"]
        panel, d = decode(table[name], name)
        summary = detail[name]
        need(summary["cells"] == 12 * len(panel.groups))
        total = second.verify(report, d, panel.groups, panel.omit, name)
        need(total == summary["audit"])
        for subset, value in (("all", "estimate"), ("no_shared_author", "no_shared_author")):
            m = summary["means"][subset]
            for test, row, observed in zip(TESTS, report["tests"], independent.test_values(m), strict=True):
                need(abs(row[value] - test.apply(m)) <= 1e-13 and abs(row[value] - observed) <= 1e-13)
                if test.group != "errors":
                    cap = limits[name]["limits"][test.description]
                    need(abs(row[value]) <= cap["high" if subset == "all" else "reduced_high"])
        for a, info in summary["changes"].items():
            need(info["total"] == summary["cells"] * 5)
            need(info.get("better", 0) + info.get("worse", 0) + info.get("tied", 0) == info["total"])
            need(info["different"] >= info.get("better", 0) + info.get("worse", 0))
    need(stats.joint(reports, data["conclusion"]["adjacent_changed"]) == data["conclusion"])


def run(args):
    need(len(args) == 1 or (len(args) == 3 and args[1] == "--csv" and args[2] in CELLS))
    seal = document(HERE / "results.lock", args[0])
    pub = seal["public"]
    need(set(pub) == set(FILES))
    def item(name):
        return document(HERE / name, pub[name])
    tables = {k: item(v) for k, v in CELLS.items()}
    if len(args) == 3:
        k = args[2]
        panel, d = decode(tables[k], k)
        writer = csv.writer(sys.stdout, lineterminator="\n")
        writer.writerow(["writer", "pair", "journal_group", "omit", *tables[k]["comparisons"]])
        for b in range(12):
            for i, group in enumerate(panel.groups):
                writer.writerow([b, i, group, int(panel.omit[i]), *d[b, i].tolist()])
        return
    result = item("estimates.json")
    groups = item("changes.json")
    archive = document(HERE / "decisions.lock", seal["decisions"])
    agreement = document(HERE / "opportunities.json", archive["agreement"])
    assignment = document(HERE / "assignments.json", seal["assignment"])
    need(assignment["possible"] == result["conclusion"]["adjacent_changed"])
    verify(result, groups, tables, agreement["endpoints"])
    need(read(HERE / "contrasts.csv", pub["contrasts.csv"]) == effects(result["panels"]))
    need(read(HERE / "decisions.csv", pub["decisions.csv"]) == decisions(groups))
    need(read(HERE / "means.csv", pub["means.csv"]) == means(groups))
    print("verified 120 comparisons", result["conclusion"])


if __name__ == "__main__":
    run(sys.argv[1:])
