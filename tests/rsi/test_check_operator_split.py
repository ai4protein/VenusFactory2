"""Synthetic publication rosters. No source archives, external data or calls."""
from hashlib import sha256
from itertools import chain
import json
from unittest import TestCase
from unittest.mock import patch

from scripts.evidence_lab import check_operator_split as check


def fingerprint(value):
    raw = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
    return sha256(raw+b"\n").hexdigest()


def corpus(sizes=(180, 181, 182, 183, 184, 185)):
    sources = ["MOUSE", "HUMAN", "YEAST", "ARATH", "DROME", "CAEEL"]
    train, groups, origins, source_meta = [], [], {}, {}
    cursor = 1
    assignment = []
    for name, n in zip(sources, sizes, strict=True):
        keys = [str(i) for i in range(cursor, cursor+n)]
        cursor += n
        origins.update(dict.fromkeys(keys, name))
        ordered = sorted(keys, key=lambda pid: sha256(f"vf-biblio-v1|{name}|{pid}".encode()).digest())
        count = n*15//100
        train.extend(ordered[:count])
        batches, rem = divmod(n-count, 150)
        for j in range(batches):
            groups.append(ordered[count+150*j:count+150*(j+1)])
            assignment.append(name)
        source_meta[name] = dict(eligible=n, training=count, groups=batches, remainder=rem,
                                 assignment_sha256=fingerprint(ordered))
    titles = {key: "échantillon "+key for key in origins}
    labels = {key: set() if int(key) % 3 else {"IPI", "EXP"} for key in origins}
    meta = dict(eligible=len(origins), training=len(train), groups=len(groups),
                codes=["EXP", "IDA", "IPI", "IMP", "IGI"], group_size=150, pool_size=25,
                group_sources=assignment, sources=source_meta, train_sha256=fingerprint(train),
                groups_sha256=fingerprint(groups), titles_sha256=fingerprint(titles),
                labels_sha256=fingerprint({k: sorted(v) for k, v in labels.items()}))
    return meta, train, groups, titles, labels, origins


class ScaleTests(TestCase):
    def test_protocol_size_and_per_source_floor(self):
        inputs = corpus((9000, 9001, 9002, 8999, 8988, 8960))
        meta, training, groups, titles, labels, source_of = inputs
        result = check.verify(*inputs)
        # 8,999 records still leave 7,650 after flooring the training count.
        self.assertEqual(result["groups"], 4*51+2*50)
        self.assertEqual(result["training"], 1350*3+1349+1348+1344)
        self.assertEqual(result["evaluated"], 304*150)
        self.assertEqual(result["remainder"], len(titles)-len(training)-304*150)
        self.assertEqual(result["verified_sources"], 6)
        self.assertEqual(result["metadata_sha256"], fingerprint(meta))
        self.assertEqual(result, check.verify(meta, training, groups, titles, labels,
                                              dict(reversed(source_of.items()))))

    def test_small_inventory_rejected(self):
        with self.assertRaisesRegex(ValueError, "Incomplete split"):
            check.verify(*corpus())


@patch.object(check, "MIN_GROUPS", 1)
class IntegrityTests(TestCase):
    def setUp(self):
        self.inputs = corpus()
        self.meta, self.train, self.groups, self.titles, self.labels, self.origins = self.inputs
        self.unused = next(iter(set(self.titles)-set(self.train)-set(chain.from_iterable(self.groups))))

    def test_mutated_training_order_even_with_matching_hash(self):
        self.train[0], self.train[1] = self.train[1], self.train[0]
        self.meta["train_sha256"] = fingerprint(self.train)
        with self.assertRaisesRegex(ValueError, "Training order"):
            check.verify(*self.inputs)

    def test_swapped_source_groups_even_with_matching_hash(self):
        self.groups[0], self.groups[1] = self.groups[1], self.groups[0]
        self.meta["groups_sha256"] = fingerprint(self.groups)
        with self.assertRaisesRegex(ValueError, "evaluation membership"):
            check.verify(*self.inputs)

    def test_remainder_is_in_both_metadata_projections(self):
        self.labels[self.unused].add("IMP")
        with self.assertRaisesRegex(ValueError, "labels_sha256"):
            check.verify(*self.inputs)
        self.labels[self.unused].remove("IMP")
        self.titles[self.unused] = "modified"
        with self.assertRaisesRegex(ValueError, "titles_sha256"):
            check.verify(*self.inputs)

    def test_invalid_source_and_roster(self):
        name = self.origins.pop(self.unused)
        with self.assertRaisesRegex(ValueError, "Different source"):
            check.verify(*self.inputs)
        self.origins[self.unused] = "Unknown"
        with self.assertRaisesRegex(ValueError, "Invalid source"):
            check.verify(*self.inputs)
        self.origins[self.unused] = name
        self.labels[self.unused] = {"miscellaneous"}
        with self.assertRaisesRegex(ValueError, "Invalid evidence"):
            check.verify(*self.inputs)

    def test_bad_title_even_in_unused_subset(self):
        self.titles[self.unused] = self.titles[self.train[0]]
        with self.assertRaisesRegex(ValueError, "duplicate"):
            check.verify(*self.inputs)

    def test_all_fields_and_source_counts_are_checked(self):
        for key, replacement in (("pool_size", 25.0), ("group_sources", list(reversed(self.meta["group_sources"]))),
                                 ("codes", list(reversed(self.meta["codes"]))), ("groups_sha256", "0"*64)):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, key):
                check.verify({**self.meta, key: replacement}, *self.inputs[1:])
        self.meta["sources"]["MOUSE"]["remainder"] += 1
        with self.assertRaisesRegex(ValueError, "sources"):
            check.verify(*self.inputs)
