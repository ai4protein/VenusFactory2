"""In-memory integration tests for the four-wave writer and its replay."""
from copy import deepcopy
import json
from pathlib import Path
from random import Random
from unittest import TestCase
from unittest.mock import patch

import writer
import brief
import frame
from independent import independent


ARMS = ("paired", "permuted", "unaided")
HOLD = dict(offer="c", restore=0)
RETURN = dict(offer="c", restore=1)
MEMORY = dict(offer="x", restore=["sub", "rate", 0.5])
DEFAULT = dict(offer="c", restore="d")


def train(g):
    # Two x strata, both possible signs, and both kinds of support errors.
    cycle = [[0, 3, 3, 0], [0, 3, 0, 3], [3, 0, 0, 3], [3, 0, 3, 0]]
    return [cycle[(j+g) % 4].copy() for j in range(36)]


def release(g, kind):
    if kind == "train":
        return train(g)
    if kind != "approval":
        raise AssertionError("Unexpected release")
    # Returning to r is better in odd waves. Holding b wins in even waves.
    return [[0, 3, 3, 0 if g % 2 else 3] for _ in range(24)]


def payload(program, data):
    """Rebuild the entire displayed panel with an independent interpreter."""
    def cost(p, z):
        return sum((120*int(i < z) - p)**2 for i in range(3))

    def summary(action, z):
        return [action["b"], int(action["restore"]), cost(action["b"], z)-cost(action["r"], z)]

    result = []
    for i in (0, 12, 24):
        support, targets = data[i:i+6], data[i+6:i+12]
        actions = [independent(program, support, targets, mode) for mode in ("recent", "own")]
        examples = [[row, summary(a, row[3]), summary(b, row[3])]
                    for row, a, b in zip(targets, *actions, strict=True)]
        result.append([support, examples])
    return result


def permuted(g, line):
    rows = train(g)
    rng = Random(260520 + 10*g + line)
    for x in range(4):
        members = [row for row in rows if row[0] == x]
        outcomes = [row[3] for row in members]
        rng.shuffle(outcomes)
        for row, z in zip(members, outcomes, strict=True):
            row[3] = z
    return rows


