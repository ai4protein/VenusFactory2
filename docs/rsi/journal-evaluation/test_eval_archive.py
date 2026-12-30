"""Small, fabricated deposits and sensitivity checks. Never run a writer."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import eval_archive as files
import eval_fixture as fx
import eval_examples
import eval_inputs as ei
import eval_isolation as cold
import eval_journal as main
import eval_rehearsal as sim
from transport import digest, pack


def synthetic_actions(scope):
    ev, menus, entries, ratings, truth = eval_examples.simulation(scope)
    out = {"menus.jsonl": files.payload("menus.jsonl", [menus[j] for j in ev.targets])}
    omits = []
    counts = {}
    for b in ei.BLOCKS:
        for title, source in (("choices", entries), ("ratings", ratings)):
            name = f"{title}_{b}.jsonl"
            rows = [dict(block=b, unit=j, arms=source[j]) for j in ev.targets]
            out[name] = files.payload(name, rows)
            if title == "choices" and scope == 5:
                for a in ei.ARMS:
                    counts[b, a] = cold.count_rows(rows, a)
        for a in ei.ARMS:
            omits.append(
                dict(
                    block=b,
                    arm=a,
                    drops={key: [[[], []]] * 4 for key in ("keep", "install", "restore")},
                )
            )
    out["omissions.json"] = files.payload("omissions.json", omits)
    report = cold.verify_authority(counts, scope, len(ev.targets))
    out["authority.json"] = files.payload("authority.json", report)
    return ev, out, truth


class ArchiveTests(unittest.TestCase):
    def test_write_once_then_compare(self):
        with TemporaryDirectory() as target:
            root = Path(target).resolve()
            file = root / "check.lock"
            marker = dict(valid=True, scope=5)
            key = files.receipt(file, marker)
            self.assertEqual(files.require_key(file, key), marker)
            self.assertEqual(files.receipt(file, marker, True), key)
            self.assertEqual(files.fixed([file], root), {file.name: key})
            for f in (
                lambda: files.receipt(file, marker),
                lambda: files.receipt(file, {"scope": 4}, True),
                lambda: files.require_key(file, "f" * 64),
                lambda: files.fixed([file, file], root),
            ):
                with self.assertRaises(ValueError):
                    f()
            self.assertEqual(file.read_bytes(), pack(marker))

    def test_single_line_table_and_partial_record(self):
        row = dict(block=0, unit=991, arms={"matched": 3})
        with TemporaryDirectory() as target:
            root = Path(target).resolve()
            one = root / "items.jsonl"
            data = files.payload(one.name, [row])
            self.assertEqual(files.deposit(one, data), digest(data))
            self.assertEqual(files.table(one), [row])
            invalid = root / "broken.jsonl"
            with invalid.open("xb") as stream:
                stream.write(data.rstrip())
            with self.assertRaises(ValueError):
                files.table(invalid)

    def test_reject_wrong_payloads(self):
        for name, obj in (
            ("a.jsonl", []),
            ("a.jsonl", {}),
            ("a.tmp", []),
            ("../q.json", {}),
            ("x.json", {"raw": "example"}),
            ("x.json", {"prompt": "not permitted"}),
            ("x.json", {"valid": float("nan")}),
        ):
            with self.assertRaises(ValueError):
                files.payload(name, obj)
        self.assertEqual(len(files.CHOICES), 19)
        self.assertEqual(len(files.MEASURES), 19)
        self.assertEqual(len(set(files.ALL_LATE)), len(files.ALL_LATE))

    def test_openings_follow_scope(self):
        self.assertEqual([x.stem for x in main.safe_support(4)], ["early", "teacher", "support"])
        self.assertEqual(
            [x.stem for x in main.safe_support(5)], ["early", "teacher", "support", "extra"]
        )
        for k in (True, 4.0, 3, 6):
            with self.assertRaises(ValueError):
                main.safe_support(k)

    def test_normalized_constants_and_repeated_program(self):
        for g in (4, 5):
            raw, writers = sim.draw(g)
            self.assertEqual(len(writers), 24)
            self.assertEqual(len(writers[0, "matched"].offers), g)
            self.assertEqual(
                set(cold.histories(raw["transfer"] + raw["successor"], g)), set(writers)
            )
            first = raw["transfer"][0]
            self.assertIs(type(first["proposal"]["algorithm"]["choose"][1][2][1]), int)
            first["proposal"]["algorithm"]["choose"][1][2][1] = 0.0
            with self.assertRaises(ValueError):
                ei.authors(raw, g)

    def test_small_ledger_both_scopes(self):
        for scope in (4, 5):
            ev, out, truth = synthetic_actions(scope)
            _, histories = sim.draw(scope, tiny=True)
            read = sim.reader(out)
            self.assertEqual(set(out), set(files.CHOICES))
            results = sim.results(scope, histories, truth, read, ev.targets, 48)
            self.assertEqual(set(results), set(files.MEASURES))
            estimates = json.loads(results["estimates.json"])
            self.assertEqual(estimates["estimable"], 57 if scope == 5 else 53)
            self.assertEqual(estimates["family"], 57)
            self.assertEqual(estimates["draws"], 48)
            self.assertEqual(len(results["points.jsonl"].splitlines()), 8 * 3)
            self.assertEqual(json.loads(results["exposure.json"]) is None, scope == 4)
            authority = read("authority.json")
            authority["components"] += 1
            out["authority.json"] = pack(authority)
            with self.assertRaises(ValueError):
                sim.results(scope, histories, truth, read, ev.targets, 48)

    def test_reject_contaminated_target_and_slot_order(self):
        ev, out, truth = synthetic_actions(4)
        _, histories = sim.draw(4, tiny=True)
        read = sim.reader(out)
        wrong = dict(truth)
        wrong[1] = wrong[ev.targets[0]]
        with self.assertRaises(ValueError):
            sim.results(4, histories, wrong, read, ev.targets, 10)
        rows = read("choices_0.jsonl")
        rows.reverse()
        out["choices_0.jsonl"] = files.payload("choices_0.jsonl", rows)
        with self.assertRaises(ValueError):
            sim.results(4, histories, truth, read, ev.targets, 10)

    def test_full_numerical_packet_and_hidden_truth(self):
        manifest, answers = fx.synthetic_full()
        withheld = answers.pop("test")
        estimate, packet = main.packet(manifest, answers, 5, [0] * 12)
        self.assertEqual(estimate, ei.decode(packet, packet["plan"], 5))
        self.assertEqual(len(packet["observations"]), 161)
        with self.assertRaises(ValueError):
            main.packet(manifest, dict(answers, test=withheld), 5, [0] * 12)

    def test_cold_replay_computes_hash_from_menus(self):
        ev = fx.make_evidence()
        _, histories = sim.draw(5, tiny=True)
        # One small check on the same stream operator used in the isolated process.
        name, table = next(sim.eval_paths.generate(ev, histories))
        self.assertEqual(name, "menus.jsonl")
        self.assertEqual(len(table), 3)
        self.assertEqual(pack(table), pack(sim.reader({name: files.payload(name, table)})(name)))
