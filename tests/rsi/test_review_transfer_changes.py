"""Numerical checks for the secondary comparison of early and late gains."""
import csv
from importlib.util import module_from_spec, spec_from_file_location
import io
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main

import numpy as np


FOLDER = Path(__file__).resolve().parents[2]/"docs/rsi/revision-transfer"
spec = spec_from_file_location("transfer_pace", FOLDER/"pace.py")
pace = module_from_spec(spec)
spec.loader.exec_module(pace)


def data():
    """Dimensions are arm, generation, month, writing block, measure."""
    cube = np.zeros((4, 5, 30, 9, 10), dtype=np.int64)
    for arm in range(4):
        for j in range(5):
            t = np.arange(30)[:, None]
            w = np.arange(9)[None, :]
            adjusted = 400_000 - 10_000*j + 100*arm*j*j + t*w*j
            initial = 410_000 - 3_000*j
            size = 10_000 + 400*j
            credit = 500_000 - 70*j*j + arm*j + 2*t
            reference = 440_000 - j*w
            delta = initial-adjusted
            values = (initial, adjusted, credit, credit+10*j, 430_000, reference,
                      delta, reference-adjusted, delta+size, size)
            for i, value in enumerate(values):
                cube[arm, j, :, :, i] = value
    return cube


def table():
    text = io.StringIO()
    writer = csv.writer(text, lineterminator="\n")
    writer.writerow(["field", "month", "history", "n", *pace.VARIABLES])
    cube = data()
    for t, month in enumerate(pace.MONTHS):
        prefix = [pace.FIELDS[0], month]
        writer.writerow([*prefix, "fixed", 8, *([""]*len(pace.VARIABLES))])
        for a, arm in enumerate(pace.ARMS):
            for j in range(5):
                if j == 0 and a:
                    continue
                for b in range(9):
                    label = pace.history(b, arm, j+1)
                    writer.writerow([*prefix, label, 8, *cube[a, j, t, b]])
    return text.getvalue().encode()


