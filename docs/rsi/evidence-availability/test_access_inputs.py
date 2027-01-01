"""Disallow any accidental use of a later outcome in the support reader."""
from copy import deepcopy
import json
from unittest import TestCase
from unittest.mock import patch

import access_inputs as data
from availability import order
from test_forecasts import data as generated


class Selective(dict):
    def __getitem__(self, key):
        if key not in self:
            raise AssertionError(f"not available in this phase: {key}")
        return super().__getitem__(key)


def examples():
    assignment, articles, num = {}, [], 0
    for role in (*data.DEVELOPMENT, *data.TASKS):
        current = []
        for j in range(8):
            old = []
            for i in range(8):
                num += 1
                old.append(order("entry", str(num)))
                articles.append((role, j, i, str(num)))
            current.append(dict(works=old, group=str(j), own=j % 4 == 0, previous=j % 4 == 2))
        assignment[role] = current
    inventory = dict(sample=dict(sizes={k: 8 for k in assignment}), overlap={
        k: dict(linked_to_own_support=2, linked_to_development=2, no_match=4) for k in data.TASKS})
    training = {k: [[[[*x.values, x.band], flag] for x, flag in zip(xx, yy, strict=True)]
                    for xx, yy in generated(j+15, 8)] for j, k in enumerate(data.source.ROLES)}
    return assignment, articles, training, inventory


def limited(articles, phase, swap=False):
    for role, j, i, num in articles:
        row = Selective(id=num)
        if phase == "support" and (role == "fit_text" or role in data.TASKS):
            row.update(title="Protein test "+num, authorString="A B, C D", firstPublicationDate="2023-02-02")
        if ((phase == "support" and (role == "fit_text" or role in data.TASKS and i < 4))
                or (phase == "terminal" and role in data.TASKS and i >= 4)):
            row[data.OUTCOME[role]] = "Y" if bool((j+i) % 2) != swap else "N"
        yield None, row


class Partition(TestCase):
    def setUp(self):
        self.assignment, self.articles, self.training, self.inventory = examples()

    def test_no_peeking(self):
        early = data.extract(self.assignment, self.articles, release="support",
                             stream=lambda r: limited(r, "support"))
        after = data.extract(self.assignment, self.articles, release="terminal",
                             stream=lambda r: limited(r, "terminal"))
        changed = data.extract(self.assignment, self.articles, release="terminal",
                               stream=lambda r: limited(r, "terminal", swap=True))
        self.assertEqual(set(after), set(data.TASKS))
        for k in data.TASKS:
            self.assertEqual(early[k][0]["known"], [0, 1, 0, 1])
            self.assertEqual(after[k][0], [0, 1, 0, 1])
            self.assertEqual(changed[k][0], [1, 0, 1, 0])
        with self.assertRaises(AssertionError):
            data.extract(self.assignment, self.articles, release="support",
                         stream=lambda r: limited(r, "terminal"))

    def test_group_coverage(self):
        rerun = data.extract
        def artificial(assignment, raw, *, release):
            return rerun(assignment, raw, release=release, stream=lambda r: limited(r, release))
        with patch.object(data, "extract", side_effect=artificial):
            output = data.assemble(self.assignment, self.inventory, self.articles, self.training)
        raw = json.loads(output)
        self.assertEqual(set(data.validate(raw, self.inventory)), set(data.TASKS))
        truth = artificial(self.assignment, self.articles, release="terminal")
        self.assertEqual(data.targets(truth, raw), truth)
        for item in ("Protein test", "A B", "2023-02", "entry", "group", '"id"'):
            self.assertNotIn(item, output.decode())
        for error in range(5):
            bad = deepcopy(raw)
            row = bad["tasks"]["text"][0]
            if error == 0:
                row["known"].append(0)
            if error == 1:
                row["extra"] = 0
            if error == 2:
                row["own"] = not row["own"]
            if error == 3:
                row["x"][0][0] = True
            if error == 4:
                bad["references"]["text"]["count"] += 1
            with self.subTest(error=error), self.assertRaises(ValueError):
                data.validate(bad, self.inventory)

    def test_duplicate_and_missing(self):
        for stream in (self.articles[:-1], self.articles+[self.articles[-1]]):
            with self.assertRaises(ValueError):
                data.extract(self.assignment, stream, release="support", stream=lambda r: limited(r, "support"))
        self.assignment["text"][0]["works"][0] = self.assignment["fit"][0]["works"][0]
        with self.assertRaises(ValueError):
            data.selected(self.assignment)
