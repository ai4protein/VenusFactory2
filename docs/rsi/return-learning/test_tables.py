"""Check each published table against the numerical replay outputs."""
import json
from pathlib import Path
import unittest


HERE = Path(__file__).resolve().parent


def load(name):
    return json.loads((HERE / (name + ".json")).read_bytes())


def tables():
    chunks = (HERE / "README.md").read_text(encoding="ascii").split("\n\n")
    return [[[cell.strip() for cell in row[1:-1].split("|")]
             for row in block.splitlines()[2:]]
            for block in chunks if block.startswith("|")]


def interval(value):
    lo, hi = value["interval"]
    if not (value["gain"] or lo or hi):
        return "0 [0, 0]"
    return f'{value["gain"]:+.3f} [{lo:.3f}, {hi:.3f}]'


class Tables(unittest.TestCase):
    def test_profiles(self):
        answers = load("results")["answers"]
        expected = []
        for mode in ("recent", "shrink", "own"):
            for name in ("title", "access"):
                curves = answers[name]["results"][mode]["profiles"]["paired"]
                expected.append([name.title(), mode.title(), *(f'{v["warm"]:.3f}' for v in curves)])
        self.assertEqual(expected, tables()[0])

    def test_comparisons(self):
        answers = load("results")["answers"]
        metrics = [
            ("G4 vs G0", "from_start"), ("G3 vs G2", "step_3"),
            ("G4 vs G3", "step_4"), ("G4 vs permuted writer", "warm_permuted"),
            ("G4 vs unaided writer", "warm_unaided"), ("G4 vs pooled forecast", "versus_pooled"),
            ("G4 warm vs cold", "calibration"), ("G4 intact vs shuffled support", "content"),
            ("Change in warm benefit", "learning_since_0"),
        ]
        expected = []
        for label, key in metrics:
            values = [answers[name]["results"]["recent"]["contrasts"][key]
                      for name in ("title", "access")]
            expected.append([label, *map(interval, values)])
        self.assertEqual(expected, tables()[1])

    def test_choices(self):
        arms = load("alternatives")
        expected = []
        for i in range(4):
            pair = [arms[name]["paired"][i] for name in ("title", "access")]
            counts = []
            for step in pair:
                counts.append(", ".join(f"{step['counts'][k]} {k}"
                                        for k in ("hold", "adopt", "return", "failed")
                                        if step["counts"][k]))
            self.assertEqual(*counts)
            expected.append([str(i + 1), counts[0], *(f'{step["actual"]["mean"]:+.3f}' for step in pair)])
        self.assertEqual(expected, tables()[2])

    def test_accounting(self):
        usage = load("metrics")["usage"]
        expected = []
        for name, label in (("initial", "Shared starts"), ("paired", "Paired"),
                            ("permuted", "Permuted"), ("unaided", "Unaided"), ("all", "Total")):
            part = usage["all"] if name == "all" else usage["groups"][name]
            amounts = [part["usage"][kind + "_tokens"] for kind in ("input", "output", "total")]
            expected.append([label, f'{part["valid"]} / {part["requests"]}', *(f"{n:,}" for n in amounts)])
        self.assertEqual(expected, tables()[3])
        self.assertEqual(4, len(tables()))


if __name__ == "__main__":
    unittest.main()
