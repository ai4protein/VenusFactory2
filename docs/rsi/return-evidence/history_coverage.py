"""Count histories that could favor a change with any binary assignment of hits."""
from collections import Counter
import sys

import numpy as np

from archive_client import HERE, document, need, pack, put, read, sha
import assessment_inputs as source
import choice_archive as archive
import paired_edits as trial
import read_effects as effects

PLAN = "4a7958ef2743fae72e735f24047150b82e73373828cf9c4682d534db836e2917"
OUTPUT = HERE / "histories.json"
TESTS = trial.terms.TESTS
REFERENCES = ("shared", "displaced5", "withheld5")


def error_opportunities(record, single_hits):
    """Ask if an error by a reference could be absent under the new vote on any turn."""
    common, arms = record["common"], record["edits"]
    menus, picks = common["menus"], common["picks"]
    possible = [[False] * 3 for _ in range(3)]
    for t, menu in enumerate(menus):
        keep = picks[menu[0]]
        new = arms["paired5"]["judgment"][1][0][t]
        for i, ref in enumerate(REFERENCES):
            old = arms[ref]["judgment"][1][0][t]
            need(menu[new] is not None and menu[old] is not None)
            if new == old:
                continue
            if single_hits:
                # Each bit represents a different target with exactly one marked word.
                candidates = [picks[s] for s in menu if s is not None]
                missed = any(p & ~keep for p in candidates)
                lost = bool(keep & ~picks[menu[old]])
                favored = missed if old == 0 else lost
            elif old == 0:
                favored = len({picks[s] for s in menu if s is not None}) > 1
            else:
                favored = picks[menu[old]] != keep
            possible[old][i] |= favored
    return [x for row in possible for x in row]


