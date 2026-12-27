"""Public audit invariants. No private inputs, outcomes or network needed."""
import json
from unittest import TestCase

import verdict as v


class Verdict(TestCase):
    def test_archived_failures(self):
        self.assertEqual(v.audit(),json.loads(v.raw("decision.json")))
        self.assertEqual(v.audit()["design"]["failures"],
                         ["independent_feedback_groups","joint_sensitivity"])
        self.assertEqual(v.audit()["design"]["missing_for_feedback"],42)

    def test_distinct_checks(self):
        def capacity(n):
            return {"capable":n,"train":2500,"eligible":n>=564}
        self.assertFalse(v.screen(capacity(563),True)["census_eligible"])
        self.assertEqual(v.screen(capacity(564),True)["missing_for_feedback"],144)
        self.assertEqual(v.screen(capacity(707),True)["failures"],["independent_feedback_groups"])
        self.assertEqual(v.screen(capacity(708),False)["failures"],["joint_sensitivity"])
        self.assertEqual(v.screen(capacity(708),True)["failures"],[])
        with self.assertRaisesRegex(ValueError,"inconsistent"):
            v.screen(dict(capacity(708),train=2499),True)

    def test_receipts_must_match(self):
        log = (v.raw("search.jsonl")+v.raw("retrieval.jsonl")).splitlines()
        for i in (1997,2002):
            with self.assertRaisesRegex(ValueError,"unrecovered"):
                v.check_log(b"\n".join(log[:i]))
            with self.assertRaisesRegex(ValueError,"retry"):
                v.check_log(b"\n".join(log[:i]+log[i+1:i+2]))
            with self.assertRaisesRegex(ValueError,"identity"):
                v.check_log(b"\n".join(log[:i+1]+log[i:i+1]))
