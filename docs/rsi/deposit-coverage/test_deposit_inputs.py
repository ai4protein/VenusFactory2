"""Article fields, missing links, and disjoint support and terminal readers."""
from unittest import TestCase

import deposit_inputs as features
from deposit_service import order
from test_deposit_records import item


class Permitted(dict):
    def __init__(self, use, *args, **kwargs):
        self.use = use
        super().__init__(*args, **kwargs)

    def assert_access(self, key):
        if key not in self.use:
            raise AssertionError(key)

    def get(self, key, default=None):
        self.assert_access(key)
        return super().get(key, default)

    def __getitem__(self, key):
        self.assert_access(key)
        return super().__getitem__(key)


def setup():
    catalog, held = [], {}
    for role, size in (("fit", 32), ("assessment", 64)):
        held[role] = []
        for i in range(size):
            papers = []
            for k in range(8):
                row = item(k+1)
                row["DOI"] = f"10.4321/{role}-{i}-{k}"
                papers.append(order("work", row["DOI"]))
                if k % 2:
                    row["link"] = [{"URL": "https://example.invalid/file",
                                    "intended-application": "text-mining"}]
                catalog.append((role, k, row))
            held[role].append(dict(member=i % 23, group=role+str(i), works=papers, own=False,
                                   previous=i % 3 == 2, med=i % 4 == 3))
    return catalog, held


def allowed(phase, papers):
    def replay(_):
        for role, j, row in papers:
            use = {"DOI"}
            if (role == "fit") == (phase == "fit") and phase != "terminal":
                use.update(("title", "published", "author"))
            if phase == "fit" and role == "fit" or role == "assessment" and (
                    phase == "support" and j < 4 or phase == "terminal" and j >= 4):
                use.add("link")
            yield None, Permitted(use, row)
    return replay


class Links(TestCase):
    def test_codes(self):
        positive = {"URL": "https://example.invalid/path", "intended-application": "text-mining"}
        self.assertEqual(features.target({}), 0)
        self.assertEqual(features.target({"link": []}), 0)
        self.assertEqual(features.target({"link": [{}, positive]}), 1)
        self.assertEqual(features.target({"link": [dict(positive, URL="http://example.invalid")]}), 1)
        for alt in ("", "tdm", "similarity-checking", "Text-Mining"):
            self.assertEqual(features.target({"link": [{**positive, "intended-application": alt}]}), 0)
        for url in ("", "/relative", "file://example.invalid", "https:///", "https://[", "https://bad host", "http://:90"):
            self.assertEqual(features.target({"link": [dict(positive, URL=url)]}), 0)
        self.assertRaises(ValueError, features.target, {"link": "unknown"})

    def test_features(self):
        row = item(author=[{"name": "Ž, Lab"}, {"family": "Lee", "given": "D."}])
        vals = features.features(Permitted({"title", "published", "author"}, row))
        self.assertEqual((len(vals), vals[1], vals[6], vals[7], vals[8]), (9, -750, 1000, 1000, 1))

    def test_read_boundaries_and_class_minimum(self):
        rows, catalog = setup()
        phases = {p: features.extract(catalog, None, phase=p, stream=allowed(p, rows))
                  for p in ("fit", "support", "terminal")}
        self.assertEqual([v["known"] for v in phases["support"]], [[0, 1, 0, 1]]*64)
        self.assertEqual(phases["terminal"], [[0, 1, 0, 1]]*64)
        report = dict(sizes=dict(fit=32, assessment=64))
        _, counts, ready = features.ready(phases["fit"], report)
        self.assertEqual((counts, ready), ([128, 128], True))
        for group in phases["fit"]:
            for value in group:
                value[1] = 0
        _, counts, ready = features.ready(phases["fit"], report)
        self.assertEqual((counts, ready), ([256, 0], False))

    def test_numerical_validation(self):
        rows, assignments = setup()
        data = {p: features.extract(assignments, None, phase=p, stream=allowed(p, rows))
                for p in ("fit", "support")}
        data["members"] = features.members(assignments)
        data["contact"] = [r["med"] for r in assignments["assessment"]]
        report = dict(sizes=dict(fit=32, assessment=64), distinct_members=23, largest=3,
                      fit_overlap=21, med_overlap=16, neither=32)
        sample = features.ready(data["fit"], report)[0]
        data["reference"] = features.reference(sample).describe()
        self.assertEqual(features.verify(data, report).describe(), data["reference"])
        data["support"][0]["x"][0][6] = -1000
        self.assertRaises(ValueError, features.verify, data, report)
        data["support"][0]["x"][0][6] = 1000
        data["members"][0] = 1
        self.assertRaises(ValueError, features.verify, data, report)

    def test_missing_and_reused_records(self):
        rows, catalog = setup()
        for data in (rows[1:], rows+[rows[0]]):
            self.assertRaises(ValueError, features.extract, catalog, None, phase="fit", stream=allowed("fit", data))
        catalog["assessment"][0]["works"] = catalog["fit"][-1]["works"]
        self.assertRaises(ValueError, features.slots, catalog)
