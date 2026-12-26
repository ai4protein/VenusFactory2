"""Synthetic journal splits, dense logistic reference and article-level scoring."""
from copy import deepcopy
from hashlib import sha256
from itertools import combinations
from math import exp, log
import unittest
from unittest.mock import patch

import numpy as np

import parents
import split


def article(key, journal):
    return dict(id=key, title="title"+key, doi=["doi"+key], journal=journal,
                words=8, topics=[["shared", 0], [journal, 1]])


def census(old, new, common=0, train=0):
    years = {2011: [], 2016: []}
    for year, total in ((2011, old), (2016, new)):
        for j in range(total+common):
            name = f"common{j}" if j < common else f"{year}-{j}"
            years[year].extend(article(f"{year}:{j}:{i}", name)
                               for i in range(49 if j == 0 else 25))
    years[2011].extend(article(f"training{i}", f"small{i//20}") for i in range(train))
    return years


class JournalSplit(unittest.TestCase):
    def test_shared_journals_single_assignment_and_remainders(self):
        years = census(72, 8, common=9, train=31)
        # Small in the earlier year but eligible later: cannot enter training.
        years[2011].append(article("early", "2016-9"))
        folds = split.allocation(years)
        report = split.signature(folds)
        self.assertEqual(report["dev"]["journals"], 60)
        self.assertEqual(report["train"]["n"], 31)
        journals = {k: {r["journal"] for r in rows} for k, rows in folds.items()}
        for a, b in combinations(journals.values(), 2):
            self.assertFalse(a & b)
        self.assertEqual(sum(map(len, journals.values())), 72+8+9+2)
        self.assertIn("2016-9", journals["test16"])
        self.assertNotIn("early", {r["id"] for v in folds.values() for r in v})
        shuffled = split.allocation({k: v[::-1] for k, v in years.items()})
        for name, year in (("dev", 2011), ("test11", 2011), ("test16", 2016)):
            self.assertEqual(folds[name], shuffled[name])
            for journal in journals[name]:
                source = [r["id"] for r in years[year] if r["journal"] == journal]
                ordered = sorted(source, key=lambda i: sha256(
                    ("vf-primary-publication|"+i).encode()).digest())
                observed = [r["id"] for r in folds[name] if r["journal"] == journal]
                self.assertEqual(observed, ordered[:len(source)//24*24])
        for name in ("test11", "test16"):
            self.assertEqual(report[name]["heading_overlap"], 1)
            self.assertEqual(report[name]["papers_unseen_protein"], report[name]["n"])

    def test_reject_publication_and_venue_overlap(self):
        folds = {k: [article(f"{k}-{i}", k) for i in range(24)]
                 for k in ("train", "dev", "test11", "test16")}
        for field in ("id", "title", "doi", "journal"):
            bad = deepcopy(folds)
            bad["test16"][0][field] = folds["train"][0][field]
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "overlap"):
                split.signature(bad)
        folds["dev"].pop()
        with self.assertRaisesRegex(ValueError, "journal block"):
            split.signature(folds)

    def test_small_splits_stop_before_outcome_routing(self):
        with self.assertRaisesRegex(ValueError, "too few development"):
            split.allocation(census(59, 40))
        # After 60 development journals, each assessment needs 40 venues.
        for old, new, train in ((99, 40, 2500), (100, 39, 2500), (100, 40, 2499)):
            with self.subTest(old=old, new=new, train=train), \
                    patch.object(split, "load_inputs", return_value=census(old, new, train=train)), \
                    patch.object(split.source, "save"), patch.object(split, "isolate") as route:
                with self.assertRaisesRegex(ValueError, "Insufficient"):
                    split.run(True)
                route.assert_not_called()


# Raw features paired with independently specified (coverage, stem, gram, stratum).
TERMS = [
    (["a", 1, 1, 1, 1, 3, 3, 1, 1], (1., 1., 1., 0)),
    (["b", 2, 0, 2, 1, 5, 2, 0, 0], (0., .5, .4, 1)),
    (["c", 1, 0, 0, 0, 0, 0, 0, 0], (0., 0., 0., 2)),
    (["d", 2, 1, 1, 0, 7, 3, 0, 0], (.5, 0., 3/7, 1)),
    (["e", 2, 1, 2, 1, 3, 0, 0, 1], (.5, .5, 0., 0)),
]


def examples(n, start=0):
    rows, labels, samples = [], [], []
    for i in range(n):
        j = i+start
        row = dict(journal="one" if i < 48 else "two", words=4+j%13, topics=[])
        headings, truth = [], []
        count = 2+j%4
        for t in range(count):
            raw, (c, s, g, stratum) = TERMS[(j+t) % len(TERMS)]
            key, words, *_, phrase, protein = raw
            row["topics"].append(raw[:])
            x = [1., log(count), log(5+j%13), log(words), c, s, g, c > 0, s > 0,
                 c == 1, phrase, protein, c*protein, c*log(count), g*g]
            y = (3*j + 2*t + t*t) % 11 < (8 if key == "a" else 4)
            truth.append([y, y and (j+t)%3 != 0])
            headings.append((key, x, stratum))
        rows.append(row)
        labels.append(truth)
        samples.append(headings)
    return rows, labels, samples


def dense_ridge(samples, labels, adjusted):
    """Solve the full dummy-variable system by IRLS, no block elimination."""
    vocabulary = sorted({k for article in samples for k, _, _ in article}) if adjusted else []
    x, w, y = [], [], []
    for article, outcomes in zip(samples, labels, strict=True):
        for (term, features, _), flags in zip(article, outcomes, strict=True):
            x.append(features+[term == h for h in vocabulary])
            w.append(1/len(article))
            y.append(float(flags[0]))
    design = np.asarray(x)
    penalty = np.eye(design.shape[1])[1:]  # intercept unpenalized
    beta = np.zeros(design.shape[1])
    for _ in range(100):
        logit = design @ beta
        p = 1/(1+np.exp(-logit))
        var = p*(1-p)
        weight = np.sqrt(w*var)
        response = logit + (y-p)/var
        fitted = np.linalg.lstsq(np.vstack((weight[:, None]*design, penalty)),
                                 np.r_[weight*response, np.zeros(len(penalty))], rcond=None)[0]
        if np.max(abs(fitted-beta)) < 1e-12:
            return fitted[:15], dict(zip(vocabulary, fitted[15:], strict=True))
        beta = fitted
    raise AssertionError("Dense reference failed to converge")


def reference(samples, labels, model, column):
    """Score one article at a time and average its headings before aggregation."""
    moments, losses = [], []
    for article, truth in zip(samples, labels, strict=True):
        cells, loss = np.zeros((3, 2)), 0.
        for (term, features, stratum), flags in zip(article, truth, strict=True):
            z = sum(a*b for a, b in zip(features, model["beta"], strict=True))
            z += model["offsets"].get(term, 0.)
            p = round(100000/(1+exp(-z)))/100000
            y = flags[column]
            cells[stratum, 0] += 2*(y-p)*p*(1-p)
            cells[stratum, 1] += p*p*(1-p)*(1-p)
            loss += (y-p)**2
        moments.append(cells/len(article))
        losses.append(loss/len(article))
    statistics, parent = [], []
    for block in range(0, len(samples), 24):
        cursor = block
        stats, scores = [], []
        for width in (6, 6, 2, 2, 2, 2, 2, 2):
            section = slice(cursor, cursor+width)
            stats.append(np.rint(sum(moments[section])*1e9/width).astype(int).tolist())
            if width == 2:
                scores.append(round(sum(losses[section])*1e9/width))
            cursor += width
        statistics.append(stats)
        parent.append(scores)
    return statistics, parent


class ProbabilityPanel(unittest.TestCase):
    def test_fit_matches_full_ridge_and_uses_training_only(self):
        rows, labels, samples = examples(83)
        with patch.object(parents, "inputs", return_value=labels) as inputs:
            models = parents.train({"train": rows, "dev": object(), "test11": object()})
        inputs.assert_called_once_with("train", rows)
        for name in ("adjusted", "title"):
            beta, offsets = dense_ridge(samples, labels, name == "adjusted")
            np.testing.assert_allclose(models[name]["beta"], beta, atol=5.1e-11, rtol=0)
            self.assertEqual(set(models[name]["offsets"]), set(offsets))
            for k, v in offsets.items():
                self.assertLessEqual(abs(models[name]["offsets"][k]-v), 5.1e-11)
            p = parents.predictions(models[name], np.zeros((1, 15)), ["unseen"])
            self.assertEqual(p.tolist(), [.5])

    def test_brier_and_all_eight_windows_against_scalar_reference(self):
        rows, labels, samples = examples(72, start=123)
        training = examples(83)
        with patch.object(parents, "inputs", return_value=training[1]):
            models = parents.train({"train": training[0]})
        for column in (0, 1):
            panel = parents.panel(rows, labels, models, column)
            self.assertEqual(panel["blocks"], [2, 1])
            for name, model in models.items():
                stats, losses = reference(samples, labels, model, column)
                self.assertEqual(np.shape(panel["statistics"][name]), (3, 8, 3, 2))
                self.assertEqual(np.shape(panel["parents"][name]), (3, 6))
                np.testing.assert_array_equal(panel["statistics"][name], stats)
                np.testing.assert_array_equal(panel["parents"][name], losses)

    def test_isolated_label_changes_only_its_half_period(self):
        rows, labels, _ = examples(24)
        models = {k: dict(beta=[.8]+[0.]*14, offsets={}) for k in ("title", "adjusted")}

        def evaluate(data):
            panel = parents.panel(rows, data, models, 0)
            return (np.asarray(panel["statistics"]["title"])[0],
                    np.asarray(panel["parents"]["title"])[0])

        before, score = evaluate(labels)
        for i in range(24):
            changed = deepcopy(labels)
            changed[i][0] = [not labels[i][0][0], False]
            after, other = evaluate(changed)
            phase = i//6 if i < 12 else 2+(i-12)//2
            self.assertEqual(np.flatnonzero(np.any(after != before, axis=(1, 2))).tolist(), [phase])
            self.assertEqual(np.flatnonzero(other != score).tolist(), [phase-2] if phase >= 2 else [])

    def test_broken_or_partial_journal_blocks(self):
        rows, labels, _ = examples(72)
        with self.assertRaisesRegex(ValueError, "mixed journal"):
            parents.panel(rows[:-1], labels[:-1], {}, 0)
        rows[0], rows[-1] = rows[-1], rows[0]
        with self.assertRaisesRegex(ValueError, "broken journal"):
            parents.panel(rows, labels, {}, 0)


if __name__ == "__main__":
    unittest.main()
