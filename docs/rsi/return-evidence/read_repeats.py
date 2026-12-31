"""Compare first edits made on identical instructions and on the G1 and G5 evidence sets."""
from collections import Counter
from itertools import combinations
from statistics import mean
import sys

from archive_client import HERE, document, need
from read_signal import ARMS, PANELS

M = ("D1", "J1", "L1")
PAIRS = (("initial", "regret"), ("shared", "paired5"))
SLOTS = ("rank", "install", "restore", "update", "select", "probe")


def tables(entries, inputs, response, writers):
    """Check edited fields and each signed difference against its two components."""
    expected = {(b, i, a, z) for b in range(12) for i in (1, 2) for a, z in combinations(ARMS, 2)}
    signed = {}
    need(len(writers) == 12)
    for first, second in zip(entries, response, strict=True):
        difference = second["right_minus_left"]
        need(first == {k: v for k, v in second.items() if k != "right_minus_left"})
        b, i, a, z = key = tuple(first[k] for k in ("block", "edit", "left", "right"))
        need(key in expected)
        expected.remove(key)
        left, right = [inputs[b, c][i - 1] for c in (a, z)]
        fields = None if left is None or right is None else [k for k in SLOTS if left[k] != right[k]]
        need(fields == first["outputs"])
        need(not first["same_request"] or (first["examples"] == 0 and first["same_other_fields"]))
        need(i == 2 or first["same_other_fields"])
        need(set(difference) == {f"D{i}", f"J{i}", f"L{i}", "N"})
        for metric, value in difference.items():
            need(abs(writers[b][z][metric] - writers[b][a][metric] - value) <= 1e-13)
        signed[key] = second
    need(not expected)
    return signed


def summarize(rows):
    """Use one pair of calls per block. The same first message need not lead to the same second."""
    results = {}
    for a, b in PAIRS:
        selected = [rows[i, 1, a, b] for i in range(12)]
        identical = [v for v in selected if v["same_request"]]
        different = [v for v in selected if not v["same_request"]]
        valid = [set(v["outputs"]) for v in selected if v["outputs"] is not None]
        changed = Counter(field for group in valid for field in group)
        info = dict(identical=len(identical), order_only=sum(not v["examples"] for v in different),
                    both_valid=len(valid), differing=dict(changed),
                    reviewer_change=sum(bool(keys & {"install", "restore", "update", "probe"}) for keys in valid),
                    same_program=valid.count(set()), measures={})
        for key, groups in (("all", selected), ("same", identical), ("different", different)):
            if not groups:
                continue
            measures = {}
            for m in M:
                values = [v["right_minus_left"][m] for v in groups]
                measures[m] = dict(signed=mean(values), absolute=mean(map(abs, values)))
            info["measures"][key] = measures
        results[a] = info
    need(results["initial"]["identical"] == 12 and results["shared"]["identical"] == 2)
    for m in M:
        delta = [abs(rows[(i, 1, *PAIRS[1])]["right_minus_left"][m]) -
                 abs(rows[(i, 1, *PAIRS[0])]["right_minus_left"][m]) for i in range(12)]
        results[m] = dict(larger=sum(v > 1e-13 for v in delta), tied=sum(abs(v) <= 1e-13 for v in delta),
                          smaller=sum(v < -1e-13 for v in delta))
    return results


def compare(key):
    record = document(HERE / "results.lock", key)
    assignment = document(HERE / "assignments.json", record["assignment"])
    changes = document(HERE / "changes.json", record["public"]["changes.json"])
    inputs = {(v["block"], v["arm"]): v["edits"] for v in assignment["entries"]}
    need(len(inputs) == len(assignment["entries"]) == 108)
    need(set(changes) == set(PANELS))
    result = {}
    for panel, scores in changes.items():
        rows = tables(assignment["pairs"], inputs, scores["matched_inputs"], scores["writers"])
        result[panel] = summarize(rows)
    return result


if __name__ == "__main__":
    import json
    need(len(sys.argv) == 2)
    print(json.dumps(compare(sys.argv[1]), sort_keys=True, indent=2, allow_nan=False))
