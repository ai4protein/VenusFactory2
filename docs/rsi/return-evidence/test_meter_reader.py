"""Public-only counter checks using abstract numerical charges, including missing costs."""
from copy import deepcopy
import unittest

from archive_client import sha, pack
import meter_reader as reader


def tally(n):
    amounts = dict(input_tokens=100, output_tokens=25, cached_input_tokens=20, reasoning_output_tokens=15,
                   total_tokens=125, seconds=2.5, reconnects=1)
    items = {k: n * v for k, v in amounts.items()}
    items["cost_usd"] = None
    unknown = {k: (n if k == "cost_usd" else 0) for k in items}
    return dict(n=n, measured=items, totals=items.copy(), missing=unknown, exits={"0": n},
                versions={"codex-cli 0.0.0": n}, sources={"summed": n}, errors={},
                response_status={"invalid_expression": n}, confirmed_effort=0, confirmed_model=0)


def update(plan, data, seal):
    key = sha(pack(plan))
    seal["plan"] = key
    for j in range(36):
        a, b = data["events"][2*j:2*j + 2]
        a["plan"] = b["plan"] = key
        b["responses"] = [sha(pack(r)) for r in data["responses"][3*j:3*j + 3]]
    seal["records"] = sha(pack(data))
    seal["ledger"] = sha(b"".join(map(pack, data["events"])))


def artificial(phase):
    runtime = dict(requested=reader.design.MODEL, effort=reader.design.EFFORT,
                   executable="1" * 64, cli="codex-cli 0.0.0")
    order, events, responses, evidence = [], [], [], {}
    for j, group in enumerate(reader.design.schedule(phase)):
        cases = []
        for case in group:
            request = sha(pack(["text", case]))
            cases.append([case, request])
            responses.append(dict(case=case, request=request, receipt=sha(pack(case)), status="invalid_expression",
                                  rule=None, issues=[], version=runtime["cli"], requested=runtime["requested"],
                                  effort=runtime["effort"], confirmed_model=False, confirmed_effort=False, seconds=2.5,
                                  usage=dict(input_tokens=100, output_tokens=25, total_tokens=125,
                                             cached_input_tokens=20, reasoning_output_tokens=15),
                                  source="summed", cost_usd=None, reconnects=1, input_bytes=320, response_chars=600,
                                  pending=None, exit_code=0, interruption=None))
            evidence[case] = dict(shown=sha(pack(case)), locations=[[p, 1, 1] for p in range(6)],
                                  counts=dict(missed=6, harmful_install=0, harmful_return=0, other=0))
        order.append(cases)
        info = dict(index=j, utc=f"2001-01-01T00:{j:02}:00+00:00", executable=runtime["executable"])
        events.extend([dict(info, event="reserved", cases=cases), dict(info, event="terminal", started=sorted(group))])
    plan = dict(phase=phase, order=order, evidence=evidence, shortest=320, longest=320, unique=108)
    usage = dict(phase=phase, arms={k: tally(12) for k in reader.design.ARMS}, aggregate=tally(108))
    data = dict(phase=phase, responses=responses, events=events, accounting=usage)
    seal = dict(phase=phase, arguments="2" * 64)
    update(plan, data, seal)
    return phase, plan, data, seal, runtime, "2" * 64


class Registration(unittest.TestCase):
    def test_every_counter(self):
        for phase in reader.design.STAGES:
            outcome = reader.verify(*artificial(phase))
            self.assertEqual(outcome["total"]["total_tokens"], 13500)
            self.assertEqual(outcome["classes"], {"invalid_expression": 108})
            self.assertEqual(outcome["unknown"]["cost_usd"], 108)
            self.assertIsNone(outcome["total"]["cost_usd"])

    def test_digests_are_not_enough(self):
        original = artificial("one")
        for j in range(12):
            trial = deepcopy(original)
            plan, data, seal = trial[1:4]
            first, second = data["responses"][:2]
            if j == 0:
                data["events"][-1]["index"] = 36
            elif j == 1:
                data["events"][3]["utc"] = data["events"][0]["utc"]
            elif j == 2:
                data["events"][5]["started"] = []
            elif j == 3:
                data["accounting"]["aggregate"]["measured"]["total_tokens"] += 1
            elif j == 4:
                data["accounting"]["arms"]["shared"]["n"] += 1
            elif j == 5:
                first["usage"]["input_tokens"] += 10
            elif j == 6:
                first["version"] = "unexpected"
            elif j == 7:
                first["receipt"] = second["receipt"]
            elif j == 8:
                plan["order"].reverse()
            elif j == 9:
                first["prompt"] = "private"
            elif j == 10:
                plan["unique"] = 107
            else:
                plan["evidence"][first["case"]]["counts"]["other"] = 6
            update(plan, data, seal)
            with self.subTest(j=j), self.assertRaises(ValueError):
                reader.verify(*trial)


if __name__ == "__main__":
    unittest.main()
