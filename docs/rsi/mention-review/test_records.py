"""Counterexamples for identities, ambiguity and which outcomes may be observed."""
from __future__ import annotations

from dataclasses import replace
import gzip
from itertools import chain
import random
import unittest

from acquire import encoded
import mention_split as a
import linkage as graph
import records as r


def paper_words(tag):
    return ("Aa", "Aa", "Bc", "A", "Ab", "AB", "Cc"+tag)


def synthetic(number, period, last, external=True):
    words = paper_words(number)
    labels = [1, 1, 2, 3, 4, last, 7]
    title = "Mark "+number
    abstract = " ".join(words)
    left = len(title)+1
    rows, xml = [], []
    for i, (word, identity) in enumerate(zip(words, labels)):
        k = "T028" if i % 2 == 0 else "T116,T123"
        rows.append(f"{number}\t{left}\t{left+len(word)}\t{word}\t{k}\tC{identity:07}")
        xml.append(f'<annotation id="{i}"><infon key="type">Gene</infon>'
                   f'<infon key="identifier">{identity}</infon>'
                   f'<location offset="{left}" length="{len(word)}"/><text>{word}</text></annotation>')
        left += len(word)+1
    if external:
        text = "\n".join([number+"|t|"+title, number+"|a|"+abstract, *rows])+"\n\n"
        return next(r.listing(gzip.compress(text.encode()), {number: period}))
    body = (f"<document><id>{number}</id><passage><offset>0</offset><text>{title}</text></passage>"
            f"<passage><offset>{len(title)+1}</offset><text>{abstract}</text>"
            f"{''.join(xml)}</passage></document>")
    return r.xml_record(body.encode(), number, period)


def corpus(last=1):
    return [synthetic(str(100+i), part, last, external)
            for i, (part, external) in
            enumerate([("train", False)]*120+[("test", False)]*50+[("test", True)]*120)]


class Sources(unittest.TestCase):
    def test_parsers_agree_on_positions(self):
        a1, a2 = (synthetic("11", "test", 5, mode) for mode in (False, True))
        first, c = r.retained(a1)
        second, d = r.retained(a2)
        self.assertEqual(c, d)
        self.assertEqual([(x.name, x.start, x.end) for x in first],
                         [(x.name, x.start, x.end) for x in second])
        self.assertEqual(a.episode(first, a1.order, True), a.episode(second, a2.order, True))
        self.assertEqual(a.episode(first, a1.order, True)[0]["y"], [1, 0, 0, 0, 0])
        self.assertEqual(a1.aliases, a2.aliases)
        self.assertNotEqual(a1.ticket, a2.ticket)
        self.assertEqual(a1.order, a2.order)
        self.assertEqual(sum(v.protein_type for v in second[:6]), 3)

    def test_scope_and_ambiguity(self):
        m = synthetic("22", "dev", 2)
        abstract, rows = m.payload
        rows.append(rows[0])
        rows.append(rows[1][:-1]+"6")
        rows.append(rows[2].replace("T028", "T000"))
        rows.append(rows[3].rsplit("\t", 1)[0]+"\t-")
        left = int(rows[0].split("\t")[1])
        rows.append(f"22\t{left}\t{left+1}\tA\tT116\tC0000001")
        records, counts = r.retained(m)
        self.assertEqual(len(records), 6)
        subset = {k: counts[k] for k in ("unlinked", "overlap", "ambiguous", "collapsed", "scope")}
        self.assertEqual(list(subset.values()), [1, 1, 2, 1, 1])
        rows[0] = rows[0].replace("\tAa\t", "\tQa\t")
        with self.assertRaisesRegex(ValueError, "offsets"):
            r.retained(m)

    def test_nlm_omissions_and_failures(self):
        m = synthetic("33", "test", 2, False)
        p = m.payload[1].findall("annotation")
        p[0].find("infon").text = "out of scope"
        p[1].findall("infon")[1].text = "111;222"
        p[2].remove(p[2].find("location"))
        spans, c = r.retained(m)
        self.assertEqual((len(spans), c["scope"], c["unlinked"], c["discontinuous"]), (4, 1, 1, 1))
        p[3].find("location").set("length", "300")
        with self.assertRaisesRegex(ValueError, "offsets"):
            r.retained(m)
        with self.assertRaises(ValueError):
            r.xml_record(b'<!ENTITY fake "x">', "9", "test")
        with self.assertRaises(ValueError):
            list(r.listing(gzip.compress(b"11|t|x\n11|a|y\n\n"), {"13": "test"}))

    def test_identity_reads_no_flags(self):
        m = synthetic("28", "dev", 2)
        self.assertEqual(r.queries([m]), r.queries([replace(m, payload=None)]))
        self.assertEqual(r.title_keys("A; B"), r.title_keys("a b"))
        self.assertTrue(r.title_keys("A &amp; B") & r.title_keys("A B"))
        self.assertIn(r.med_key("25763772"), r.examples())
        self.assertNotIn(m.number+" ", str(r.queries([m])[0]))


