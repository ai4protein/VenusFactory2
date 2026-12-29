"""Exercise actual PI transitions with an inert book index and deterministic writers."""
import asyncio
import json
from contextlib import ExitStack
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from langgraph.graph import END

from agent import session_store
from agent.graph import routing
from agent.graph.research import report, search, sub_report


class TestBudgetDelivery(TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.reads = []
        self.prompts = []
        self.fail_writer = None
        self.config = {
            "configurable": {"chains": {
                "research_search_runner": self.read,
                "pi_sub_report": "section",
                "pi_final_report": "summary",
            }}
        }
        for target, name, value in (
            (search, "_run_section_search", self.forbid_global),
            (sub_report, "_stream_chain", self.write),
            (report, "_stream_chain", self.write),
            (sub_report, "_parse_sub_report_short_title", lambda text, fallback_title: (fallback_title, text)),
        ):
            self.stack.enter_context(patch.object(target, name, value))

    def forbid_global(self, *args):
        self.fail("Unexpected global search")

    async def read(self, query):
        self.reads.append(query)
        title = f"Book {query}"
        if query == "offline":
            return [], [("query_index", {}, {"status": "error"})]
        if query == "empty":
            return [], [("query_index", {}, {"results": [], "count": 0})]
        return [title], [("query_index", {}, {"results": [{"title": title}]})]

    async def write(self, which, args, **kwargs):
        self.prompts.append((which, args.get("search_results", args.get("sub_reports"))))
        if which == self.fail_writer:
            raise RuntimeError("fixture writer unavailable")
        # The material delivered to the reader must survive a writer ignoring notices.
        return "Draft"

    def state(self, *groups, limit, language="en", **extra):
        self.stack.enter_context(patch.object(search, "AGENT_CHAT_MAX_TOOL_CALLS", limit))
        log = []
        context = SimpleNamespace(tool_history=log, add_tool_call=lambda *args, **kw: log.append(args[1]))
        return {
            "research_idx": 0, "search_idx": 0, "history": [],
            "research_sections": [
                {"section_name": f"Part {i}", "focus": "Book index", "search_queries": list(queries)}
                for i, queries in enumerate(groups, 1)
            ],
            "protein_context": context, "ui_lang": language, "pi_suggest_steps": "Review",
            "messages": [SimpleNamespace(content="Catalogue")],
            **extra,
        }

    def apply(self, state, node):
        state.update(asyncio.run(node(state, self.config)))

    def finish(self, state):
        for _ in range(12):
            self.apply(state, search.research_search_start_node)
            self.apply(state, search.research_search_node)
            target = routing.should_continue_research(state)
            if target == "research_search_start_node":
                self.assertNotEqual(state["status"], "research_steps_done", "exhausted search was requeued")
                continue
            if target == "research_sub_report_start_node":
                self.apply(state, sub_report.research_sub_report_start_node)
                self.apply(state, sub_report.research_sub_report_node)
                if state["status"] == "waiting_for_sub_report_review":
                    return
                continue
            self.assertEqual(target, "research_report_start_node")
            self.apply(state, report.research_report_start_node)
            self.apply(state, report.research_report_node)
            self.assertEqual(state["status"], "researched")
            self.assertEqual(state["history"][-1]["content"], state["pi_report"])
            return
        self.fail("Search cursor did not terminate")

    def test_exhausted_before_first_query_emits_notice_without_writer(self):
        state = self.state(["A"], ["B"], limit=0)
        self.finish(state)
        self.assertEqual((self.reads, self.prompts), ([], []))
        self.assertIn("before 2 sections", state["pi_report"])
        self.assertFalse(state.get("research_sub_reports"))

    def test_unlimited_history_keeps_ordinary_section_boundaries(self):
        state = self.state(["A", "B"], ["C"], limit=float("inf"))
        state["protein_context"].tool_history.extend(["earlier"] * 32)
        self.finish(state)
        self.assertEqual(self.reads, ["A", "B", "C"])
        self.assertEqual(len(state["research_sub_reports"]), 2)
        self.assertIn("[2] Book B", self.prompts[-1][1])
        self.assertIn("[1] Book C", self.prompts[-1][1])
        self.assertNotIn("tool-call limit", self.prompts[-1][1])
        self.assertEqual(state["pi_report"], "Draft")

    def test_exactly_full_last_query_needs_no_warning(self):
        state = self.state(["A"], ["B"], limit=4)
        self.finish(state)
        self.assertEqual(self.reads, ["A", "B"])
        self.assertEqual(len(state["research_sub_reports"]), 2)
        self.assertIn("[1] Book B", self.prompts[-1][1])
        self.assertNotIn("tool-call limit", self.prompts[-1][1])
        self.assertEqual(state["pi_report"], "Draft")

    def test_untouched_sections_are_not_sub_reports(self):
        state = self.state(["A"], ["B"], ["C"], limit=2, language="zh")
        self.finish(state)
        self.assertEqual(self.reads, ["A"])
        self.assertEqual(len(state["research_sub_reports"]), 1)
        self.assertIn("余下 2 个小节未开始检索", self.prompts[-1][1])
        self.assertIn("余下 2 个小节未开始检索", state["pi_report"])

    def test_middle_section_keeps_citations_and_unstarted_count(self):
        state = self.state(["A"], ["B", "C", "D"], ["E"], limit=4)
        self.finish(state)
        self.assertEqual(self.reads, ["A", "B"])
        self.assertEqual(len(state["research_sub_reports"]), 2)
        self.assertIn("[1] Book B", state["research_sub_reports"][1])
        self.assertIn("2 pending searches", self.prompts[-1][1])
        self.assertIn("before 1 section", state["pi_report"])
        self.assertNotIn("Book C", self.prompts[-1][1])

    def test_last_partial_section_survives_ignored_prompt(self):
        state = self.state(["A"], ["B", "C"], limit=4)
        self.finish(state)
        self.assertEqual(self.reads, ["A", "B"])
        self.assertIn("1 pending search", self.prompts[-1][1])
        self.assertIn("1 pending search", state["research_sub_reports"][-1])
        self.assertIn("[1] Book B", self.prompts[-1][1])
        self.assertNotIn("could be searched", self.prompts[-1][1])

    def test_partial_miss_does_not_become_definitive(self):
        state = self.state(["empty", "B"], limit=2)
        self.finish(state)
        self.assertIn("1 pending search", self.prompts[-1][1])
        self.assertNotIn("No search results", self.prompts[-1][1])

    def test_failure_and_budget_are_both_visible(self):
        state = self.state(["offline", "B"], limit=2)
        self.finish(state)
        self.assertIn("unavailable", self.prompts[-1][1])
        self.assertIn("1 pending search", self.prompts[-1][1])

    def test_writer_failure_keeps_partial_evidence(self):
        self.fail_writer = "section"
        state = self.state(["A", "B"], limit=2)
        self.finish(state)
        self.assertIn("[1] Book A", self.prompts[-1][1])
        self.assertIn("1 pending search", self.prompts[-1][1])

    def test_resume_old_state_without_coverage(self):
        state = self.state(["A"], ["B", "C"], limit=0, research_idx=1, search_idx=1,
                           current_search_results=["Old book"], research_sub_reports=["Approved text"])
        self.finish(state)
        self.assertEqual(self.reads, [])
        self.assertEqual(state["research_sub_reports"][0], "Approved text")
        self.assertIn("[1] Old book", self.prompts[-1][1])
        self.assertIn("1 pending search", self.prompts[-1][1])

    def test_resume_after_review_does_not_repeat_prior_work(self):
        state = self.state(["A", "B"], ["C"], limit=2, review_sub_reports=True)
        self.finish(state)
        self.assertEqual(state["status"], "waiting_for_sub_report_review")
        preserved = list(state["research_sub_reports"])
        stored = {k: v for k, v in state.items() if k not in ("protein_context", "messages")}
        state = {
            **json.loads(json.dumps(session_store.persistable_state(stored))),
            "protein_context": state["protein_context"], "messages": state["messages"],
        }
        state["waiting_for"] = "sub_report_continue"
        self.apply(state, routing.router_node)
        self.assertEqual(routing._route_from_router(state), "research_search_start_node")
        self.finish(state)
        self.assertEqual(self.reads, ["A"])
        self.assertEqual(state["research_sub_reports"], preserved)
        self.assertIn("1 pending search", self.prompts[-1][1])
        self.assertIn("before 1 section", state["pi_report"])

    def test_user_skip_is_not_a_budget_failure(self):
        state = self.state(["A"], ["B"], limit=4, waiting_for="sub_report_skip", research_idx=1,
                           research_sub_reports=["Approved text"])
        self.apply(state, routing.router_node)
        self.assertEqual(routing._route_from_router(state), "research_report_start_node")
        self.apply(state, report.research_report_node)
        self.assertEqual(self.prompts[-1], ("summary", "Approved text"))
        self.assertEqual(state["pi_report"], "Draft")

    def test_first_query_start_announced_before_limit(self):
        state = self.state(["A"], limit=1)
        self.apply(state, search.research_search_start_node)
        self.assertEqual(state["history"][-1]["phase"], "research_search")
        state["protein_context"].tool_history.append("prior")
        self.apply(state, search.research_search_node)
        self.assertEqual(routing.should_continue_research(state), "research_report_start_node")
        self.assertEqual(state["history"], [])
        self.assertEqual(self.reads, [])

    def test_recovered_evidence_without_cursor_is_not_discarded(self):
        state = self.state(["A"], limit=0, current_search_results=["Provided edition"])
        self.finish(state)
        self.assertEqual(self.reads, [])
        self.assertIn("[1] Provided edition", self.prompts[-1][1])

    def test_summary_failure_keeps_unsearched_notice(self):
        self.fail_writer = "summary"
        state = self.state(["A"], ["B"], limit=2)
        self.finish(state)
        self.assertIn("before 1 section", state["pi_report"])
        self.assertIn("[1] Book A", state["pi_report"])

    def test_terminal_errors_take_precedence(self):
        state = self.state(["A"], limit=0, status="research_steps_done", error="fixture")
        self.assertEqual(routing.should_continue_research(state), END)
