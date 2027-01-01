"""Reconstruct paired means, deletion ranges and decision flags without NumPy."""
from base64 import b64decode
from collections import Counter
import hashlib
from struct import iter_unpack
import sys
import zlib

from archive_client import HERE, document, need as require, read

SAMPLE = "d0318f6ff2a332a3510398ade11014aa4ce91460ae100d7b0a7090591ee6fecc"
THRESHOLDS = {"D2_vs_shared", "J2_vs_shared", "L2_vs_shared", "N_vs_shared", "N_vs_static"}
GROUPS = {"ranking": 8, "judgment": 8, "history": 8, "sustained": 12, "errors": 9, "active": 15}


def paired_effects(data, panel, role, histories):
    """Read the released signed differences, including the journal and author assignments."""
    groups, omit = data["groups"], data["omit"]
    n = len(groups)
    require(48 <= n <= 14273 and data["shape"] == [12, n, 60] and data["unit"] == 80 and
            data["format"] == "int16-le-zlib-base64" and data["role"] == panel["endpoint"],
            "Unknown matrix layout")
    require(len(omit) == n and all(type(x) is bool for x in omit) and
            all(type(k) is int and k >= 0 for k in groups), "Invalid groups")
    full = Counter(groups)
    reduced = Counter(k for k, mask in zip(groups, omit, strict=True) if not mask)
    require(len(full) >= 24 and len(reduced) >= 12 and max(full.values()) <= 6, "Journal sizes")
    for actual, key, name in ((n, "pairs", "pairs"), (len(full), "groups", "journals"),
                              (omit.count(False), "reduced_pairs", "retained"),
                              (len(reduced), "reduced_groups", "retained_journals")):
        require(actual == panel[key] == role[name], "Matrix differs from enrollment")
    rows = panel["tests"]
    labels = data["comparisons"]
    require(labels == [r["name"] for r in rows] and len(set(labels)) == len(labels) == 60 and
            THRESHOLDS <= set(labels) and Counter(r["group"] for r in rows) == GROUPS,
            "Missing or repeated contrast")
    require(set(labels) == set(histories), "Coverage labels")
    opportunity = [histories[c]["pairs"] for c in labels]
    for counts in opportunity:
        require(len(counts) == 12 and all(type(v) is int and 0 <= v <= n for v in counts), "Coverage count")
    stream = zlib.decompressobj()
    raw = stream.decompress(b64decode(data["differences"], validate=True), 1440 * n + 1)
    require(stream.eof and not stream.unused_data and not stream.unconsumed_tail and
            len(raw) == n * 1440 and hashlib.sha256(raw).hexdigest() == data["digest"], "Invalid matrix")
    # Each journal contains one to six pairs. Weighting rows in sixtieths is exact.
    scale = 60 * 80
    divisor = 12 * len(full) * scale
    writers = [[0] * 60 for _ in range(12)]
    journals = {k: [0] * 60 for k in full}
    retained = [0] * 60
    positive = [[0] * 12 for _ in range(60)]
    for i, values in enumerate(iter_unpack("<60h", raw)):
        writer, pair = divmod(i, n)
        group = groups[pair]
        weight = 60 // full[group]
        clean = 0 if omit[pair] else 60 // reduced[group]
        require(-320 <= min(values) <= max(values) <= 320, "Invalid contrast value")
        for j, v in enumerate(values):
            positive[j][writer] += int(v > 0)
            if v and not opportunity[j][writer]:
                require(rows[j]["group"] == "errors" and v < 0, "Effect without an opportunity")
            writers[writer][j] += weight * v
            journals[group][j] += weight * v
            retained[j] += clean * v

    for j, row in enumerate(rows):
        require(all(x <= y for x, y in zip(positive[j], opportunity[j], strict=True)),
                "More positive differences than possible")
        first = sum(w[j] for w in writers[:6])
        last = sum(w[j] for w in writers[6:])
        total = first + last
        require(total == sum(g[j] for g in journals.values()), "Writer and journal sums differ")
        require(row["estimate"] == total / divisor and row["first_six"] == first * 2 / divisor and
                row["last_six"] == last * 2 / divisor and
                row["no_shared_author"] == retained[j] / (12 * len(reduced) * scale), "Incorrect paired mean")
        keep = True
        for field, contributions in (("omit_writer", writers), ("omit_journal", journals.values())):
            den = divisor - divisor // len(contributions)
            remaining = [total - z[j] for z in contributions]
            bounds = dict(low=min(remaining) / den, high=max(remaining) / den, positive=min(remaining) > 0)
            require(bounds == row[field], "Incorrect deletion analysis")
            keep &= bounds["positive"]
        limits = row["intervals"]
        require(set(limits) == {"crossed", "writer", "journal"} and
                all(b["lower"] <= b["low95"] <= b["high95"] for b in limits.values()), "Percentile order")
        threshold = labels[j] in THRESHOLDS
        tests = dict(effect=(total * 200 >= divisor if threshold else total > 0),
                     authors=retained[j] > 0, unaffected=last > 0, leave_out=keep,
                     quantiles=all(b["lower"] > 0 for b in limits.values()))
        scope = histories[labels[j]]
        empty = scope["empty_draws"]
        require(type(empty) is int and 0 <= empty <= 50000, "Invalid writer draw count")
        impossible = dict(leave_out=sum(x > 0 for x in opportunity[j]) < 2,
                          unaffected=not any(opportunity[j][6:]), quantiles=empty > 20)
        blocked = [name for name, absent in impossible.items() if absent]
        require(blocked == scope["excluded"] and not any(tests[k] for k in blocked), "Infeasible gain")
        require(row["lower_limit"] == (0.005 if threshold else 0.0) and row["checks"] == tests and
                row["passed"] is all(tests.values()), "Incorrect decision")


def verify(result_pin, history_pin):
    result = document(HERE / "results.lock", result_pin)
    history = document(HERE / "histories.json", history_pin)
    confirmed = document(HERE / "confirmed.lock", history["confirmed"])
    require(confirmed["decisions"] == result["decisions"] and confirmed["identical"] is True,
            "Scoring uses different decisions")
    roles = document(HERE / "sampling.json", SAMPLE)["sample"]["roles"]
    for name in ("HISTORIES.md", "history_coverage.py", "test_history_coverage.py"):
        read(HERE / name, history["sources"][name])
    public = result["public"]
    reports = document(HERE / "estimates.json", public["estimates.json"])
    require([p["endpoint"] for p in reports["panels"]] == ["keyword", "title"], "Missing endpoint")
    for panel in reports["panels"]:
        tag = panel["endpoint"]
        filename = tag + "_effects.json"
        data = document(HERE / filename, public[filename])
        require(panel["indices"][0] == history["indices"], "Different writer draws")
        rows = history["panels"][tag]
        paired_effects(data, panel, roles[tag], rows)
        print(tag, "60 effects verified,", sum(bool(r["excluded"]) for r in rows.values()),
              "with an impossible writer check before grading")


if __name__ == "__main__":
    require(len(sys.argv) == 3, "Expected results and histories digests")
    verify(*sys.argv[1:])
