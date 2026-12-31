"""The two clients cannot be interchanged on the public record."""
import copy
import unittest

from history_book import total, w
from test_verify_usage import fixture
import verify_clients as v


def fake():
    rows, events = fixture()[:2]
    six, config = v.earlier()
    for r in rows[:6]:
        if r["case"] in six["excluded"]:
            r.update(issues=["unexpected_tool"], rule=None, status="failed_delivery")
        else:
            r.update(issues=[], rule=w.p.INITIAL.export(), status="valid", exit_code=0, response_chars=22)
    six["charged"] = [{k: y for k, y in r.items() if k != "rule"} for r in rows[:6]]
    six["usage"] = total(rows[:6])
    six["projection"] = v.digest(v.encode(rows[:6]))
    six["ledger"] = v.digest(b"".join(map(v.encode, events[:4])))
    initial = v.digest(v.encode(config["arguments"]))
    receipt = dict(phase=v.SIX, prefix=six["ledger"], ledger=v.digest(b"".join(map(v.encode, events))),
                   records=v.digest(v.encode(rows)), original=total(rows[:6]), restricted=total(rows[6:]),
                   per_slot=[None if r["receipt"] is None else initial if n < 6 else six["client_hash"]
                             for n, r in enumerate(rows)], new_rejections=[])
    return rows, events, receipt, six, config


class Clients(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = fake()

    def test_labels(self):
        self.assertEqual(v.confirm(*self.inputs), 0)
        self.assertEqual(self.inputs[2]["per_slot"].count(None), 1)
        self.assertEqual(v.earlier()[0]["usage"]["totals"]["total_tokens"], 179609)

    def test_changes(self):
        for n in range(6):
            rows, events, seal, phase, client = copy.deepcopy(self.inputs)
            if n == 0:
                seal["per_slot"][6] = seal["per_slot"][0]
            elif n == 1:
                events[3]["utc"] = events[0]["utc"]
            elif n == 2:
                phase["excluded"].pop()
            elif n == 3:
                seal["restricted"]["measured"]["total_tokens"] = 0
            elif n == 4:
                seal["new_rejections"] = [[rows[7]["case"], ["unexpected"]]]
            else:
                rows[1]["status"] = "failed_delivery"
            with self.assertRaises(ValueError):
                v.confirm(rows, events, seal, phase, client)


if __name__ == "__main__":
    unittest.main()
