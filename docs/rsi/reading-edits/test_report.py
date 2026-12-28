"""Verify each numeric cell in the three article-facing tables."""
import json
import re
from unittest import TestCase
from conditioning import inputs
from inventory import HERE


class Report(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.content = (HERE/"README.md").read_text(encoding="ascii")
        cls.tables = [[[v.strip() for v in line.strip("|").split("|")]
                       for line in block.splitlines()[2:]]
                      for block in cls.content.split("\n\n") if block.startswith("|")]
        cls.panel, cls.decisions, report = inputs()
        cls.r = report["results"]

    def test_references(self):
        for link in re.findall(r"\]\(([^)]+)\)", self.content):
            if not link.startswith("https://"):
                self.assertTrue((HERE/link).is_file(), link)
        self.assertEqual(len(self.tables), 3)

    def test_combined(self):
        means = self.r["mean"]
        keys = ["paired", "frozen", "permuted", "simulated", "peer", "others",
                "selector", "supervised", "best_fixed"]
        values = [means[k] for k in keys[:-1]]+[self.r["best_fixed"]]
        expected = [[f"{item:.4f}", f"{means['paired']-item:+.4f}"] for item in values]
        self.assertEqual([r[1:] for r in self.tables[0]], expected)

    def test_windows(self):
        expected = []
        for wave, row in zip(self.panel[1:], self.r["windows"], strict=True):
            expected.append([str(sum(map(len,wave)))]+[f"{row[k]:.4f}" for k in (
                "frozen", "paired", "permuted", "simulated", "supervised")])
        self.assertEqual([r[1:] for r in self.tables[1]], expected)

    def test_parents(self):
        attribution = json.loads((HERE/"conditioning.json").read_bytes())
        expected = []
        for parent, cell in zip(self.r["parents"], attribution["parent"], strict=True):
            expected.append([f"{parent['frozen']:.4f}"] +
                            [f"{cell[k]:+.4f}" for k in ("paired", "conditional", "residual")])
        self.assertEqual([r[1:] for r in self.tables[2]], expected)

    def test_edits(self):
        vectors = [tuple(p["paired"][0]["w"]) for wave in self.decisions for p in wave]
        starts = {tuple(p["frozen"][0]["w"]) for p in self.decisions[0]}
        self.assertEqual((len(vectors), len(set(vectors)), len(set(vectors)-starts)),
                         (224, 199, 192))
        pools = [p for wave in self.panel[1:] for stream in wave for p in stream]
        self.assertEqual(len(pools), 290)
        self.assertEqual(sum(x[-1] for p in pools for x in p), 1478)
        self.assertEqual(sum(all(x[-1] for x in p) for p in pools), 9)
