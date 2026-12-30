"""Independent vetoes on toy bibliographic identities only."""

from types import SimpleNamespace as Obj
from unittest import TestCase
from unittest.mock import patch
import subprocess

import handoff_recheck as rev
from handoff_aliases import Works, FRAME, CITING
from transport import digest, pack


def tag(i, k="t"):
    return k + digest(str(i).encode())


class TestRecheck(TestCase):
    def setUp(self):
        graph = self.graph = Works()
        self.sources = [graph.add([tag(i)], FRAME | CITING) for i in (21, 22)]
        self.works = [graph.add([tag(i)]) for i in range(17)]
        self.plan = Obj(articles={0: {"date": "2022-01-01"}, 1: {"date": "2022-01-02"}})
        self.rows = Obj(
            graph=graph,
            components={0: "abc"},
            excluded={},
            shadowed=set(),
            papers={
                i: Obj(
                    authors={str(i)},
                    source=self.sources[i],
                    targets=self.works[:8] if i == 0 else self.works[8:],
                )
                for i in range(2)
            },
        )
        self.report = dict(
            membership=[{"group": 0, "papers": [[0, list(range(8))], [1, list(range(9))]]}],
            retained=dict(sources=2, targets=17, distinct_journals=1, authors=2),
            groups=None,
            ready=False,
            counts=[0, 1],
            assignment=digest(pack([])),
            donor_count=0,
        )
        self.checks = dict(
            direct={}, aliases={"source": {"components": 0}, "target": {"components": 2}}
        )

    def compute(self):
        return rev.selected(self.plan, {"previous"}, self.rows, self.report)

    def test_closed_even_when_links_clear(self):
        works, dates = self.compute()
        self.assertEqual(len(works), 19)
        self.assertFalse(rev.permitted(self.report, dates, self.checks))

    def test_alias_added_after_assignment(self):
        self.graph.add([tag(21), tag(28, "a")])
        self.graph.add([tag(28, "a"), tag(35, "d")])
        self.graph.add([tag(2), tag(32, "r")])
        members, _ = self.compute()
        lookup = rev.selected_tags(self.graph, members)
        marks = {"extra_dois": {tag(35, "d")[1:]}, "extra_ascii": {tag(28, "a")[1:]}}
        files = {
            "titles": [],
            "numbers": [bytes.fromhex(tag(32, "r")[1:])],
            "dois": [bytes.fromhex(tag(35, "d")[1:])],
        }
        summary = rev.match_works(lookup, members, marks, files)
        self.assertEqual(len(summary["source"]["fields"]), 3)
        self.assertEqual(summary["source"]["components"], 1)
        self.assertEqual(summary["target"]["fields"], {"numbers": 1})

    def test_alias_joins_sources(self):
        self.graph.add([tag(21), tag(22)])
        with self.assertRaises(ValueError):
            self.compute()

    def test_foreign_target(self):
        self.graph.add([tag(11)], FRAME)
        with self.assertRaises(ValueError):
            self.compute()

    def test_shared_author(self):
        self.rows.papers[1].authors.add("0")
        with self.assertRaises(ValueError):
            self.compute()

    def test_prior_author(self):
        self.rows.papers[0].authors.add("previous")
        with self.assertRaises(ValueError):
            self.compute()

    def test_calendar_not_string_order(self):
        self.plan.articles[1]["date"] = "20220101"
        _, dates = self.compute()
        self.assertEqual(dates, {"tied_or_inverted": 1})
        self.assertFalse(rev.permitted(dict(self.report, ready=True), dates, self.checks))

    def test_no_replacement_or_target_drift(self):
        _, dates = self.compute()
        r = dict(self.report, ready=True)
        self.assertTrue(rev.permitted(r, dates, self.checks))
        self.checks["aliases"]["source"]["components"] = 1
        self.assertFalse(rev.permitted(r, dates, self.checks))
        self.checks["aliases"]["source"]["components"] = 0
        self.checks["direct"] = {"dois": 1}
        self.assertFalse(rev.permitted(r, dates, self.checks))

    def test_fail_if_private_replay_unavailable(self):
        with (
            patch.object(rev, "public", return_value={}),
            patch.object(
                rev.subprocess, "run", side_effect=subprocess.CalledProcessError(1, "audit")
            ),
            self.assertRaises(subprocess.CalledProcessError),
        ):
            rev.guarded()

    def test_cannot_accept_mismatched_private_output(self):
        with (
            patch.object(rev, "public", return_value={}),
            patch.object(rev.subprocess, "run", return_value=Obj(stderr=b"", stdout=b"wrong\n")),
            self.assertRaises(ValueError),
        ):
            rev.guarded()

    def test_public_mutation_during_replay(self):
        with (
            patch.object(rev, "public", side_effect=[{}, {"x": 1}]),
            patch.object(
                rev.subprocess,
                "run",
                return_value=Obj(stderr=b"", stdout=digest(pack({})).encode()),
            ),
            self.assertRaises(ValueError),
        ):
            rev.guarded()

    def test_only_the_registered_offline_checker(self):
        with (
            patch.object(rev, "public", return_value={}),
            patch.object(
                rev.subprocess,
                "run",
                return_value=Obj(stderr=b"", stdout=digest(pack({})).encode()),
            ) as cmd,
        ):
            self.assertEqual(rev.guarded(), digest(pack({})))
            self.assertEqual(cmd.call_args.args[0][-1], "--check")
            self.assertIn("-E", cmd.call_args.args[0])
            self.assertTrue(cmd.call_args.kwargs["check"])
