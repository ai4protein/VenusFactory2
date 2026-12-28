"""Synthetic checks for the independent corpus audit. No archive access."""

from copy import deepcopy
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import unittest


_spec = spec_from_file_location("_local_verify", Path(__file__).with_name("verify_corpus.py"))
audit = module_from_spec(_spec)
_spec.loader.exec_module(audit)


def _example():
    sizes = dict(a_train=2280, a_dev=4000, a_test=6000, i_pos=3536, i_neg=1959, i_test=677)
    positive = dict(a_train=1140, a_dev=682, a_test=910, i_test=338)
    ids = {name: [str(100000 * j + i) for i in range(n)]
           for j, (name, n) in enumerate(sizes.items(), 1)}
    sources, labels = {}, {}
    for name, pids in ids.items():
        if name in positive:
            labels[name] = {pid: int(i < positive[name]) for i, pid in enumerate(pids)}
            alphabet = "NP" if name == "i_test" else "01"
            sources["l" + name] = "\n".join(
                f"{pid} {alphabet[labels[name][pid]]}" for pid in reversed(pids))
        rows = []
        for i, pid in enumerate(pids):
            title, abstract, journal = "t" + pid, "a" + pid, pid
            if name == "a_train":
                if i < 1140:
                    title += " mark MARK"
                else:
                    abstract += " MARK"
                if i < 5:
                    title += " five"
                if i < 4:
                    title += " four"
            if name == "i_pos":
                abstract += " mark"
            if name == "i_neg":
                title += " mark"
            if name == "a_dev" and i < 900:
                journal = "D" + str(i // 36)
            if name == "a_test":
                if i < 300:
                    journal = "D" + str(i // 12)
                elif i < 768:
                    journal = "H" + str((i - 300) // 12)
                elif i < 805:
                    journal = "extra"
            if name[0] == "a":
                rows.append(f"{pid}\tunused\t {journal} \tunused\t{title}\t{abstract}")
            else:
                rows.append(f"<ENTRY>\n<PMID>{pid}</PMID><TITLE>{title}</TITLE>\n"
                            f"<ABSTRACT>{abstract}</ABSTRACT></ENTRY>")
        sources[name] = "\n".join(rows)

    def ordered(tag, items):
        return sorted(items, key=lambda x: sha256((tag + "|" + x).encode()).hexdigest())

    ranked = ordered("break", ["D" + str(i) for i in range(25)])
    selected = ordered("wave", ranked[:24])

    def panels(journals, source):
        groups = []
        for journal in ordered("wave", journals):
            papers = ordered("paper", journals[journal])
            groups.append([[[250, 250, 250, labels[source][pid]] for pid in papers[k:k+12]]
                           for k in range(0, len(papers) - 11, 12) if k < 36])
        return groups

    def take(name, start, length):
        return ids[name][start:start+length]

    dev = panels({j: take("a_dev", int(j[1:])*36, 36) for j in selected}, "a_dev")
    observed = [dev[i:i+6] for i in (0, 6, 12, 18)]
    test = {"H" + str(i): take("a_test", 300 + i*12, 12) for i in range(39)}
    test[ranked[-1]] = take("a_test", int(ranked[-1][1:])*12, 12)
    test["extra"] = take("a_test", 768, 37)
    ias = ordered("paper", ids["i_test"])
    held = dict(act=panels(test, "a_test"),
                ias=[[[[250, 250, 250, labels["i_test"][pid]] for pid in ias[k:k+12]]]
                     for k in range(0, 672, 12)])
    hashes = {}
    for key, blocks in held.items():
        raw = [[[[250] * 3 for _ in range(12)] for _ in block] for block in blocks]
        hashes[key] = sha256(json.dumps(raw, separators=(",", ":")).encode()).hexdigest()
    flow = dict(exclusions={k: dict(total=n, kept=n, excluded={}) for k, n in sizes.items()},
                census=dict(development=24, act=41, ias=56, act_episodes=43,
                            ias_episodes=56, capacity=True),
                forecasts=hashes, dimensions=[3, 3, 2], source="a" * 64)
    return sources, flow, observed, held


class TestCorpus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = _example()

    def test_blind_and_revealed(self):
        sources, flow, observed, held = self.inputs
        self.assertTrue(audit.check(sources, flow, observed, held))
        blind = {k: v for k, v in sources.items() if k not in ("la_test", "li_test")}
        self.assertTrue(audit.check(blind, flow, observed, {}))
        altered = deepcopy(flow)
        altered["forecasts"]["act"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "blind forecasts"):
            audit.check(blind, altered, observed, {})

    def test_label_and_order(self):
        sources, flow, observed, held = self.inputs
        wrong = deepcopy(held)
        wrong["ias"][0][0][0][-1] ^= 1
        with self.assertRaisesRegex(ValueError, "ias projections"):
            audit.check(sources, flow, observed, wrong)
        bad = deepcopy(observed)
        bad[0][0][0][0][0] += 1
        with self.assertRaisesRegex(ValueError, "development projections"):
            audit.check(sources, flow, bad, held)
        bad = dict(sources, li_test=sources["li_test"].replace(" P", " 1", 1))
        with self.assertRaises(ValueError):
            audit.check(bad, flow, observed, held)

    def test_all_duplicates_and_first_reason(self):
        doc = audit._Doc
        cases = {
            "a": [doc("1", "", "A   B", "one"), doc("2", "", "two", "X"),
                  doc("3", "", "c", "Y"), doc("4", "", "Z", "   ")],
            "b": [doc("1", "", "other", "new"), doc("5", "", "a-b", "x!"),
                  doc("6", "", "six", "Y!"), doc("7", "", "X", "a b")],
        }
        clean, flow = audit._filter({k: {d.pid: d for d in v} for k, v in cases.items()})
        self.assertFalse(clean["a"])
        self.assertEqual([v.pid for v in clean["b"]], ["7"])
        self.assertEqual(flow["a"]["excluded"], {"id": 1, "abstract": 2, "empty": 1})
        self.assertEqual(flow["b"]["excluded"], {"id": 1, "title": 1, "abstract": 1})

    def test_field_separation_and_sign(self):
        doc = audit._Doc
        pos = [doc(str(i), "", "mark MARK", "") for i in range(9)]
        neg = [doc(str(i+9), "", "", "mark") for i in range(9)]
        labels = {d.pid: int(d in pos) for d in pos + neg}
        sets = dict(a_train=pos + neg, i_pos=neg, i_neg=pos)
        pooled, proposal, old = audit._models(sets, labels)
        self.assertEqual(proposal, {"Tmark": 2, "Amark": -2})
        self.assertEqual(old, {"Tmark": -2, "Amark": 2})
        self.assertEqual(pooled, {"Tmark": 0, "Amark": 0})
        self.assertEqual(audit._probability(proposal, ["Tmark"]), 711)
        self.assertEqual(audit._probability(old, ["Tmark"]), 43)
        self.assertEqual(audit._probability(old, ["Tmark", "Amark"]), 250)
        # Four included terms with total weight 4 have the same offset as
        # one term of weight 2. Matched zero weights still count.
        weights = dict(a=2, b=2, c=0, d=0)
        self.assertEqual(audit._probability(weights, list("abcde")), 711)


if __name__ == "__main__":
    unittest.main()
