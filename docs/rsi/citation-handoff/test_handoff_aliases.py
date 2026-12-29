"""Constructed identities only. Include bridges on discarded and late records."""

from unittest import TestCase

import handoff_aliases as alias
from history_guard import History
from handoff_slots import Schedule
from identity import key
from handoff_projection import source_tags


def row(i, journal, year=2019, day=1, venue=None, hidden=False):
    return dict(
        i=str(i),
        c=f"PMC{i}",
        t=key(f"title {i}"),
        ascii=key(f"ascii {i}"),
        d=key(f"doi {i}"),
        serials=[journal],
        venue=key(venue or journal),
        date=f"{year}-01-{day:02}",
        withheld=hidden,
    )


def tag(i):
    return "t" + key(f"cited {i}")


def generate(n=2, stage=0, initial=100):
    sequences, values, blocks = {}, [], {}
    for j in range(n):
        first = 2 * j
        sequences[j] = (stage, [first, first + 1])
        for i in (first, first + 1):
            value = row(initial + i, f"serial{j}", year=2022 if stage else 2020, day=2 - i % 2)
            values.append(value)
            refs = [[tag(i * 12 + v)] for v in range(12)]
            blocks[i] = dict(
                source_tags=sorted(source_tags(value)),
                authors=[key(f"person {i}")],
                issn=value["serials"][:],
                contexts=10,
                publisher=key(f"publisher {i % 3}"),
                target_tags=refs[:10],
                reference_tags=refs,
            )
    prior = History([row(1, "first")], {"1": {"scheduled"}}, set(), [], {})
    return prior, values, Schedule(dict(enumerate(values)), sequences), blocks


def assemble(old, rows, plan, blocks):
    return alias.register(old, rows[:], plan, blocks, reader=lambda i, e: e)


class Aliases(TestCase):
    def test_late_bridge_flags_follow_component(self):
        graph = alias.Works()
        u = graph.add([tag(5), tag(10)], alias.OLD)
        v = graph.add([tag(2)], alias.CITING)
        w = graph.add([tag(22), tag(1)], alias.FRAME)
        first = graph.add([tag(0)])
        self.assertEqual(graph.flags(first), 0)
        graph.add([tag(1), tag(5)])
        graph.add([tag(2), tag(22)])
        self.assertEqual(len({graph.root(v), graph.root(w), graph.root(u)}), 1)
        self.assertEqual(graph.flags(v), 7)
        self.assertEqual(graph.stats()["components"], 2)

    def test_references_in_one_article_remain_separate(self):
        obj = assemble(*generate())
        self.assertEqual(len({obj.graph.root(v) for v in obj.papers[0].targets}), 10)
        self.assertTrue(all(obj.graph.flags(v) == 0 for v in obj.papers[0].targets))
        self.assertFalse(obj.shadowed or obj.excluded)

    def test_joined_journals_quarantine_every_member(self):
        prior, rows, roster, blocks = generate()
        blocks[2]["issn"].append("serial0")
        blocks[2]["contexts"] = 3
        blocks[2]["target_tags"] = blocks[2]["target_tags"][:3]
        result = assemble(prior, rows, roster, blocks)
        self.assertEqual(result.excluded, {0: ["joined"], 1: ["joined"]})

    def test_rejected_record_can_bridge_into_history(self):
        old, rows, roster, blocks = generate()
        rows.append(row(900, "first", venue="serial0", hidden=True))
        old.roles["1"] = {"pilot"}
        result = assemble(old, rows, roster, blocks)
        self.assertEqual(result.excluded, {0: ["pilot"]})

    def test_old_target_recovered_through_later_reference(self):
        old, rows, roster, blocks = generate()
        old.markers = [{key("med/999")}]
        blocks[3]["reference_tags"][-1] = [tag(0), "r" + key("med/999")]
        result = assemble(old, rows, roster, blocks)
        graph = result.graph
        self.assertEqual(graph.flags(result.papers[0].targets[0]), alias.OLD)
        self.assertEqual(result.tables["origins"]["context_linked_to_history"], 1)

    def test_source_collision_closes_all_aliases(self):
        old, rows, roster, blocks = generate()
        blocks[3]["reference_tags"][-1] = ["t" + rows[0]["t"], "d" + rows[1]["d"]]
        old.markers = [{key("past")}]
        blocks[2]["source_tags"].append("r" + key("past"))
        result = assemble(old, rows, roster, blocks)
        self.assertEqual(result.shadowed, {0, 1, 2})
        self.assertEqual(
            result.conflicts,
            dict(multiple_metadata_rows=2, multiple_projected_sources=2, historical_target=1),
        )

    def test_new_source_linked_to_second_unscheduled_record(self):
        old, rows, roster, blocks = generate()
        extra = row(999, "other", hidden=True)
        rows.append(extra)
        blocks[0]["source_tags"].append("d" + extra["d"])
        obj = assemble(old, rows, roster, blocks)
        self.assertEqual(obj.shadowed, {0})
        self.assertEqual(obj.conflicts, {"multiple_metadata_rows": 1})

    def test_target_also_in_frame(self):
        old, rows, roster, blocks = generate()
        rows.append(row(999, "discarded", hidden=True))
        blocks[1]["target_tags"][1].append("r" + key("med/999"))
        obj = assemble(old, rows, roster, blocks)
        self.assertEqual(obj.graph.flags(obj.papers[1].targets[1]), alias.FRAME)

    def test_missing_metadata_and_missing_design_are_distinct(self):
        old, rows, roster, blocks = generate()
        blocks[1] = None
        obj = assemble(old, rows, roster, blocks)
        self.assertEqual(obj.tables["origins"]["missing_projection"], 1)
        with self.assertRaises(ValueError):
            assemble(old, rows[1:], roster, blocks)

    def test_missing_source_alias_is_fatal(self):
        old, rows, roster, blocks = generate()
        blocks[2]["source_tags"] = [tag(24)]
        with self.assertRaises(ValueError):
            assemble(old, rows, roster, blocks)
