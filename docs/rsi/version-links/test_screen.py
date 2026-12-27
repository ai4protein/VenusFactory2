"""Synthetic-only checks of family screening and the private metadata projection."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import acquire
import inventory
import screen


def digest(value):
    return sha256(value.encode("utf8")).hexdigest()


def ref(source, number, kind):
    return dict(source=source, id=number, type=kind)


def articles(number):
    med, ppr = str(number), f"PPR{number}"
    common = dict(pubYear="2020", abstractText="private abstract", authorString="private author",
                  affiliation="private address", fullText="private text")
    m = dict(common, id=med, pmid=med, source="MED", title=f"Article PROTEINS, {med}!",
             doi=f"doi: 10.9999/Final{med}", firstPublicationDate="2020-03-01",
             journalInfo={"journal": dict(nlmid=f"journal{med}", title="Private Venue")},
             commentCorrectionList={"commentCorrection": [ref("PPR", ppr, "Preprint in")]})
    p = dict(common, id=ppr, source="PPR", title=f"Draft {med}",
             doi=f"https://doi.org/10.9999/Draft{med}", firstPublicationDate="2020-02-29",
             commentCorrectionList={"commentCorrection": [ref("MED", med, "Preprint of")]})
    return m, p


def pair(number=1):
    m, p = articles(number)
    return acquire.project(m, "MED"), acquire.project(p, "PPR")


def run(*pairs, prior=None, probe=None):
    med = [m for m, _ in pairs]
    pre = {p["number"]: p for _, p in pairs if p is not None}
    return screen.screen(med, pre, prior or tuple(set() for _ in range(5)), probe or set())


class FamilyScreen(unittest.TestCase):
    def check_reason(self, reason, *pairs, **kwargs):
        results, info = run(*pairs, **kwargs)
        self.assertEqual(results, [])
        self.assertEqual(info["flow"], {reason: len(pairs)})
        self.assertEqual(info["components"], {reason: 1})

    def test_projection_and_anonymous_public_summary(self):
        m, p = pair(123456)
        self.assertEqual(m["title"], digest("article proteins 123456"))
        self.assertEqual(m["doi"], digest("10.9999/final123456"))
        self.assertEqual(p["doi"], digest("10.9999/draft123456"))
        self.assertEqual(m["venue"], digest("journal123456"))
        self.assertTrue(m["literal"])
        self.assertEqual(m["tokens"], [digest("record-link/v1/" + w)[:24]
                                       for w in ("article", "proteins", "123456")])
        private, public = run((m, p))
        self.assertEqual(set(public), {"components", "flow", "cohorts", "pairs"})
        self.assertEqual(set(private[0]), {"q", "doc", "query", "tokens", "asof", "available",
                                          "journal", "literal", "year", "fresh"})
        self.assertEqual(private[0]["q"], digest("q/v1/123456"))
        self.assertEqual(private[0]["doc"], digest("d/v1/PPR123456"))
        self.assertEqual(private[0]["query"], m["tokens"])
        self.assertEqual(private[0]["tokens"], p["tokens"])
        for token in ("private", "10.9999/", "article proteins", "draft 123456", "journal123456"):
            self.assertNotIn(token, json.dumps([m, p, private, public]).lower())
        for private_value in (m["number"], p["number"], m["venue"], m["title"], p["doi"],
                              *m["tokens"], *p["tokens"], private[0]["q"], private[0]["doc"]):
            self.assertNotIn(private_value, json.dumps(public))

    def test_transitive_connections_include_ineligible_and_dangling_records(self):
        m1, p1 = pair(1)
        m2, p2 = pair(2)
        m3, p3 = pair(3)
        m4, p4 = pair(4)
        p1["family"].append("PPR777")
        p2["family"].append("PPR777")
        p2["doi"] = m3["doi"]
        p3["title"] = p4["title"]
        p4["others"] = ["9999"]
        chain = ((m1, p1), (m2, p2), (m3, p3), (m4, p4))
        self.check_reason("multiple_records", *chain)
        prior = ({"9999"}, set(), set(), set(), set())
        self.check_reason("known_number", *reversed(chain), prior=prior)
        self.check_reason("schema", *chain, probe={digest("ppr777")})
        ok, report = run(pair(5), *chain, prior=prior)
        self.assertEqual(len(ok), 1)
        self.assertEqual(report["flow"], {"known_number": 4, "eligible": 1})
        self.assertEqual(report["components"], {"known_number": 1, "eligible": 1})

    def test_first_exclusion_and_overlap_via_either_source(self):
        m, p = pair()
        m["venue"] = ""
        prior = [{"1"}, {bytes.fromhex(p["title"])}, {m["doi"]}, set(), set()]
        for index, reason in enumerate(("known_number", "known_title", "known_doi")):
            self.check_reason(reason, (m, p), prior=prior, probe={p["doi"]})
            prior[index].clear()
        self.check_reason("schema", (m, p), probe={p["doi"]})
        self.check_reason("missing_journal", (m, p))
        for row in (m, p):
            self.check_reason("known_title", (m, p),
                              prior=(set(), {bytes.fromhex(row["title"])}, set(), set(), set()))
            self.check_reason("known_doi", (m, p),
                              prior=(set(), set(), {row["doi"]}, set(), set()))

    def test_journal_exclusion_wins_over_training_and_literal_intersection(self):
        m1, p1 = pair(1)
        m2, p2 = pair(2)
        m3, p3 = pair(3)
        m3["literal"] = False
        prior = (set(), set(), set(), {m1["venue"]}, {m1["venue"], m2["venue"]})
        pairs, info = run((m1, p1), (m2, p2), (m3, p3), pair(4), prior=prior)
        self.assertEqual(info["flow"], {"evaluated_journal": 1, "eligible": 3})
        self.assertEqual([r["q"] for r in pairs], sorted(x["q"] for x in pairs))
        self.assertEqual({r["journal"] for r in pairs if not r["fresh"]}, {m2["venue"]})
        self.assertEqual({k: v["records"] for k, v in info["cohorts"].items()},
                         {"all": 3, "fresh": 2, "literal": 2, "literal_fresh": 1})
        self.check_reason("survey_publisher", ({**m1, "venue": digest("101579614")}, p1))
        for venue, doi in (("eLife", "10.9999/xyz"), ("Other", "10.7554/eLife.123")):
            item, _ = articles(1)
            item["journalInfo"]["journal"]["title"] = venue
            item["doi"] = doi
            self.check_reason("survey_publisher", (acquire.project(item, "MED"), p1))

    def test_version_membership_and_many_to_one(self):
        m, p = articles(1)
        p["versionList"] = {"version": [{"id": "PPR2", "source": "PPR"}]}
        projected = acquire.project(p, "PPR")
        self.assertEqual(projected["family"], ["PPR1", "PPR2"])
        first = acquire.project(m, "MED"), projected
        self.check_reason("multiple_records", first, pair(2))
        self.check_reason("schema", first, probe={digest("ppr2")})
        p["versionList"]["version"].append({"id": "bad", "source": "PPR"})
        self.check_reason("ambiguous_link", (first[0], acquire.project(p, "PPR")))
        other, _ = pair(9)
        other["links"] = ["PPR1"]
        self.check_reason("multiple_records", first, (other, None))
        old, pre = pair()
        _, extra = pair(4)
        old["links"].append("PPR4")
        _, summary = screen.screen([old], {"PPR1": pre, "PPR4": extra},
                                   (set(), set(), set(), set(), set()), set())
        self.assertEqual(summary["flow"], {"multiple_records": 1})

    def test_reciprocal_relations_and_unresolved_membership(self):
        m, p = pair()
        self.check_reason("no_preprint", (m, None))
        for field in ({"links": []}, {"links": ["1", "99"]}, {"others": ["9"]},
                      {"ambiguous": True}, {"family_missing": True}):
            self.check_reason("ambiguous_link", (m, {**p, **field}))
        self.check_reason("ambiguous_link", ({**m, "links": []}, p))
        item, _ = articles(1)
        item["commentCorrectionList"]["commentCorrection"].append(ref("PPR", "bad", "Preprint in"))
        self.check_reason("ambiguous_link", (acquire.project(item, "MED"), p))

    def test_missing_aliases_are_not_edges_and_equal_titles_are_valid(self):
        pairs = []
        for i in (1, 2):
            m, p = pair(i)
            pairs.append(({**m, "doi": ""}, {**p, "title": ""}))
        _, info = run(*pairs)
        self.assertEqual(info["components"], {"ambiguous_doi": 2})
        m, p = pair()
        self.check_reason("ambiguous_doi", (m, {**p, "doi": m["doi"]}))
        self.check_reason("missing_title", (m, {**p, "title": ""}))
        rows, _ = run((m, {**p, "title": m["title"], "tokens": m["tokens"]}))
        self.assertEqual(rows[0]["tokens"], rows[0]["query"])

    def test_dates_include_ties_and_reject_future_or_malformed(self):
        m, p = pair()
        rows, _ = run((m, {**p, "date": m["date"]}))
        self.assertEqual(rows[0]["available"], rows[0]["asof"])
        self.check_reason("date", (m, {**p, "date": "2020-03-02"}))
        self.check_reason("date", ({**m, "date": ""}, p))
        self.check_reason("date", (m, {**p, "date": ""}))
        item, _ = articles(1)
        for invalid in ("2019-02-29", "2020-3-01", "20200301", "2020-03-01T00:00:00"):
            with self.assertRaises(ValueError):
                acquire.project({**item, "firstPublicationDate": invalid}, "MED")

    def test_reject_colliding_ids_wrong_map_keys_and_orphaned_components(self):
        m, p = pair()
        with self.assertRaises(ValueError):
            list(screen.components([m, m], {"PPR1": p}))
        with self.assertRaises(ValueError):
            list(screen.components([m], {"PPR2": p}))
        with self.assertRaises(ValueError):
            list(screen.components([], {"PPR1": p}))

    def test_schema_fingerprints_bind_both_sources_without_cache_reads(self):
        fields, links = {}, {}
        for src, item in zip(("MED", "PPR"), articles(17), strict=True):
            data = {"resultList": {"result": [{**item, "pubYear": "2018"}]}}
            fields[src] = inventory.inspect(data)
            links[src] = {"previous": {"fingerprints": [digest("alias" + src)]}}
            with self.assertRaises(ValueError):
                inventory.inspect({"resultList": {"result": [item]}})
        self.assertIn(digest("ppr17"), fields["MED"]["fingerprints"])
        self.assertIn(digest("17"), fields["PPR"]["fingerprints"])
        # All source bytes are in memory and the paths denote synthetic fixtures.
        base, private = Path("fixture-public"), Path("fixture-private")
        store, metadata, events = {}, {}, []
        for src in ("MED", "PPR"):
            name = "relation-" + src.lower()
            first = json.dumps(fields[src]).encode()
            second = json.dumps(links[src]).encode()
            store[private/"inventory"/("fields-" + src.lower() + ".json")] = first
            store[private/"relations"/(name + ".json")] = second
            metadata[src] = {"projection": sha256(first).hexdigest()}
            events.append(dict(name=name, stage="ok", projection=sha256(second).hexdigest()))
        store[base/"inventory.json"] = json.dumps(dict(schema=metadata)).encode()
        store[base/"relations.json"] = json.dumps(dict(events=events)).encode()
        # The additional reconciliation pass has its own source checks.
        # Here emulate only its interface to keep all observations synthetic.
        extra = SimpleNamespace(reconcile=lambda: {digest("draft 98")})
        with patch.dict(sys.modules, {"probe": extra}), \
                patch.object(screen, "BASE", base), patch.object(screen, "PRIVATE", private), \
                patch.object(Path, "read_bytes", lambda key: store[key]):
            probe = screen.schema()
            self.assertTrue({digest("aliasMED"), digest("aliasPPR")} <= probe)
            self.check_reason("schema", pair(17), probe=probe)
            self.check_reason("schema", pair(98), probe=probe)
            for key in store:
                if private not in key.parents:
                    continue
                store[key] += b" "
                with self.assertRaises(ValueError):
                    screen.schema()
                store[key] = store[key][:-1]
