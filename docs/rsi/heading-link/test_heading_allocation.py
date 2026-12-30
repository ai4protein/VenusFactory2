"""Deterministic fabricated records for journal joins, exclusions and allocation only."""

from collections import defaultdict
import copy
import unittest

import heading_allocation as allocation
from heading_allocation import eligible, role, h
from identity import key
from transport import pack


def subjects(p, group, start, n=24, agent=None):
    return [
        eligible.Article(
            k, str(k + 1), 1998 + 2 * p + (k % 2), (agent if agent else "a" + str(k),), group
        )
        for k in range(start, start + n)
    ]


def identity(i, stamp):
    return [str(i), [], key(stamp), key(stamp + "a"), [], [key("series"), [], []], None]


def grid(n=200, m=128):
    options = {}
    for k in range(n + m):
        p = int(k >= n)
        label = key("journal/" + str(k))
        options[p, label] = subjects(p, label, 24 * k)
    selected, info = role.assign(options)
    metadata = role.audit(selected, info, {x: [] for x in selected})
    frame = dict(records=24 * (n + m), unambiguous=24 * (n + m), projected=24 * (n + m))
    flow = dict(
        frame=frame,
        ordered={"admitted": 24 * (n + m)},
        population=dict(eligible=[n, m], shared=0, counts=[24 * n, 24 * m]),
    )
    return dict(selected=metadata, allocation=info, flow=flow), options


class IdentityTests(unittest.TestCase):
    def test_duplicate_even_outside_period(self):
        m = eligible.Multiplicity()
        m.add(0, identity(1, "T"))
        m.scan(1, identity(2, "T"))
        self.assertEqual(m.taken, {0: {"ascii", "unicode"}})

    def test_each_occurrence_lost(self):
        m = eligible.Multiplicity()
        for i in range(4):
            m.add(i, identity(i, "T"))
        self.assertEqual(set(m.taken), set(range(4)))

    def test_crossing_metadata_alias(self):
        m = eligible.Multiplicity()
        r = identity(1, "A")
        r[4] = [[key("doi"), key("alias")]]
        m.add(9, r)
        r2 = identity(2, "B")
        r2[4] = [[key("other"), key("x")], *r[4]]
        m.scan(10, r2)
        self.assertEqual(m.taken, {9: {"doi"}})

    def test_only_distinct_touched_fields(self):
        m = eligible.Multiplicity()
        v = identity(1, "X")
        m.add(0, v)
        m.scan(0, v)
        m.scan(1, identity(2, "Y"))
        self.assertFalse(m.taken)

    def test_scope_recovery(self):
        graph = h.Journals()
        uid = key("scope")
        rows = [{"venue": s} for s in (uid, uid, "")]
        self.assertEqual(h.mark_index(rows, graph), 1)
        graph.add((uid, ["s"], ["title"]))
        graph.add((key("other"), ["s"], ["name"]))
        self.assertEqual(graph.labels[graph.label(key("other"))], {"earlier_scope"})

    def test_late_journal_bridge(self):
        graph = h.Journals()
        graph.add(("A", ["I"], []), ["published"])
        graph.add(("B", ["J"], ["N"]))
        graph.add((None, ["I"], ["N"]), ["new"])
        self.assertEqual(graph.label("A"), graph.label("B"))
        self.assertEqual(graph.labels[graph.label("A")], {"new", "published"})

    def test_full_overlap_bookkeeping(self):
        def item(i):
            return dict(i=str(i), c="", t=key(str(i)), ascii=None, d=None)

        views = {i: item(i) for i in range(6)}
        earlier = defaultdict(set, numbers={"1", "2"}, all_probes={key("3")})
        keep, flow = eligible.conflicts(views, earlier, {0: {"r"}, 1: {"a"}}, {2: {"doi"}}, {0, 4})
        self.assertEqual(keep, {5})
        self.assertEqual(
            flow["ordered"],
            dict(
                repeated=1,
                earlier_inventory=2,
                earlier_citations_or_pilot=1,
                earlier_author=1,
                admitted=1,
            ),
        )
        self.assertEqual(flow["linked_fields"], {"r": 1, "a": 1})
        self.assertEqual(flow["author_matches"], 2)

    def test_cross_namespace_lookup(self):
        r = dict(
            i="22", c="PMC333", t=key("abc"), ascii=None, d=key("doi"), canonical=key("title/abc")
        )
        for tag in [
            "r" + key("med/22"),
            "r" + key("title/abc"),
            "p" + key("pmc333"),
            "d" + key("doi"),
        ]:
            self.assertTrue(eligible.history_matches({0: r}, {h.compact(tag)}))

    def test_multi_doi_not_single(self):
        row = identity(1, "B")
        row[-1] = [1998, ["author"], [], [], key("alias")]
        row[4] = [["A", "B"], ["C", "D"]]
        with self.assertRaises(ValueError):
            eligible.scheduled(row)


