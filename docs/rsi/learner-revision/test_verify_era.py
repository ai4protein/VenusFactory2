"""Independent, outcome-blind verification of the two 1980s metadata inventories.

Only in-memory arguments are used. Running this file executes synthetic tests.
No retrieval code or on-disk cohort is needed.
"""
from collections import Counter
from hashlib import sha256
import re
import unittest


_YEARS = tuple(range(1980, 1990))
_FIELDS = {"paper", "title", "doi", "journal", "literal", "manual",
           "completion", "topics", "complete"}
_FIRST = ("multiple", "prior", "version", "lag", "probe")
_OTHER = ("prior_title", "prior_doi", "duplicate_title", "duplicate_doi", "literal",
          "manual", "completion", "journal", "topics", "complete", "excluded")
_LAYERS = ("weak", "untrained", "primary")


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _number(key):
    return type(key) is str and re.fullmatch("[1-9][0-9]*", key) is not None


def _hash(s):
    return sha256(s.encode("ascii")).hexdigest()


def _fingerprint(key):
    return type(key) is str and re.fullmatch("[0-9a-f]{64}", key) is not None


def _known(key, index):
    # The prior title set uses binary SHA-256. Other archives use hex.
    return bool(key) and (key in index or bytes.fromhex(key) in index)


def _review(row):
    _require(type(row) is dict and set(row) == _FIELDS, "metadata-only fields required")
    _require(_number(row["paper"]), "publication number")
    for k in ("title", "journal"):
        _require(row[k] == "" or _fingerprint(row[k]), "invalid fingerprint")
    _require(type(row["doi"]) is list and all(_fingerprint(k) for k in row["doi"])
             and sorted(set(row["doi"])) == row["doi"], "invalid DOI list")
    _require(all(type(row[k]) is bool for k in ("literal", "manual", "complete")),
             "non-boolean availability")
    _require(all(type(row[k]) is int and row[k] >= 0 for k in ("completion", "topics")),
             "invalid numeric metadata")
    _require(not row["literal"] or row["title"], "literal token without a title")


