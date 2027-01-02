"""Independent checks for the decision-cost analysis, including ties and missing actions."""
import csv
from hashlib import sha256
import importlib.util
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest


HERE = Path(__file__).resolve().parents[2] / "docs/rsi/revision-external"
SPEC = importlib.util.spec_from_file_location("decision_cost_reader", HERE / "choice_costs.py")
reader = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(reader)


def example(costs, choice):
    keep, install, back = costs
    available = [k for k in costs if k is not None]
    minimum = min(available)
    regret = costs[choice] - minimum
    d = {"n": 1, "J": costs[choice], "J_regret": regret}
    for i, a in enumerate(("keep", "install", "return")):
        d["J_" + a] = int(i == choice)
    applied = {
        "wrong_keep": regret if choice == 0 else 0,
        "harm_install": install - keep if choice == 1 else 0,
        "harm_return": back - keep if choice == 2 else 0,
        "miss_install": keep - install if choice == 0 else 0,
        "miss_return": keep - back if back is not None and choice == 0 else 0,
    }
    for k, x in applied.items():
        d["J_" + k] = int(x >= 1000)
        d["J_cost_" + k] = x if x >= 1000 else 0
    return d, minimum


def combined(records):
    pairs = [example(*r) for r in records]
    return ({k: sum(d[k] for d, _ in pairs) for k in reader.COLUMNS},
            len(pairs), sum(m for _, m in pairs))


def fixture(field):
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=("field", "month", "history", "oracle", *reader.COLUMNS))
    writer.writeheader()
    rows = {}
    for choice in (0, 1, 2):
        for count in (0, 10, 15):
            rows[choice, count] = combined([((90000, 40000, 10000), choice)] * count)
    for i, month in enumerate(reader.MONTHS):
        n = 0 if i >= 24 else 15 if i == 0 else 10
        writer.writerow(dict(field=field, month=month, history="fixed", oracle=10000 * n, n=n))
        for g in range(1, 6):
            for arm in (("shared",) if g == 1 else reader.ARMS):
                for b in range(9):
                    enabled = (arm == "matched" and g >= 3) or (arm == "ordinary" and g >= 4)
                    choice = (2 if b == 0 else 1) if enabled else 0
                    writer.writerow(dict(field=field, month=month, history=f"alert36-{b:02d}-{arm}-{g}",
                                         **rows[choice, n][0]))
    return out.getvalue().encode("ascii")


class CostTests(unittest.TestCase):
    def test_double_miss(self):
        r = reader.account(*combined([((90000, 40000, 10000), 0)]))
        self.assertEqual((r["missed_install_only"], r["missed_return_only"], r["missed_both"]), (0, 0, 1))
        self.assertEqual((r["unique_errors"], r["retain_cost"], r["remainder"]), (1, 80000, 0))

    def test_harmful_change_has_another_available_opportunity(self):
        r = reader.account(*combined([((40000, 90000, 10000), 1), ((40000, 10000, 90000), 2)]))
        self.assertEqual((r["install_cost"], r["return_cost"], r["remainder"]), (50000, 50000, 60000))
        self.assertEqual(r["regret"], 160000)

    def test_threshold_tie_and_missing_return(self):
        r = reader.account(*combined([
            ((3025, 2025, None), 0), ((3600, 2601, None), 0),
            ((10000, 10000, 10000), 2), ((90000, 90000, 10000), 0),
        ]))
        self.assertEqual(r["missed_install_only"], 1)
        self.assertEqual(r["missed_return_only"], 1)
        self.assertEqual(r["unique_errors"], 2)
        self.assertEqual(r["remainder"], 999)

    def test_probability_grid(self):
        values = (10, 45, 51, 55, 60, 500, 945, 955, 990)
        for y in (0, 1000):
            losses = [(p - y) ** 2 for p in values]
            for keep in losses:
                for install in losses:
                    for back in [*losses, None]:
                        menu = (keep, install, back)
                        best = min(k for k in menu if k is not None)
                        for chosen, cost in enumerate(menu):
                            if cost is None:
                                continue
                            terms = reader.account(*combined([(menu, chosen)]))
                            self.assertEqual(sum(terms[k] for k in reader.COMPONENTS), cost - best)
                            mistake = keep - best >= 1000 if chosen == 0 else cost - keep >= 1000
                            self.assertEqual(terms["unique_errors"], int(mistake))
                            self.assertEqual(terms["missed_both"], int(
                                chosen == 0 and back is not None and max(install, back) <= keep - 1000))

    def test_reject_inconsistent_counts_and_costs(self):
        row, n, lower = combined([((90000, 40000, 10000), 0)])
        for key, value in (("J_wrong_keep", 0), ("J_cost_wrong_keep", 130000), ("J", 90001),
                           ("J_cost_miss_return", 90000), ("J_keep", 2), ("n", 2)):
            with self.subTest(key=key):
                self.assertRaises(ValueError, reader.account, {**row, key: value}, n, lower)

    def test_deleting_months_renormalizes_and_excludes_empty_months(self):
        r = reader.omitted(10_000, 3, {"a": [20_000, 2], "b": [-10_000, 1], "c": [0, 0]})
        self.assertEqual(r, dict(negative=1, positive=1, zero=0, minimum=-0.01, maximum=0.01))

    def test_calendar_and_integrity(self):
        with TemporaryDirectory() as d:
            root = Path(d).resolve()

            def save(name, data):
                (root / name).write_bytes(data)
                return sha256(data).hexdigest()

            tables = {field + "_months.csv": save(field + "_months.csv", fixture(field))
                      for field in reader.FIELDS}
            pointer = save("outcomes.lock", json.dumps(dict(statistics=tables)).encode())
            mark = save("statistics.lock", json.dumps(dict(outcomes=pointer)).encode())
            data = reader.review(root, mark)
            for item in data["fields"].values():
                self.assertEqual(len(item["levels"]), 17)
                self.assertEqual(len(item["steps"]), 16)
                result = item["steps"][4]
                self.assertEqual((result["start"], result["end"]), (2, 3))
                self.assertAlmostEqual(result["gain"], (0.08 + 8 * 0.05) / 9)
                self.assertAlmostEqual(sum(result["contributions"].values()), result["gain"])
                self.assertEqual(result["decisions"], 245 * 9)
                self.assertEqual(result["omit_block"]["minimum"], 0.05)
                self.assertEqual(result["omit_month"]["positive"], 24)
                self.assertAlmostEqual(item["steps"][9]["gain"], -result["gain"])
            self.assertRaises(ValueError, reader.review, root, "0" * 64)
            save("plant_biology_months.csv", b"incomplete")
            self.assertRaises(ValueError, reader.review, root, mark)

    def test_duplicate_month(self):
        name = reader.FIELDS[0]
        source = fixture(name)
        self.assertRaises(ValueError, reader.read_months, source + source.splitlines()[1] + b"\n", name)
