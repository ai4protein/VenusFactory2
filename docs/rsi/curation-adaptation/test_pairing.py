"""Simulated IDs and unlabelled word positions for prospective sample testing."""
from collections import Counter
import unittest

import pairing as p


def item(v, venues, group="ProGene"):
    return dict(group=group, numbers=[str(v + 1)], venues=venues, people=[])


def sampled(rows):
    return {p.identity(r): list(range(80)) for r in rows}


def episode(h=0):
    return dict(venue=h, role="same", support=h * 2, target=h * 2 + 1)


class Positions(unittest.TestCase):
    def test_alphabetic_and_first(self):
        words = p.occurrences(["Sample SAMPLE 8 item-4 Other", "sampLE test_和"])
        self.assertEqual([w[-1] for w in words], ["Sample", "SAMPLE", "item", "Other", "sampLE", "test", "和"])
        self.assertEqual(p.distinct(words), [0, 2, 3, 5, 6])

    def test_nfkc(self):
        self.assertEqual(p.spelling("ＴＥＳＴ"), p.spelling("test"))

    def test_exact_unlabelled_sampling(self):
        words = p.occurrences([f"A{n}" for n in range(100)])
        one = p.positions("k", words)
        self.assertEqual(len(set(one)), 80)
        self.assertEqual(one, p.positions("k", p.occurrences([f"z{n}" for n in range(100)])))
        self.assertNotEqual(one, p.positions("j", words))

    def test_short_not_padded(self):
        words = p.occurrences(["one ONE two two 25"])
        self.assertEqual(sorted(p.positions("k", words)), [0, 2])


class Pairing(unittest.TestCase):
    def test_transitive(self):
        rows = [item(1, ["a"]), item(2, ["b", "c"]), item(3, ["c", "a"]), item(4, ["d"])]
        table = p.components(rows)
        self.assertEqual(table, p.components(rows[::-1]))
        self.assertEqual(len(set(table.values())), 2)
        self.assertEqual(table[p.identity(rows[0])], table[p.identity(rows[1])])

    def test_reserved_even_for_short_external(self):
        rows = [item(0, ["a"], "Genia"), item(1, ["b", "a"]), item(2, ["b"])]
        samples = sampled(rows)
        samples[p.identity(rows[0])] = [1]
        eps, flow = p.classify(rows, samples)
        self.assertEqual(eps, [])
        self.assertEqual(flow["Genia"]["short"], 1)
        self.assertEqual(flow["ProGene"]["reserved"], 2)

    def test_cap_and_odd(self):
        rows = [item(n, ["a"], "Genia") for n in range(23)]
        eps, flow = p.classify(rows, sampled(rows))
        self.assertEqual(len(eps), 8)
        self.assertEqual(flow["Genia"]["cap"], 6)
        self.assertEqual(flow["Genia"]["unpaired"], 1)
        self.assertEqual(len({x[t] for x in eps for t in ("support", "target")}), 16)
        self.assertTrue(all(x["role"] == "other" for x in eps))

    def test_stable(self):
        rows = [item(n, [str(n // 5)]) for n in range(220)]
        self.assertEqual(p.classify(rows, sampled(rows)), p.classify(rows[::-1], sampled(rows)))

    def test_balancing(self):
        roles = p.assign({n: 1 for n in range(120)})
        totals = Counter(roles.values())
        self.assertEqual(totals["same"], 60)
        self.assertTrue(all(totals[name] == 12 for name in p.LEARN))

    def test_degenerate(self):
        for n in (0, 9, True):
            self.assertRaises(ValueError, p.assign, {1: n})
        self.assertRaises(ValueError, p.classify, [item(0, ["a"])], {})
        self.assertRaises(ValueError, p.components, [item(1, [])])

    def test_duplicates(self):
        row = item(0, ["a"])
        self.assertRaises(ValueError, p.classify, [row, row], sampled([row]))
        self.assertRaises(ValueError, p.classify, [row], {p.identity(row): [1] * 80})


class Assessment(unittest.TestCase):
    def test_article_reuse(self):
        self.assertRaises(ValueError, p.audit, [episode(), dict(episode(1), support=1)],
                          {0: [], 1: [], 2: [], 3: []})

    def test_cross_journal(self):
        self.assertRaises(ValueError, p.audit, [episode(), dict(episode(1), role="wave3", venue=0)],
                          {0: [], 1: [], 2: [], 3: []})

    def test_author_hits(self):
        result = p.audit([episode(), dict(episode(1), role="fit")], {0: ["k"], 1: ["k"], 2: [], 3: ["k"]})
        self.assertEqual(result["same"]["within_pair_author_hit"], 1)
        self.assertEqual(result["same"]["hits_in_learning"], 1)
        self.assertEqual(result["fit"]["incomplete_author_keys"], 1)
        self.assertFalse(any(x["enough"] for x in result.values()))

    def test_minima(self):
        episodes = [dict(episode(k), venue=k // 2) for k in range(48)]
        people = {k: [] for k in range(96)}
        self.assertTrue(p.audit(episodes, people)["same"]["enough"])
        self.assertFalse(p.audit(episodes[:-1], people)["same"]["enough"])
        concentrated = [dict(e, venue=z // 3) for z, e in enumerate(episodes)]
        self.assertFalse(p.audit(concentrated, people)["same"]["enough"])


if __name__ == "__main__":
    unittest.main()
