"""Cross-process identity check using invented digest keys."""
from unittest import TestCase
import json

import alias_bridge as bridge


class SeparateArchives(TestCase):
    def setUp(self):
        self.keys = {"a"*64: {"t"+"3"*64, "d"+"4"*64}, "0"*64: {"r"+"5"*64}}
        self.sets = {f"source_{i}": {"a"+"2"*64} for i in range(24)}
        self.sets["source_1"].add("d"+"4"*64)
        self.sets["source_4"].add("t"+"3"*64)

    def test_pass_only_matching_keys(self):
        query = bridge.indexing(self.keys)
        raw = bridge.project(bridge.decode(query, bridge.digest(query)), self.sets)
        tables, count = bridge.recover(self.keys, raw, bridge.digest(raw))
        self.assertEqual(count, 1)
        self.assertEqual(len(tables), 24)
        self.assertEqual(tables["source_1"], {"d"+"4"*64})
        self.assertEqual(tables["source_4"], {"t"+"3"*64})
        self.assertNotIn(("a"+"2"*64).encode(), raw)

    def test_bind_the_entire_query(self):
        raw = bridge.project(self.keys, self.sets)
        self.keys["b"*64] = {"d"+"7"*64}
        self.assertRaises(ValueError, bridge.recover, self.keys, raw, bridge.digest(raw))

    def test_bad_totals_duplicates_and_nonaliases(self):
        raw = bridge.project(self.keys, self.sets)
        changed = bridge.encode(dict(json.loads(raw), direct=2))
        self.assertRaises(ValueError, bridge.recover, self.keys, changed, bridge.digest(changed))
        self.assertRaises(ValueError, bridge.recover, self.keys, changed, bridge.digest(raw))
        wrong = bridge.encode({"a"*64: ["r"+"0"*64]*2})
        self.assertRaises(ValueError, bridge.decode, wrong, bridge.digest(wrong))
        self.keys["a"*64].add("unexpected text")
        self.assertRaises(ValueError, bridge.indexing, self.keys)

    def test_missing_inventory_stops_linkage(self):
        self.sets.pop("source_3")
        self.assertRaises(ValueError, bridge.project, self.keys, self.sets)
