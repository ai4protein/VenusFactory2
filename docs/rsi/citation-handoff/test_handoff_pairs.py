from copy import deepcopy
from unittest import TestCase

import handoff_pairs as pairs
import handoff_assignment as check
from test_handoff_aliases import generate, assemble, tag, key


def solve(material):
    old, rows, schedule, blocks = material
    registered = assemble(old, rows, schedule, blocks)
    result = pairs.choose(schedule, registered, old.authors)
    spec = dict(
        plan=dict(groups=[[j, phase, slots] for j, (phase, slots) in schedule.groups.items()])
    )
    receipts = {i: dict(reason="saved", contexts=row["contexts"]) for i, row in blocks.items()}
    pairs.public(result, spec, receipts)
    return result, spec, receipts


class Pick(TestCase):
    def test_sizes_and_time(self):
        result, _, _ = solve(generate(stage=1))
        self.assertEqual(result["counts"], [0, 2])
        self.assertFalse(result["ready"])
        self.assertIsNone(result["groups"])
        self.assertEqual(result["retained"]["targets"], 34)
        for row in result["membership"]:
            left, right = row["papers"]
            self.assertEqual((len(left[1]), len(right[1])), (8, 9))
            self.assertGreater(left[0], right[0])
            self.assertEqual(len(set(right[1])), 9)

    def test_coauthor_and_global_owner(self):
        old, values, plan, data = generate(n=4)
        data[0]["authors"] = data[1]["authors"]
        data[2]["authors"] = data[4]["authors"]
        old.authors.update(data[6]["authors"])
        result, _, _ = solve((old, values, plan, data))
        flow = result["flow"][0]
        self.assertEqual(flow["papers"]["past_author"], 1)
        self.assertEqual(flow["papers"]["shared_author"], 1)
        self.assertEqual(flow["pairs"]["coauthor"], 1)
        self.assertEqual(result["counts"], [1, 0])

    def test_skips_prior_target(self):
        data = generate(n=1)
        data[0].markers = [{key("old target")}]
        data[3][0]["target_tags"][3].append("r" + key("old target"))
        result, _, _ = solve(data)
        self.assertNotIn(3, result["membership"][0]["papers"][1][1])

    def test_repeated_target_in_pair(self):
        material = generate(n=1)
        blocks = material[3]
        for i in range(10):
            blocks[0]["target_tags"][i].append(tag(12 + i))
        result, _, _ = solve(material)
        self.assertEqual(result["flow"][0]["pairs"]["few_late"], 1)

    def test_global_exclusive_targets_both_roles(self):
        material = generate(n=2)
        blocks = material[3]
        for i in range(10):
            blocks[3]["target_tags"][i].append(tag(i))
        result, _, _ = solve(material)
        self.assertEqual(result["counts"], [1, 0])
        self.assertEqual(result["flow"][0]["pairs"]["few_early"], 1)

    def test_equal_dates_do_not_count(self):
        material = generate(n=1)
        material[1][0]["date"] = material[1][1]["date"]
        result, _, _ = solve(material)
        self.assertEqual(result["flow"][0]["pairs"]["same_date"], 1)
        self.assertEqual(result["counts"], [0, 0])

    def test_admission_thresholds_and_unused(self):
        def prepare(m, n):
            return [dict(group=k, phase=int(k >= m)) for k in range(m + n)]

        self.assertIsNone(pairs.split(prepare(35, 200)))
        self.assertIsNone(pairs.split(prepare(100, 127)))
        groups = pairs.split(prepare(37, 128))
        self.assertEqual((len(groups["reserve"]), len(groups["target"])), (1, 104))
        expected = list(range(165))
        aligned = dict(enumerate(expected))
        links = pairs.donors(groups, aligned)
        self.assertEqual(len(links), 164)
        self.assertFalse(any(i == j for i, j in links))
        first, other = links[0]
        aligned[other] = aligned[first]
        with self.assertRaises(ValueError):
            pairs.donors(groups, aligned)

    def test_complete_synthetic_allocation(self):
        n = 166
        left = generate(n)
        for j in range(38, n):
            p, slots = left[2].groups[j]
            left[2].groups[j] = (1, slots)
            for i in slots:
                left[1][i]["date"] = "2022" + left[1][i]["date"][4:]
        result, _, _ = solve(left)
        self.assertTrue(result["ready"])
        self.assertEqual(result["counts"], [38, 128])
        self.assertEqual(result["donor_count"], 164)
        self.assertEqual(result["retained"]["sources"], 2 * n)

    def test_public_replay_corruption(self):
        result, spec, receipts = solve(generate(n=2))
        for value in (-1, True, 99):
            test = deepcopy(result)
            test["membership"][0]["papers"][1][1][0] = value
            with self.assertRaises(ValueError):
                pairs.public(test, spec, receipts)
        for field, value in [
            ("ready", True),
            ("counts", [3, 0]),
            ("groups", {}),
            ("donor_count", 1),
        ]:
            with self.assertRaises(ValueError):
                pairs.public(dict(result, **{field: value}), spec, receipts)

    def test_insufficient_tasks_block_writer_freeze(self):
        from unittest.mock import patch
        import transfer_author as auth

        report, _, _ = solve(generate(n=3))
        with (
            patch.object(check, "public", return_value=report),
            patch.object(auth, "not_exported"),
            patch.object(auth, "virgin"),
            patch.object(auth.writers, "prepare") as prepare,
            patch.object(auth.writers, "check_environment") as cli,
        ):
            with self.assertRaises(ValueError):
                auth.freeze()
            prepare.assert_not_called()
            cli.assert_not_called()

    def test_sealed_files_blocked(self):
        for folder in (check.projected.SEALS, check.projection.ANSWERS):
            with self.assertRaises(PermissionError):
                check.protected("open", (str(folder / "secret.json"), "rb"))
        with self.assertRaises(PermissionError):
            check.protected("socket.connect", ())
