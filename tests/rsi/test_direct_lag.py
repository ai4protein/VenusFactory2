from unittest import TestCase

from scripts.evidence_lab.direct_lag import lag, delivery


def example(g):
    old, new = dict(judge=[0,50,0]), dict(judge=[-2,50,0])
    events = [dict(action="reject") for _ in range(5)]
    events[g] = dict(action="accept", before=old, proposed=new, retained=new)
    if g < 4:
        events[g+1] = dict(before=new, action="accept", gains=[-1,4,-7])
    rows = [dict(generation=i+1, selection_error="false_reject" if i == g-1 else None,
                 action=a["action"]) for i,a in enumerate(events)]
    return events, rows


class LagTest(TestCase):
    def test_timely_harm(self):
        events, rows = example(2)
        case, = lag(events, rows)
        self.assertEqual(case["acting_generation"], 4)
        self.assertEqual(case["alternate"], "reject")
        self.assertEqual(case["status"], "disagreement")
        self.assertAlmostEqual(case["saving_pp"], -3/200)

    def test_delayed_beyond_last_round(self):
        events, rows = example(4)
        case, = lag(events, rows)
        self.assertEqual(case["status"], "installed_at_end")
        self.assertNotIn("saving_pp", case)
        events[4]["proposed"] = None
        self.assertEqual(lag(events, rows)[0]["status"], "delivery_failed")

    def test_refusal_and_missing_followup(self):
        events, rows = example(3)
        events[4]["action"] = rows[4]["action"] = "failed"
        self.assertEqual(lag(events, rows)[0]["status"], "next_failed")
        events[3]["action"] = rows[3]["action"] = "rollback"
        self.assertEqual(lag(events, rows)[0]["status"], "not_installed")

    def test_replay_checks(self):
        events, rows = example(2)
        events[3]["action"] = rows[3]["action"] = "rollback"
        with self.assertRaises(ValueError):
            lag(events, rows)

    def test_missing_usage_not_imputed(self):
        row = dict(error="timeout", input_tokens=None, output_tokens=None, total_tokens=None,
                   reconnections=2, https_retry=True, cached_input_tokens=None,
                   reasoning_output_tokens=None, actual_model=None, cost_usd=None)
        usage = delivery(dict(usage={"request":row}), ["request"])
        self.assertEqual(usage["tokens"]["total_tokens"], dict(known=0, missing=1))
        self.assertEqual(usage["status"], {"timeout":1})
