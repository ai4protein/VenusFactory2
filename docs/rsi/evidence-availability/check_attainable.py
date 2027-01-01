"""Compare the prescoring limits against all paired estimates and lower endpoints."""
from collections import Counter
from fractions import Fraction
import re
import sys

from availability import HERE, document, need, pack, read, sha
from verify_access_score import evidence, rows

SOURCES = {"ATTAINABLE.md", "access_attainable.py", "verify_attainable.py", "check_attainable.py",
           "practice_attainable.py", "test_attainable.py", "access_statistics.py", "verify_access_statistics.py"}


def compare(task, limits, observed, table, original):
    n = limits["groups"]
    denominator = 160_000_000*12*n
    need(denominator == limits["denominator"] == observed["denominator"])
    need(limits["quantile_factor"] == observed["quantile_factor"] == 40)
    need(limits["seed"] == observed["seed"] and limits["samples"] == observed["samples"])
    need(n == observed["groups"] and re.fullmatch("[0-9a-f]{64}", limits["patterns"]))
    entries, blocked = set(), Counter()
    for row, baseline in zip(table, original, strict=True):
        need(row["task"] == task)
        need(all(row[k] == baseline[k] for k in ("task", "family", "metric", "reference", "criterion")))
        key = row["metric"]+"_"+row["reference"]
        need(key not in entries)
        entries.add(key)
        band = limits["contrasts"][key]
        estimate = observed["contrasts"][key]
        a, b, upper = band["minimum"], band["maximum"], band["ceiling"]
        need(all(type(x) is int for x in (a, b, upper)) and re.fullmatch("[0-9a-f]{64}", band["draws"]))
        need(a <= estimate["total"] <= b and estimate["percentile_numerators"][0] <= upper)
        point = Fraction(b, denominator)
        bound = Fraction(upper, 40*denominator)
        for k, number in (("minimum", Fraction(a, denominator)), ("maximum", point),
                          ("lower_endpoint_ceiling", bound)):
            need(row[k] == format(float(number), ".12f"))
        margin = Fraction(1, 500)
        criterion = row["criterion"]
        need(criterion in {"gain", "positive", "noninferior"})
        short = criterion == "gain" and point < margin
        weak = bound <= (-margin if criterion == "noninferior" else 0)
        excluded = short or weak
        need(band["ruled_out"] is excluded)
        for label, flag in (("ruled_out_by_point", short), ("ruled_out_by_endpoint", weak), ("ruled_out", excluded)):
            need(row[label] == str(int(flag)))
        if excluded:
            need(baseline["passed"] == "0")
        blocked[row["family"]] += int(excluded)
    need(len(entries) == 37 and entries == set(limits["contrasts"]) == set(observed["contrasts"]))
    need(limits["excluded"] == dict(blocked))
    return sum(blocked.values())


def paths(inputs, task, ledger, rules):
    import access_recompute as replay
    profile = inputs["references"][task]
    for i, (source, pin) in enumerate(zip(inputs["tasks"][task], ledger, strict=True)):
        facts = replay.reconstruct(profile, source["x"], source["known"], i, rules)
        need(pin["index"] == i and sha(pack(facts)) == pin["numerical"])
        yield source, facts


def audit(stats_id, limits_id, repeat=False):
    stats = document(HERE/"statistics.lock", stats_id)
    measurements = document(HERE/"measurements.lock", stats["measured"])
    released = document(HERE/"outcomes.lock", measurements["release"])
    limits = document(HERE/"attainable.lock", limits_id)
    need(limits["verified"] == released["replayed"] and set(limits["sources"]) == SOURCES)
    for key, digest in limits["sources"].items():
        read(HERE/key, digest)
    before = document(HERE/"attainable.json", limits["summary"])
    after = document(HERE/"statistics.json", stats["results"]["statistics.json"])["tasks"]
    table = list(rows(read(HERE/"attainable.csv", limits["table"])))
    original = list(rows(read(HERE/"comparisons.csv", stats["results"]["comparisons.csv"])))
    expected = {"supplements": 82, "text": 133}
    need(set(before) == set(after) == set(expected) and len(table) == len(original) == 74)
    if repeat:
        import access_attainable as model
        import access_recompute as replay
        _, inputs, _, responses, archive, _ = evidence(stats["measured"])
        rules = replay.programs(responses)
    blocked = {}
    for name, n in expected.items():
        record = before[name]
        need(record["groups"] == n and record["samples"] == 50000)
        need(record["seed"] == {"supplements": 290041, "text": 290042}[name])
        data = [r for r in table if r["task"] == name]
        actual = [r for r in original if r["task"] == name]
        blocked[name] = compare(name, record, after[name], data, actual)
        if repeat:
            stream = paths(inputs, name, archive["records"][name], rules)
            result = model.peer.evaluate(stream, record["seed"], 50000)
            _, rebuilt = model.summarize(name, result)
            need(pack(rebuilt) == pack(record))
            print("replayed", name, n, "journals", flush=True)
    return blocked


if __name__ == "__main__":
    need(len(sys.argv) == 3 or len(sys.argv) == 4 and sys.argv[3] == "--resample")
    print("ruled out of 37", audit(sys.argv[1], sys.argv[2], len(sys.argv) == 4))