def coefficients(record):
    """Compute the net contribution of each position to a comparison."""
    paths = trial.first.paths(record)
    result = []
    for test in trial.terms.LINEAR:
        by_list = Counter()
        for sign, arm, name in test.terms:
            masks = paths[arm][name]
            for mask in masks:
                by_list[mask] += sign * (5 // len(masks))
        positions = [0] * 80
        for mask, weight in by_list.items():
            if weight:
                while mask:
                    bit = mask & -mask
                    positions[bit.bit_length() - 1] += weight
                    mask -= bit
        need(sum(positions) == 0)
        result.append(max(positions) > 0)
    return result[:36] + error_opportunities(record, False) + result[36:]


def singletons(record):
    """Score all possible single hits on the lists reconstructed by the second reader."""
    paths = trial.second.extract(record)
    lookup = {}
    totals = {}
    for arm, outcomes in paths.items():
        values = {}
        for name, masks in outcomes.items():
            for mask in masks:
                if mask not in lookup:
                    raw = np.frombuffer(mask.to_bytes(10, "little"), dtype=np.uint8)
                    lookup[mask] = np.unpackbits(raw, bitorder="little").astype("int16")
            values[name] = sum(lookup[k] for k in masks) * (5 // len(masks))
        for edit in ("1", "2"):
            values["L" + edit] = values["J" + edit] - values["Z" + edit]
        for err in trial.terms.ERRORS:
            values[err] = np.zeros(80, dtype="int16")
        totals[arm] = values
    values = np.stack(trial.other.test_values(totals))
    need(values.shape == (60, 80) and not np.any(values[36:45]))
    result = np.any(values > 0, axis=1).tolist()
    result[36:45] = error_opportunities(record, True)
    return result


def draws():
    return np.random.default_rng(260611).integers(12, size=(50000, 12), dtype=np.int64)


def coverage(counts, sample):
    need(counts.shape == (12, 60) and sample.shape == (50000, 12))
    present = counts > 0
    # Index one column at a time for the first count. Recount from multiplicities.
    zeros = [int((~column[sample].any(axis=1)).sum()) for column in present.T]
    times = np.stack([(sample == i).sum(axis=1) for i in range(12)], axis=1)
    need(np.all(times.sum(axis=1) == 12))
    need(zeros == ((times @ present) == 0).sum(axis=0).tolist())
    rows = {}
    for j, test in enumerate(TESTS):
        cannot = []
        if int(present[:, j].sum()) < 2:
            cannot.append("leave_out")
        if not present[6:, j].any():
            cannot.append("unaffected")
        if zeros[j] > 20:
            cannot.append("quantiles")
        rows[test.description] = dict(pairs=counts[:, j].tolist(), empty_draws=zeros[j], excluded=cannot)
    return rows


def summarize(n, records, sample):
    totals = np.zeros((12, 60), dtype="int64")
    for _ in range(n):
        _, frame = next(records)
        need(len(frame) == 12)
        for b, record in enumerate(frame):
            first = coefficients(record)
            need(first == singletons(record))
            totals[b] += first
    return coverage(totals, sample)


def pregrade(key, create):
    need(not any(p.exists() for p in (source.TARGET, source.RESULTS, source.labels("target"))))
    frozen = archive.confirmed(key)
    marked = document(archive.PATH, frozen["agreement"])
    files = ("HISTORIES.md", "history_coverage.py", "test_history_coverage.py")
    pins = {k: sha(read(HERE / k)) for k in files}
    need(pins["HISTORIES.md"] == PLAN)
    stream = archive.restore(frozen)
    sample = draws()
    panels = {}
    for name in archive.STEPS:
        section = marked["endpoints"][name]
        n, remainder = divmod(section["cells"], 12)
        need(not remainder and n >= 48)
        rows = summarize(n, stream, sample)
        for test in trial.terms.LINEAR:
            column = test.description
            need(section["limits"][column]["changed_pairs"] <= sum(rows[column]["pairs"]))
        panels[name] = rows
        print(name, "comparisons with at least one impossible check",
              sum(bool(r["excluded"]) for r in rows.values()), flush=True)
    need(next(stream, None) is None)
    receipt = dict(confirmed=key, sources=pins, panels=panels, indices=sha(sample.astype("<i8").tobytes()))
    print("history counts", put(OUTPUT, pack(receipt), create))


def compare(rows, panel, cells, sample):
    counts = np.array([rows[t.description]["pairs"] for t in TESTS]).T
    need(counts.shape == (12, 60) and np.all((0 <= counts) & (counts <= panel["pairs"])))
    need(rows == coverage(counts, sample))
    need(cells.shape == (12, panel["pairs"], 60))
    need(np.all(np.sum(cells > 0, axis=1) <= counts))
    for j, (test, outcome) in enumerate(zip(TESTS, panel["tests"], strict=True)):
        row = rows[test.description]
        need(test.description == outcome["name"])
        if test.group != "errors":
            need(np.all(cells[counts[:, j] == 0, :, j] == 0))
        need(all(not outcome["checks"][k] for k in row["excluded"]))


def verify(key, pin):
    data = document(OUTPUT, key)
    for name, digest in data["sources"].items():
        read(HERE / name, digest)
    sample = draws()
    need(data["indices"] == sha(sample.astype("<i8").tobytes()))
    result = document(source.RESULTS, pin)
    need(document(source.CHECKED, data["confirmed"])["decisions"] == result["decisions"])
    public = result["public"]
    report = document(HERE / "estimates.json", public["estimates.json"])
    need([panel["endpoint"] for panel in report["panels"]] == list(archive.STEPS))
    for panel in report["panels"]:
        name = panel["endpoint"]
        filename = effects.CELLS[name]
        need(panel["indices"][0] == data["indices"])
        _, cells = effects.decode(document(HERE / filename, public[filename]), name)
        compare(data["panels"][name], panel, cells, sample)
    print("Verified opportunities for all 120 contrasts against the released differences")


if __name__ == "__main__":
    args = sys.argv[1:]
    if len(args) == 2 and args[0] in ("--record", "--check"):
        pregrade(args[1], args[0] == "--record")
    else:
        need(len(args) == 3 and args[0] == "--read")
        verify(*args[1:])
