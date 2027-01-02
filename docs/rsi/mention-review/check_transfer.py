"""Offline negative control with identical rules in two writing histories."""
from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory
import json
import os
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    for var in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
        os.environ[var] = "1"

from acquire import digest, encoded, need
import mention_forecast as f
import mention_inference as z
import mention_scores as s
import mention_split
import records
import review_inputs
from test_policies import slots
from test_records import synthetic


def offline(event, args):
    if event.startswith(("socket.", "urllib.", "subprocess.", "os.system")):
        raise PermissionError("This check only uses generated records")


def fixture():
    roles = [("train", False)]*120 + [("test", False)]*50
    roles += [(part, True) for part in ("trng", "dev", "test") for _ in range(40)]
    docs = [synthetic(str(1000+i), split, 1 if i % 3 else 9, external)
            for i, (split, external) in enumerate(roles)]
    keys, _ = records.queries(docs)
    report, fit, policy, hidden = mention_split.plan(docs, keys, {})
    need(review_inputs.review(docs, {}, report, fit, policy, hidden) == digest(encoded(report)))
    need(report["admitted"] and report["targets"] == {"nlm": 50, "med": 120})
    # An invalid shared start and four failures in the displaced condition.
    # Matched and ordinary have the same rules, including the shared start.
    missing = {s.name(0, "matched", 1), *(s.name(2, "displaced", g) for g in range(2, 6))}
    rows = slots(missing)
    need(len(rows) == 153 and sum(row["rule"] is None for row in rows) == 5)
    return fit, policy, hidden, rows


def scores(file, policy, hidden):
    with file.open("rb") as trace:
        for corpus in f.CORPORA:
            for i, key in enumerate(sorted(policy[corpus])):
                row = json.loads(trace.readline())
                need((row["source"], row["index"], row["ticket"]) == (corpus, i, key))
                view = policy[corpus][key]
                y = s.labels(hidden[corpus][key], view)
                fixed, results = s.grade(row, y)
                for b in range(9):
                    for g in range(2, 6):
                        a = s.name(b, "matched", g)
                        other = s.name(b, "ordinary", g)
                        common = set(results[a]) & set(results[other])
                        need({"C", "D", "T", "J", "M", "H"} <= common)
                        need(all(results[a][k] == results[other][k] for k in common))
                yield corpus, i, view["split"], bool(view["x"][-1][1]), fixed, results
        need(not trace.read(1))


def check():
    fit, policy, hidden, rows = fixture()
    sizes = {k: len(v) for k, v in policy.items()}
    with TemporaryDirectory() as directory:
        file = Path(directory)/"invented.local"
        proof = f.freeze(f.serialize(fit, policy, rows, False), file, True)
        need(proof["rows"] == 170 and proof["decisions"] == 26010)
        need(f.freeze(f.serialize(fit, policy, rows, True), file, False) == proof)
        f.confirm(proof, file)
        grouped, matrix = z.absorb(scores(file, policy, hidden), sizes)
    totals, _ = z.resample(matrix)
    results = {c: z.analysis(grouped[c], totals[c]) for c in f.CORPORA}
    timing = z.tempo(grouped, totals)
    need(len(timing["intervals"]) == 168 and len(timing["bands"]) == 24)
    for corpus, result in results.items():
        need(len(result["intervals"]) == 72)
        for metric in ("A", "nD", "T", "nJ"):
            key = metric+".G5_ordinary"
            need(result["intervals"][key] == [0.0]*3)
            need(key in result["failures"]["RQ4" if metric == "nJ" else "RQ3"])
        for metric in z.TARGETS:
            key = ".".join((corpus, metric, "ordinary", "late_minus_early"))
            need(timing["intervals"][key] == [0.0]*3 and timing["bands"][key][0] <= 0)
        need(not result["passed"]["RQ3"] and not result["passed"]["RQ4"])
    need(not z.conclusions(results, timing)["acceleration"])
    return proof["sha"]


if __name__ == "__main__":
    need(__debug__ and len(sys.argv) == 1)
    sys.addaudithook(offline)
    print("Synthetic negative control passed", check())
