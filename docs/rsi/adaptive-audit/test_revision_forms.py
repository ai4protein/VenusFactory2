import copy
import unittest

import revision_forms as f


def rule(**changes):
    return f.policy.Rule.parse({**f.policy.START, **changes})


def example():
    rows, series = [], []
    for block in range(12):
        for arm in f.ARMS:
            items = [rule().export(), rule(probe="2u").export(), None,
                     rule(probe="4u 7").export(), rule().export()]
            for n, value in enumerate(items, 1):
                if n == 1 and arm != "matched":
                    continue
                label = "shared" if n == 1 else arm
                rows.append(dict(case=f"audit22-{block:02d}-{label}-{n}", rule=value,
                                 status="valid" if value else "failed_delivery"))
            series.append(dict(block=block, arm=arm, offers=items))
    return rows, series


class Forms(unittest.TestCase):
    def test_positive_scale_does_not_reverse_ranking(self):
        self.assertEqual(f.describe([rule(rank="1a")], rule(rank="2a"), "rank")["kind"], "same_order")
        self.assertEqual(f.describe([rule(rank="1a")], rule(rank="-2a"), "rank")["kind"], "reweighted")

    def test_acquisition_constant(self):
        self.assertEqual(f.describe([rule(probe="0")], rule(probe="-5"), "probe")["kind"], "same_order")
        self.assertEqual(f.describe([rule(select="1g")], rule(select="4g 2"), "select")["kind"],
                         "same_order")

    def test_credit_does_not_cancel_scale(self):
        self.assertEqual(f.describe([rule(update="1g")], rule(update="2g"), "update")["kind"],
                         "reweighted")

    def test_common_action_multiplier_only(self):
        before = rule(install="1g", restore="2g")
        common = rule(install="3g", restore="6g")
        partial = rule(install="3g", restore="2g")
        self.assertEqual(f.describe([before], common, "action")["kind"], "same_order")
        self.assertEqual(f.describe([before], partial, "action")["kind"], "reweighted")

    def test_action_intercept_and_side(self):
        before = rule(install="1g", restore="2g")
        after = rule(install="1g 1", restore="2g 1")
        self.assertEqual(f.describe([before], after, "action")["new_terms"], 2)
        after = rule(install="1g", restore="2g 1f")
        self.assertEqual(f.describe([before], after, "action")["new_inputs"], 1)

    def test_new_interactions_count_once(self):
        change = f.describe([rule(rank="1a")], rule(rank="1ba 4aa 2b"), "rank")
        self.assertEqual((change["kind"], change["new_terms"], change["interactions"],
                          change["squares"], change["new_inputs"]), ("new_term", 3, 1, 1, 1))

    def test_terms_previously_present(self):
        change = f.describe([rule(rank="1a"), rule(rank="1b")], rule(rank="3a"), "rank")
        self.assertEqual(change["kind"], "rearranged")
        self.assertTrue(change["returns"])
        self.assertEqual(change["new_terms"], 0)

    def test_one_row_per_opportunity(self):
        result = f.summarize(*example())
        self.assertEqual(len(result["submissions"]), 156)
        m = result["totals"]["matched"]
        self.assertEqual((m["valid"], m["attempts"]), (36, 48))
        self.assertEqual(m["counts"]["probe"]["kinds"]["same_order"], 12)
        self.assertEqual(result["totals"]["shared"]["counts"]["rank"]["kinds"], {"unchanged": 12})
        self.assertEqual(m["counts"]["probe"]["returns"], 12)

    def test_inconsistent_archive(self):
        rows, series = example()
        for change in ("first", "status", "copy", "missing"):
            with self.subTest(change=change):
                a, b = copy.deepcopy(rows), copy.deepcopy(series)
                if change == "first":
                    b[1]["offers"][0] = None
                if change == "status":
                    a[0]["status"] = "invalid_expression"
                if change == "copy":
                    a[-1] = a[0]
                if change == "missing":
                    b.pop()
                with self.assertRaises(ValueError):
                    f.summarize(a, b)


if __name__ == "__main__":
    unittest.main()