class WriterTests(TestCase):
    def exercise(self, failures=None, memory=False):
        failures = failures or {}
        events, receipts, reads, bodies = [], [], [], {}
        waves = [[f"start-{i}" for i in range(3)]]
        waves += [[f"round-{g}-{i}-{ARMS[(i+g-1+turn)%3]}" for i in range(3)]
                  for g in range(1, 5) for turn in range(3)]

        def fetch(g, kind):
            self.assertEqual((g, kind), (1+len(reads)//2, ("train", "approval")[len(reads)%2]))
            if kind == "approval":
                self.assertEqual(len(receipts), 3+9*g)
                self.assertEqual((events[-1]["event"], events[-1]["wave"]), ("offers", g))
            else:
                self.assertEqual(len(receipts), 3+9*(g-1))
                self.assertEqual(events[-1]["event"], "initial" if g == 1 else "votes")
            reads.append((g, kind))
            return release(g, kind)

        def send(jobs):
            self.assertEqual([j[0] for j in jobs], waves[len(receipts)//3])
            batch = []
            for name, body, fields, decode in jobs:
                self.assertNotIn(name, bodies)
                self.assertEqual(fields, ("program", "hypothesis", "falsifier"))
                bodies[name] = body
                initial = name.startswith("start-")
                if not initial:
                    self.assertEqual(reads[-1], (int(name.split("-")[1]), "train"))
                rule = (MEMORY if memory else HOLD) if initial else RETURN
                status = failures.get(name, "valid")
                text = "{}" if status == "invalid_expression" else json.dumps(rule)
                reply = dict(program=text, hypothesis="Lower loss.", falsifier="Higher loss.")
                raw = dict(raw=json.dumps(reply), problems=[],
                           error="timeout" if status == "failed_delivery" else None)
                parsed, outcome = writer.adapter.decode(raw, fields, decode)
                self.assertEqual(outcome, status)
                batch.append(dict(case=name, request=writer.sha(body.encode()), rule=parsed,
                                  status=outcome, requested="gpt-6.3-astra", effort="ultra"))
            receipts.extend(batch)
            return batch

        def record(event, **data):
            events.append(dict(event=event, **data))

        with patch.object(writer.adapter, "runtime", side_effect=AssertionError("No transport")), \
                patch.object(writer.adapter, "wave", side_effect=AssertionError("No requests")):
            paths = writer.run(fetch, send, record)
            self.assertEqual(writer.reconstruct(release, receipts, events), paths)
        self.assertEqual(len(paths), 9)
        self.assertEqual(len(reads), 8)
        self.assertEqual(len(receipts), 39)
        self.assertEqual(len(bodies), 39)
        self.assertEqual([e["event"] for e in events],
                         ["initial"] + ["train", "offers", "approval", "votes"]*4)
        paths = {(p["line"], p["arm"]): p for p in paths}
        self.assertEqual(set(paths), {(i, a) for i in range(3) for a in ARMS})
        self.assertTrue(all(len(p["updates"]) == 4 for p in paths.values()))
        return paths, receipts, events, bodies

    def test_four_rounds_and_actual_parent_switches(self):
        paths, _, _, bodies = self.exercise()
        self.assertEqual(len({bodies[f"start-{i}"] for i in range(3)}), 1)
        for (line, arm), path in paths.items():
            self.assertEqual(path["start"], HOLD)
            updates = path["updates"]
            self.assertEqual([d["choice"] for d in updates], ["adopt", "return"]*2)
            self.assertEqual([d["depth"] for d in updates], [2, 1]*2)
            self.assertEqual([d["active"] for d in updates], [RETURN, HOLD]*2)
            for g, parent in enumerate([HOLD, RETURN]*2, 1):
                expected = "Revise this approved parent: " + frame.pack(parent).decode()
                self.assertTrue(bodies[f"round-{g}-{line}-{arm}"].startswith(brief.TASK+expected))

    def test_delivery_failures_keep_slots_and_prevent_automatic_return(self):
        failures = {"start-1": "failed_delivery", "round-2-0-paired": "invalid_expression",
                    "round-2-2-unaided": "failed_delivery"}
        paths, receipts, events, bodies = self.exercise(failures)
        self.assertEqual(events[0]["valid"], [True, False, True])
        self.assertEqual({v["case"]: v["status"] for v in receipts if v["status"] != "valid"},
                         failures)
        for arm in ARMS:
            path = paths[1, arm]
            self.assertEqual(path["start"], DEFAULT)
            self.assertEqual(path["updates"][0]["choice"], "adopt")
            self.assertIn(frame.pack(DEFAULT).decode(), bodies[f"round-1-1-{arm}"])
        for key in ((0, "paired"), (2, "unaided")):
            updates = paths[key]["updates"]
            failed = updates[1]
            self.assertIsNone(failed["submitted"])
            self.assertLess(failed["totals"]["return"], failed["totals"]["hold"])
            self.assertEqual((failed["choice"], failed["active"], failed["depth"]),
                             ("failed", RETURN, 2))
            self.assertEqual([u["choice"] for u in updates[2:]], ["hold", "return"])

    def test_exact_prompt_payloads_and_no_intact_feedback_in_other_arms(self):
        paths, _, _, bodies = self.exercise(memory=True)
        header = ("Three development groups follow. Each is [six support rows,six target records]. "
                  "Row=[X,Y,T,Z]. Each target record=[row,recent,own]. Both decisions of the parent "
                  "are [120*b,return_bit,43200*g]. These reflect the shown counts. Learn a rule for "
                  "new journals.\n")
        changed_votes = 0
        for (line, arm), path in paths.items():
            parent = path["start"]
            for g, update in enumerate(path["updates"], 1):
                body = bodies[f"round-{g}-{line}-{arm}"]
                prefix = brief.TASK+"Revise this approved parent: "+frame.pack(parent).decode()
                if arm == "unaided":
                    self.assertEqual(body, prefix+"No numerical examples are supplied.")
                else:
                    rows = train(g) if arm == "paired" else permuted(g, line)
                    expected = payload(parent, rows)
                    self.assertEqual(body, prefix+header+json.dumps(expected, separators=(",", ":")))
                    if arm == "permuted":
                        intact = payload(parent, train(g))
                        self.assertNotEqual(expected, intact)
                        for (_, shown), (_, original) in zip(expected, intact, strict=True):
                            for after, before in zip(shown, original, strict=True):
                                changed_votes += sum(after[j][1] != before[j][1] for j in (1, 2))
                parent = update["active"]
        self.assertGreater(changed_votes, 0)

    def test_replay_detects_tampering_and_missing_or_extra_slots(self):
        _, receipts, events, _ = self.exercise()
        altered = deepcopy(receipts)
        altered[3]["request"] = "0"*64
        reordered = deepcopy(events)
        reordered[2], reordered[3] = reordered[3], reordered[2]
        for ledger, stream in ((altered, events), (receipts, reordered),
                               (receipts[:-1], events), (receipts+receipts[:1], events)):
            with self.assertRaises(ValueError):
                writer.reconstruct(release, ledger, stream)

        def wrong(g, kind):
            return release(2 if (g, kind) == (1, "approval") else g, kind)

        with self.assertRaises(ValueError):
            writer.reconstruct(wrong, receipts, events)

    def test_opening_reconciles_training_only(self):
        plan = dict(selected=720, capacity=True, groups=20,
                    opportunity=frame.gate([{"train": train(g)} for g in range(1, 5)]))
        self.assertTrue(plan["opportunity"]["advance"])
        # A virtual store fails immediately on any premature approval or held read.
        store = {"split.lock": dict(flow="inventory", release=[{"train": str(i)} for i in range(4)]),
                 "flow.json": dict(pin="methods", plan=plan)}
        store.update({f"train{g}.json": train(g) for g in range(1, 5)})
        reads = []

        def read(path, digest):
            reads.append(path.name)
            return frame.pack(store[path.name])

        with patch.object(writer, "sealed", side_effect=read), patch.object(frame, "methods",
                                                                           return_value="methods"):
            _, observed, _ = writer.opening(Path("synthetic"), "split")
        self.assertEqual(observed, plan)
        self.assertEqual(reads, ["split.lock", "flow.json"]+[f"train{g}.json" for g in range(1, 5)])
