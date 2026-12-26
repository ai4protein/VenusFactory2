"""Verify the link between decision mistakes, feedback and later opportunities."""
from unittest import TestCase

from scripts.evidence_lab import operator_history as history


def experiment():
    histories, usage = {}, {}
    for path in range(1,13):
        rows = histories[str(path)] = []
        for i,(act,abc) in enumerate([
            ("initialize",[100,0,1]), ("reject",[-10,100,50]),
            ("accept",[100,-80,-70]), ("rollback",[10,-20,25]),
            ("failed",[0,0,0])
        ], start=1):
            slot=f"g{i}-p{path}"
            error="timeout" if act=="failed" else None
            usage[slot]=dict(error=error,seconds=1.3,total_tokens=None if error else 7)
            base=rows[-1]["retained"] if rows else 0
            rows.append(dict(slot=slot,action=act,before=base,proposal=None if error else i,
                             retained=i if act in ("initialize","accept") else base,
                             savings=abc,error=error))
    return dict(usage=usage,histories=histories)


class Opportunities(TestCase):
    def test_regret_accounts_for_exposure(self):
        record=history.audit(experiment())
        self.assertEqual(record["after_error"],dict(
            changed_before_later_delivery=12,unchanged=12,failed=12))
        self.assertEqual(record["delivery"]["known"]["total_tokens"],336)
        self.assertEqual(record["delivery"]["missing"]["total_tokens"],12)
        self.assertEqual(record["delivery"]["errors"],{"timeout":12})
        self.assertEqual(len(record["events"]),36)
        for event in record["events"]:
            delta={"false_reject":150,"false_accept":150,"false_rollback":25}[event["error"]]
            self.assertAlmostEqual(event["regret_pp"],delta/921600)
        self.assertEqual(record["generations"][3]["counts"]["post_initial_parent"],12)

    def test_no_decisive_change(self):
        for action in ("initialize","failed","accept","rollback","reject"):
            self.assertIsNone(history.classify(action,0))
        self.assertIsNone(history.classify("initialize",-1))
        self.assertIsNone(history.classify("rollback",-1))

    def test_missing_or_misaligned(self):
        record=experiment()
        record["usage"]["g2-p1"]["error"]="timeout"
        with self.assertRaises(ValueError):
            history.audit(record)
        record["usage"].pop("g2-p1")
        with self.assertRaises(ValueError):
            history.audit(record)