class ScheduleTests(unittest.TestCase):
    def test_shared_component_never_double_counted(self):
        g = "shared"
        plan, stats = role.assign({(p, g): subjects(p, g, 24 * p) for p in (0, 1)})
        self.assertEqual(len(plan), 1)
        self.assertEqual(stats["counts"], [1, 0])
        self.assertEqual(stats["shared"], 1)

    def test_failed_attempt_does_not_reserve_authors(self):
        g = "shared"
        early = subjects(0, g, 0, agent="X")
        late = subjects(1, g, 40, 23) + subjects(1, g, 90, 1, agent="X")
        plan, stats = role.assign({(0, g): early, (1, g): late})
        self.assertEqual(stats["counts"], [0, 1])
        self.assertEqual(plan[g][0], 1)

    def test_shared_authors_stop_second_venue(self):
        left = subjects(0, "left", 0)
        right = subjects(1, "right", 100, 23) + subjects(1, "right", 200, 1, agent="a1")
        _, stats = role.assign({(0, "left"): left, (1, "right"): right})
        self.assertEqual(stats["counts"], [1, 0])
        self.assertEqual(stats["disposition"]["insufficient"], 1)

    def test_component_role_priority(self):
        self.assertEqual(role.preference([100, 64]), (0, 1))
        self.assertEqual(role.preference([180, 64]), (1, 0))
        self.assertEqual(role.preference([200, 150]), (1, 0))

    def test_no_allocation_below_either_minimum(self):
        for counts in [(199, 150), (200, 127), (0, 0)]:
            self.assertIsNone(role.group_sizes(counts))
        for counts in [(201, 130), (200, 321), (-1, 128)]:
            with self.assertRaises(ValueError):
                role.group_sizes(counts)

    def test_wave_separation(self):
        groups = role.group_sizes((200, 128))
        pairs = role.rotations(groups, 328)
        self.assertEqual(len(pairs), 308)
        self.assertEqual(len(groups["target"]), 104)
        self.assertEqual(groups["fifth"]["assess"], list(range(180, 200)))
        self.assertTrue(all(i != j for i, j in pairs))
        groups["support"][0][0] = groups["target"][0]
        with self.assertRaises(ValueError):
            role.rotations(groups, 328)

    def test_strict_reader(self):
        bound, options = grid()
        n = 24 * 328
        allocation.validate(bound, n)
        self.assertTrue(bound["selected"]["ready"])
        for field, wrong in (
            ("rotation", "x"),
            ("selected_articles", 7),
            ("signatures", 0),
            ("assignments", 1),
            ("counts", [127, 201]),
            ("ready", False),
            ("groups", None),
        ):
            row = copy.deepcopy(bound)
            row["selected"][field] = wrong
            with self.assertRaises(ValueError):
                allocation.validate(row, n)
        for wrong in (True, n, -1, bound["selected"]["positions"][0]["panels"][1][0]):
            row = copy.deepcopy(bound)
            row["selected"]["positions"][0]["panels"][0][0] = wrong
            with self.assertRaises(ValueError):
                allocation.validate(row, n)
        first = role.assign(options)
        second = role.assign({k: list(reversed(options[k])) for k in reversed(options)})
        self.assertEqual(first, second)
        self.assertEqual(pack(first[1]), pack(second[1]))

    def test_terminal_cap_and_proof(self):
        bound, _ = grid(204, 325)
        self.assertEqual(bound["selected"]["counts"], [200, 320])
        self.assertEqual(bound["allocation"]["disposition"]["unused"], 9)
        allocation.validate(bound, 24 * 529)

    def test_reject_bad_private_panel(self):
        options = {(0, "A"): subjects(0, "A", 0)}
        book, stats = role.assign(options)
        left, right = book["A"][1]
        left[0] = right[1]
        with self.assertRaises(ValueError):
            role.audit(book, stats, {"A": []})