class Components(unittest.TestCase):
    def test_chains_and_multiple_histories(self):
        p = synthetic("13", "test", 1)
        q = replace(synthetic("14", "dev", 2), title=p.title)
        t = synthetic("14", "train", 2, False)
        good = synthetic("15", "test", 1, False)
        blocked = synthetic(r.EXAMPLES[0], "test", 5)
        entries, _ = r.queries([p, q, t, good, blocked])
        inputs = {k: set() for k in graph.OLD}
        inputs["calendar"].add(r.med_key("13"))
        inputs["revision_transfer"].update(r.title_keys(t.title))
        record = graph.intersect(encoded(entries), inputs)
        skip, result = graph.screen(encoded(entries), record)
        self.assertEqual(set(entries)-set(skip), {good.ticket})
        self.assertEqual(result["groups"], 3)
        self.assertEqual(result["reasons"]["shared_old"], 3)
        self.assertEqual(result["matched_groups"]["public_examples"], 1)
        with self.assertRaises(ValueError):
            graph.screen(encoded({p.ticket: entries[p.ticket]}), record)
        inputs.pop("calendar")
        with self.assertRaises(ValueError):
            graph.intersect(encoded(entries), inputs)

    def test_graphs_agree_in_random_examples(self):
        randomizer = random.Random(392)
        for _ in range(80):
            keys = {n: randomizer.sample(range(130), randomizer.randrange(1, 4))
                    for n in range(50)}
            self.assertEqual(graph.union(keys), graph.traversal(keys))
            self.assertEqual(sorted(chain.from_iterable(graph.union(keys))), list(range(50)))


class Roles(unittest.TestCase):
    def test_last_outcome_does_not_change_the_evaluation_input(self):
        left = corpus()
        right = [m if m.period == "train" else synthetic(m.number, m.period, 8, m.corpus == r.MM)
                 for m in left]
        query, _ = r.queries(left)
        first = a.plan(left, query, {})
        second = a.plan(right, query, {})
        for run in (first, second):
            self.assertTrue(run[0]["admitted"])
            self.assertEqual(run[0]["targets"], {"nlm": 50, "med": 120})
            self.assertEqual(run[0]["fit"], [360, 240])
            for row in run[2]["med"].values():
                self.assertEqual(row["y"], [1, 0, 0, 0])
                self.assertEqual(set(row), {"x", "y", "split"})
        self.assertEqual(first[1:3], second[1:3])
        self.assertNotEqual(first[3], second[3])

    def test_excluded_cases_and_below_floor(self):
        items = corpus()
        index, _ = r.queries(items)
        rejected = {items[i].ticket: "old" for i in (0, 120, 170)}
        changed = [replace(p, payload=None) if p.ticket in rejected else p for p in items]
        plan, _, _, _ = a.plan(changed, index, rejected)
        self.assertFalse(plan["admitted"])
        self.assertEqual(plan["failures"], ["fitting", "NLM", "MedMentions"])
        with self.assertRaises(ValueError):
            a.plan(items[:-1], index, {})

    def test_rounding_and_covariates(self):
        self.assertEqual(a.scaled(-1, 2000), -1)
        self.assertEqual(r.normalize("Ａ-b ３"), "ab3")
        self.assertEqual(a.features("abc", ["abc"]),
                         [3, 1000, 1000, -1000, 1000, 1000, 1000, -1000, -1000])
        self.assertEqual(a.features("a", ["z", "z", "z"])[0:4], [1, 0, -1000, 0])
        self.assertEqual(a.features("ab", ["abc"])[2], 143)
        self.assertEqual(a.features("n", ["n"]*5)[0:4], [5, 1000, 1000, 1000])


if __name__ == "__main__":
    unittest.main()
