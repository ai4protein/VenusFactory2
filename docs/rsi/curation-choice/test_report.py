"""Reconcile every data row in the paper-facing tables with the frozen run."""
import json
from pathlib import Path
import re
import unittest


HERE = Path(__file__).resolve().parent
TASKS = ("act", "ias")
ARMS = ("paired", "permuted", "unaided")


def load(name):
    return json.loads((HERE / name).read_text("ascii"))


def interval(item):
    low, high = item["interval"]
    return f'{item["gain"]:+.3f} [{low:.3f}, {high:.3f}]'


class Report(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = (HERE / "README.md").read_text("ascii")
        cls.tables = [
            [[field.strip() for field in row[1:-1].split("|")]
             for row in block.splitlines()[2:]]
            for block in cls.text.split("\n\n") if block.startswith("|")
        ]
        cls.results = load("results.json")
        cls.answers = cls.results["answers"]

    def test_losses(self):
        self.assertEqual(len(self.tables), 4)
        expected = []
        for task in TASKS:
            profiles = self.answers[task]["profiles"]
            for arm in ARMS:
                row = [task.upper(), arm.title()]
                for step in range(5):
                    loss = profiles[f"{arm}.{step}.warm"]["loss"]
                    row.append(f"{loss:.3f}")
                expected.append(row)
        self.assertEqual(self.tables[0], expected)

    def test_intervals(self):
        labels = [
            ("G4 vs G0", "from_start"),
            ("G3 vs G2", "step_3"),
            ("G4 vs G3", "step_4"),
            ("G4 vs permuted writer", "vs_permuted"),
            ("G4 vs unaided writer", "vs_unaided"),
            ("G4 vs always adopt", "vs_base.adopt"),
            ("G4 full vs empty history", "benefit_4"),
            ("G4 full vs first wave only", "vs_first"),
            ("G4 full vs shuffled memory", "vs_shuffled"),
            ("Change in pairing advantage since G0", "change_pairing"),
            ("G4 vs removing explicit error terms", "vs_no_regret"),
            ("Change in relevant papers per two reads", "reading_change"),
        ]
        expected = [
            [label, *[interval(self.answers[t]["contrasts"][key]) for t in TASKS]]
            for label, key in labels
        ]
        self.assertEqual(self.tables[1], expected)

    def test_decisions(self):
        diagnostic = load("diagnostics.json")
        rows = []
        for task in TASKS:
            profiles = self.answers[task]["profiles"]
            for step in (0, 4):
                name = f"paired.{step}.warm"
                counts = diagnostic[task]["partitions"][name]["counts"]
                raw = profiles[name]["raw"]
                rows.append([task.upper(), f"G{step}", str(raw["decisions"]),
                             str(counts["held"]), str(raw["harm_adopt"]),
                             str(raw["harm_revert"]), str(raw["revert"])])
            for step in range(2, 5):
                self.assertEqual(profiles[f"paired.{step}.warm"]["raw"]["revert"], 0)
        self.assertEqual(self.tables[2], rows)

    def test_submissions(self):
        usage = self.results["usage"]
        rows = []
        for group in ("initial", *ARMS, "all"):
            stats = usage["all"] if group == "all" else usage["groups"][group]
            fields = ("input_tokens", "output_tokens", "total_tokens")
            rows.append(["Shared starts" if group == "initial" else group.title(),
                         f'{stats["valid"]} / {stats["requests"]}',
                         *[f'{stats["usage"][key]:,}' for key in fields]])
        self.assertEqual(self.tables[3], rows)
        self.assertIn(f'{usage["all"]["reconnections"]} reconnections', self.text)
        entries = (HERE / "requests.jsonl").read_text("ascii").splitlines()
        invalid = [row for row in map(json.loads, entries) if row["status"] != "valid"]
        self.assertEqual(len(invalid), 4)
        for entry in invalid:
            self.assertIn(f'{entry["usage"]["total_tokens"]:,}', self.text)

    def test_equivalent_controls(self):
        for task, actions in load("actions.json").items():
            with self.subTest(collection=task):
                for step in range(5):
                    self.assertEqual(actions[f"paired.{step}.cold"], actions["base.screen"])
                for baseline in ("global", "local", "smooth"):
                    self.assertEqual(actions[f"base.{baseline}"], actions["base.adopt"])

    def test_relative_references(self):
        for target in re.findall(r"\]\(([^)]+)\)", self.text):
            if not target.startswith("https://"):
                self.assertTrue((HERE / target).is_file(), target)