class TestRevisionPace(TestCase):
    def test_change_in_rate_is_distinct_from_positive_gain(self):
        cube = data()
        values, parts = pace.changes(cube)
        # Linear accuracy gains, quadratic decision gains at the first block.
        self.assertEqual(values[0, :, 0, 0, 0].tolist(), [20_000]*6+[0])
        self.assertEqual(values[0, :, 0, 0, 2].tolist(), [140, 420, 700, 980, 280, 840, 560])
        self.assertEqual(values[1, :, 0, 0, 0].tolist(), [200, 600, 1000, 1400, 400, 1200, 800])
        self.assertTrue(np.array_equal(values[..., 0], parts[..., :3].sum(-1)))
        self.assertTrue(np.array_equal(values[..., 1], parts[..., 3:5].sum(-1)))
        self.assertTrue(np.array_equal(values[..., 2], parts[..., 5:7].sum(-1)))
        self.assertTrue(np.array_equal(values[..., 2], parts[..., 7:].sum(-1)))
        cube[1, 0, 0, 0, 1] += 1
        with self.assertRaisesRegex(ValueError, "Unpaired"):
            pace.changes(cube)

    def test_stagnation_or_slower_deterioration(self):
        cube = data()
        cube[:, :, :, :, 2] = np.array([100, 140, 170, 190, 200])[None, :, None, None]
        review = pace.changes(cube)[0][0, :, 0, 0, 2]
        self.assertLess(review[4], 0)
        self.assertLess(review[5], 0)
        self.assertGreater(review[6], 0)
        cube[:, :, :, :, 2] = np.array([200, 150, 150, 150, 150])[None, :, None, None]
        review = pace.changes(cube)[0][0, :, 0, 0, 2]
        self.assertGreater(review[4], 0)
        self.assertEqual(review[5], 0)
        self.assertLess(review[6], 0)

    def test_duplicated_or_unpaired_calendar(self):
        raw = table()
        sizes, cube = pace.read_months(raw, pace.FIELDS[0])
        self.assertEqual(int(sizes.sum()), 240)
        self.assertTrue(np.array_equal(cube, data()))
        saved = raw.splitlines(keepends=True)
        for label, modified in (
            ("Duplicate", raw+saved[2]),
            ("Missing", b"".join(saved[:-1])),
            ("Unpaired", raw.replace(b"shared-1,8,", b"shared-1,7,", 1)),
            ("Loss identity", raw.replace(b",410000,", b",410001,", 1)),
            ("Unexpected field", raw.replace(b"2024-01", b"2023-12", 1)),
            ("header", raw.replace(b"product,square", b"square,square", 1)),
        ):
            with self.subTest(label=label), self.assertRaisesRegex(ValueError, label):
                pace.read_months(modified, pace.FIELDS[0])

    def test_joint_limit_against_direct_sampling(self):
        # Use different field sizes and crossing directions. Recreate each
        # draw by indexing individual rows, independently of the weight code.
        panels = {}
        for f, field in enumerate(pace.FIELDS):
            sizes = np.arange(30) % (3+f) + 7
            cube = data()
            if f:
                cube = cube[:, :, ::-1, ::-1].copy()
            cube *= sizes[None, None, :, None, None]
            panels[field] = sizes, cube
        count = 93
        report, radius, keep = pace.summarize(panels, count)
        self.assertEqual(keep, count)
        rng = np.random.Generator(np.random.PCG64(361701))
        blocks = rng.integers(9, size=(count, 9))
        months = rng.integers(30, size=(count, 30))
        deviations = []
        for field, (sizes, cube) in panels.items():
            # Construct the three scores and both periods using raw sums.
            y = np.stack((-cube[..., 1], cube[..., 5]-cube[..., 1], -cube[..., 2]), axis=-1)
            early = (y[:, 2]-y[:, 0])/2
            late = (y[:, 4]-y[:, 2])/2
            rates = np.stack([*np.diff(y, axis=1).swapaxes(0, 1), early, late, late-early], axis=1)
            rates[1:] = rates[:1]-rates[1:]
            exact = rates.sum((2, 3))/(9*sizes.sum()*1e6)
            results = []
            for m, b in zip(months, blocks, strict=True):
                summed = rates[:, :, m][:, :, :, b].sum((2, 3))
                results.append(summed/(9*sizes[m].sum()*1e6))
            direct = np.stack(results)
            deviations.append(np.abs(direct[:, :, -1]-exact[None, :, -1]))
            center, _, lo, hi = report[field]
            np.testing.assert_array_equal(center, exact)
            np.testing.assert_allclose([lo, hi], np.percentile(direct, [2.5, 97.5], axis=0), atol=1e-15)
        maximum = np.stack(deviations).max((0, 2, 3))
        self.assertAlmostEqual(float(np.percentile(maximum, 95)), radius, places=15)
        rows = list(csv.DictReader(io.StringIO(pace.render(report, radius).decode())))
        self.assertEqual(len(rows), 168)
        self.assertEqual(sum(bool(r["joint_upper"]) for r in rows), 24)
        self.assertTrue(all(bool(r["joint_lower"]) == (r["step"] == "late_minus_early") for r in rows))

    def test_remove_empty_draw_from_both_fields(self):
        size = np.zeros((2, 30), dtype=np.int64)
        size[0, 3] = size[1, 17] = 1
        m, b, n = pace.draws(size, 200)
        self.assertTrue(0 < len(n) < 200)
        self.assertTrue(np.all(m.sum(1) == 30) and np.all(b.sum(1) == 9))
        self.assertTrue(np.all(m[:, (3, 17)]*9 == n) and np.all(n > 0))

    def test_independent_fraction_reader_and_tampered_component(self):
        # Write a small release with invented inputs and exercise only the
        # public reader. Recalculate hashes after changing an estimate.
        from hashlib import sha256
        import json

        spec = spec_from_file_location("fraction_reader", FOLDER/"read_pace.py")
        other = module_from_spec(spec)
        spec.loader.exec_module(other)
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()

            def put(name, obj):
                raw = obj if isinstance(obj, bytes) else json.dumps(obj).encode()
                (root/name).write_bytes(raw)
                return sha256(raw).hexdigest()

            tables, panels = {}, {}
            original = table()
            for field in pace.FIELDS:
                raw = original.replace(pace.FIELDS[0].encode(), field.encode())
                panels[field] = pace.read_months(raw, field)
                tables[field+"_months.csv"] = put(field+"_months.csv", raw)
            counts = {k: 240 for k in panels}
            outcomes = put("outcomes.lock", {"statistics": tables, "totals": {k: {"n": n} for k, n in counts.items()}})
            ev = put("evidence.json", {"resampling": {"omitted": 0}})
            pin = put("statistics.lock", {"outcomes": outcomes, "outputs": {"evidence.json": ev}})
            values, radius, n = pace.summarize(panels)
            self.assertEqual(n, 50_000)
            payload = pace.render(values, radius)
            meta = dict(statistics=pin, method=sha256((FOLDER/"pace.py").read_bytes()).hexdigest(),
                        plan=pace.PROTOCOL, targets=counts, seed=361701, resamples=50000, retained=50000,
                        discarded=0, rows=168, joint_contrasts=24, radius=pace.decimal(radius),
                        table=put("pace.csv", payload))
            done = other.verify(root, pin, put("pace.lock", meta))
            self.assertEqual((done["estimates"], done["simultaneous"]), (168, 24))
            lines = payload.decode("ascii").splitlines()
            names = lines[0].split(",")
            changed = lines[1].split(",")
            changed[names.index("initial")] = "0.998"
            lines[1] = ",".join(changed)
            meta["table"] = put("pace.csv", ("\n".join(lines)+"\n").encode())
            with self.assertRaises(AssertionError):
                other.verify(root, pin, put("pace.lock", meta))

    def test_fingerprint_before_reading_aggregates(self):
        self.assertEqual(pace.digest((FOLDER/"PACE.md").read_bytes()), pace.PROTOCOL)
        with TemporaryDirectory() as tmp:
            path = Path(tmp).resolve()
            (path/"statistics.lock").write_bytes(b"invalid")
            with self.assertRaisesRegex(ValueError, "Changed statistics"):
                pace.analyze(path, "a"*64)
            with self.assertRaisesRegex(ValueError, "Invalid fingerprint"):
                pace.analyze(path, "invalid")


if __name__ == "__main__":
    main()