def _capacity(sizes):
    large = [n for n in sizes if n >= 24]
    blocks = sum(n//24 for n in large)
    training = sum(sizes) - sum(large)
    return dict(papers=sum(sizes), journals=len(sizes), evaluation=len(large),
                training=training, small_journals=len(sizes)-len(large), blocks=blocks,
                block_papers=24*blocks, unused=sum(large)-24*blocks)


def _layers(by_journal, omitted, extra):
    counts = {name: [] for name in _LAYERS}
    for journal, n in by_journal.items():
        if journal in omitted:
            continue
        counts["weak"].append(n)
        if _known(journal, extra["trained"]):
            continue
        counts["untrained"].append(n)
        if not _known(journal, extra["others"]):
            counts["primary"].append(n)
    return {name: _capacity(values) for name, values in counts.items()}


def audit(years, rows, inputs, extra):
    """Validate projection coverage and independently count the eligible capacity.

    annual counts year appearances by first exclusion. overlap counts distinct
    raw inputs by reason and may overlap. Each period gives all three layers
    before and after dropping entire journals shared by eligible articles.
    Passing this check only concerns inventory size.
    """
    _require(type(years) is dict and set(years) == set(_YEARS), "incomplete annual frame")
    _require(len(inputs) == 4 and set(extra) == {"titles", "dois", "excluded", "trained", "others"},
             "prior inventory fields")
    old, versions, recent, probes = inputs
    membership = {}
    for year, keys in years.items():
        _require(type(year) is int and isinstance(keys, (list, tuple))
                 and all(_number(k) for k in keys) and len(keys) == len(set(keys)),
                 "invalid annual roster")
        for k in keys:
            membership.setdefault(k, []).append(year)

    # Enumerate collisions before any article is removed. A paper occurring
    # in several years counts only once for alias multiplicity.
    by_id, titles, dois = {}, Counter(), Counter()
    for r in rows:
        _review(r)
        key = r["paper"]
        _require(key in membership and key not in by_id, "unexpected or repeated projection")
        by_id[key] = r
        if r["title"]:
            titles[r["title"]] += 1
        dois.update(r["doi"])
    _require(len(by_id) == len(membership), "incomplete projections")

    annual = {str(y): Counter() for y in _YEARS}
    overlap = Counter()
    populations = [Counter(), Counter()]
    for number, dates in membership.items():
        r = by_id[number]
        title, journal = r["title"], r["journal"]
        flags = (
            len(dates) > 1, number in old, number in versions, number in recent,
            _known(_hash(number), probes),
            _known(title, extra["titles"]) or _known(title, probes),
            any(_known(k, extra["dois"]) or _known(k, probes) for k in r["doi"]),
            titles[title] > 1, any(dois[k] > 1 for k in r["doi"]),
            not r["literal"], not r["manual"],
            len(dates) == 1 and not 0 <= r["completion"]-dates[0] <= 2,
            not journal, r["topics"] < 2, not r["complete"], _known(journal, extra["excluded"]),
        )
        reasons = [name for name, flag in zip(_FIRST+_OTHER, flags, strict=True) if flag]
        overlap.update(reasons)
        first = reasons[0] if reasons else "eligible"
        for y in dates:
            annual[str(y)][first] += 1
            if not reasons:
                populations[int(y >= 1985)][journal] += 1

    shared = populations[0].keys() & populations[1].keys()
    periods = []
    for i, population in enumerate(populations):
        start = 1980+5*i
        flow = sum((annual[str(y)] for y in range(start, start+5)), Counter())
        before = _layers(population, set(), extra)
        after = _layers(population, shared, extra)
        primary = after["primary"]
        candidates = sum(flow.values()) - sum(flow[k] for k in _FIRST)
        _require(flow["eligible"] == before["weak"]["papers"], "eligible flow")
        periods.append(dict(
            period=f"{start}-{start+4}", candidates=candidates, flow=dict(flow),
            before=before, after=after,
            removed_papers=before["weak"]["papers"]-after["weak"]["papers"],
            enough=candidates >= 2880 and primary["evaluation"] >= 120 and primary["training"] >= 2500,
        ))
    return dict(observations=sum(map(len, years.values())), distinct=len(membership),
                multiple=overlap["multiple"], annual={y: dict(v) for y,v in annual.items()},
                overlap=dict(overlap), shared_journals=len(shared), periods=periods,
                proceed=all(p["enough"] for p in periods))


class _Synthetic:
    def __init__(self):
        self.years = {y: [] for y in range(1980, 1990)}
        self.rows = []
        self.inputs = tuple(set() for _ in range(4))
        self.extra = {k: set() for k in ("titles", "dois", "excluded", "trained", "others")}

    def add(self, year, venue, count=1, **changes):
        for _ in range(count):
            number = str(1001+len(self.rows))
            row = dict(paper=number, title=_hash("title"+number), doi=[],
                       journal=_hash(venue), literal=True, manual=True,
                       completion=year, topics=2, complete=True)
            row.update(changes)
            self.rows.append(row)
            self.years[year].append(number)
        return self.rows[-1]

    def check(self):
        return audit(self.years, self.rows, self.inputs, self.extra)


class InventoryTests(unittest.TestCase):
    def test_exact_minimum_and_no_borrowing(self):
        db = _Synthetic()
        for y in (1980, 1985):
            for j in range(120):
                db.add(y, f"large-{y}-{j}", 24)
            db.add(y+1, f"large-{y}-0")
            for j in range(108):
                db.add(y, f"small-{y}-{j}", 23)
            db.add(y, f"tail-{y}", 16)
        report = db.check()
        self.assertTrue(report["proceed"])
        for p in report["periods"]:
            self.assertEqual(p["candidates"], 5381)
            self.assertEqual(p["after"]["primary"],
                             dict(papers=5381, journals=229, evaluation=120, training=2500,
                                  blocks=120, block_papers=2880, unused=1, small_journals=109))
        # A 25th article cannot substitute for one missing small-journal paper.
        lost = db.rows[-1]
        lost["manual"] = False
        db.add(1980, "extra", 20)
        report = db.check()
        self.assertEqual(report["periods"][1]["after"]["primary"]["training"], 2499)
        self.assertFalse(report["proceed"])
        lost["manual"] = True
        db.extra["others"].add(_hash("large-1980-3"))
        report = db.check()
        self.assertEqual(report["periods"][0]["after"]["primary"]["evaluation"], 119)
        self.assertEqual(report["periods"][0]["after"]["untrained"]["evaluation"], 120)
        self.assertFalse(report["proceed"])

    def test_only_eligible_cross_period_presence_counts(self):
        db = _Synthetic()
        db.add(1984, "both", 49)
        db.add(1985, "both")
        db.add(1981, "first", 24)
        db.add(1989, "first", complete=False)
        db.add(1986, "last", 13)
        db.add(1987, "last", 11)
        result = db.check()
        self.assertEqual(result["shared_journals"], 1)
        left, right = result["periods"]
        self.assertEqual(left["before"]["weak"]["blocks"], 3)
        self.assertEqual(left["removed_papers"], 49)
        self.assertEqual(right["removed_papers"], 1)
        for p in (left, right):
            self.assertEqual(p["after"]["primary"]["evaluation"], 1)
            self.assertEqual(p["after"]["primary"]["training"], 0)
        db.rows.reverse()
        self.assertEqual(result, db.check())

    def test_nested_history_layers(self):
        db = _Synthetic()
        for j, size in (("eligible", 48), ("other", 24), ("trained", 24),
                        ("other_and_trained", 23), ("excluded", 60), ("tiny", 7)):
            db.add(1981, j, size)
        db.extra["excluded"].add(_hash("excluded"))
        db.extra["trained"].update((_hash("trained"), _hash("other_and_trained")))
        db.extra["others"].update((_hash("other"), _hash("other_and_trained")))
        first = db.check()["periods"][0]
        self.assertEqual(first["flow"], {"eligible": 126, "excluded": 60})
        for key, expected in (("weak", (3, 30)), ("untrained", (2, 7)), ("primary", (1, 7))):
            counts = first["after"][key]
            self.assertEqual((counts["evaluation"], counts["training"]), expected)
        self.assertEqual(first["after"]["primary"]["blocks"], 2)

    def test_raw_collision_with_ineligible_and_cross_year_papers(self):
        db = _Synthetic()
        one = db.add(1980, "old")
        db.inputs[0].add(one["paper"])
        db.add(1981, "shadow", title=one["title"])
        two = db.add(1980, "two", doi=[_hash("d")])
        db.years[1985].append(two["paper"])
        db.add(1986, "unique", doi=sorted([_hash("e"), _hash("d")]))
        db.add(1983, "missing", title="", literal=False)
        db.add(1983, "missing", title="", literal=False)
        db.add(1984, "nondoi", 3)
        out = db.check()
        self.assertEqual((out["observations"], out["distinct"], out["multiple"]), (10, 9, 1))
        self.assertEqual(out["annual"]["1980"], dict(prior=1, multiple=1))
        self.assertEqual(out["annual"]["1981"], dict(duplicate_title=1))
        self.assertEqual(out["annual"]["1985"], dict(multiple=1))
        self.assertEqual(out["annual"]["1986"], dict(duplicate_doi=1))
        self.assertEqual(out["overlap"]["duplicate_doi"], 2)
        self.assertEqual(out["overlap"]["duplicate_title"], 2)
        self.assertEqual(out["annual"]["1983"], dict(literal=2))
        self.assertEqual(out["annual"]["1984"], dict(eligible=3))

    def test_all_history_channels_and_metadata_boundaries(self):
        db = _Synthetic()
        for i in range(4):
            k = db.add(1980, "old")["paper"]
            db.inputs[i].add(k if i != 3 else _hash(k))
        hit = db.add(1980, "old")
        db.extra["titles"].add(bytes.fromhex(hit["title"]))
        db.extra["dois"].add(_hash("prior"))
        db.add(1980, "d", doi=sorted([_hash("prior"), _hash("new")]))
        for change in (dict(completion=1979), dict(completion=1983), dict(completion=0),
                       dict(literal=False), dict(manual=False), dict(complete=False),
                       dict(topics=1), dict(journal="")):
            db.add(1980, "j", **change)
        db.add(1980, "j", completion=1982)
        db.add(1980, "j")
        first = db.check()["periods"][0]
        self.assertEqual(first["flow"], dict(prior=1, version=1, lag=1, probe=1, prior_title=1,
                                             prior_doi=1, completion=3, literal=1, manual=1,
                                             complete=1, topics=1, journal=1, eligible=2))
        self.assertEqual(first["candidates"], 12)

    def test_incomplete_or_malformed_projection_fails_closed(self):
        for case in ("missing_year", "duplicate", "missing", "extra", "wrong_number",
                     "boolean", "extra_field", "bad_hash", "repeated_doi", "bad_topics"):
            db = _Synthetic()
            item = db.add(1980, "j")
            if case == "missing_year":
                del db.years[1981]
            elif case == "duplicate":
                db.years[1980].append(item["paper"])
            elif case == "missing":
                db.rows.clear()
            elif case == "extra":
                db.rows.append(item.copy())
            elif case == "wrong_number":
                item["paper"] = "99999"
            elif case == "boolean":
                item["literal"] = 1
            elif case == "extra_field":
                item["unreviewed"] = "not allowed"
            elif case == "bad_hash":
                item["title"] = "not hashed"
            elif case == "repeated_doi":
                item["doi"] = [_hash("key")]*2
            elif case == "bad_topics":
                item["topics"] = True
            with self.subTest(case=case), self.assertRaises(ValueError):
                db.check()


if __name__ == "__main__":
    unittest.main()
