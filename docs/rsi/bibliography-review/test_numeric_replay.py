"""In-memory replay of invented rankings, delivery events and feedback."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock, patch

import numpy as np

import decisions
import episodes as e
import learning as l
import numeric_replay as n
import writing as w
from tally import digest, wire
from test_writing import receipt


class Buffer:
    def __init__(self, data=b""):
        self.data = data

    def write_bytes(self, data):
        self.data = data

    def read_bytes(self):
        return self.data


TEMPLATE = "private template"
VERSION = "codex-cli 0.180.0-alpha.5.1"
EPOCH = datetime(2020, 1, 1, tzinfo=timezone.utc)


def column(j, cut=0):
    return dict(l.START, base=[100*int(k == j) for k in range(12)],
                cuts=[cut]*3, penalty=[100]*3)


def clock(start):
    return dict(started=(EPOCH+timedelta(seconds=start)).isoformat(),
                finished=(EPOCH+timedelta(seconds=start+1)).isoformat())


def calls(history):
    g = len(history)+1
    slots = {}
    for wave, group in enumerate(w.waves(g)):
        for arm, i in group:
            key = w.slot(g, arm, i)
            prompt = w.prompt(TEMPLATE, arm, i, history)
            data = Buffer()
            program = column(3)
            if g == 1:
                program = (column(1, 20), None, {"private": 1},
                           l.START, column(4), column(1, 20))[i]
            receipt(data, key, prompt, (), 720, "timeout" if program is None else None, program)
            item = json.loads(data.read_bytes())
            item.update(version=VERSION, **clock((g-1)*20 + wave*2))
            if key == "g1-linked-0":
                item.update(actual_model=w.delivery.MODEL, observed_effort=w.delivery.EFFORT)
                item["usage_events"] *= 2
            data.write_bytes(wire(item))
            slots[key] = w.project(data, key, prompt)
    return dict(plan=w.PLAN, generation=g, template=w.TEXT, requested=w.delivery.MODEL,
                effort=w.delivery.EFFORT, timeout=720, characters=8000, order=list(slots),
                slots=slots, usage=w.usage(list(slots.values())))


def block(hits):
    return dict(questions=1, available=5, hidden=6, reachable=5, empty_hidden=0,
                uniform=2.5, raw=hits+[0]*3, ties=[0]*15, normalized=hits)


def build(count, empty=()):
    series, history = [], []
    state = e.new_states(w.ARMS)
    fit = dict(slopes=[[0]*12]*3, reference=2, fit=[block([0, 0, 5]+[0]*9)])
    # Ten candidates, the last five relevant. Column j selects exactly hits[j].
    hits = [2, 3, 1, 4, 0]+[0]*7
    x = np.zeros((10, 12), dtype=np.int16)
    for j, h in enumerate(hits):
        x[h:h+5, j] = 1000
    query = e.Query(x, np.arange(10) >= 5, hits[2], tuple(hits))
    for g in range(1, count+1):
        batch = calls(history)
        size = 0 if g in empty else 16
        state, rows, paths = e.step(state, w.submissions(batch), g, panel=[[query]]*size)
        history.append(rows)
        evaluation = dict(generation=g, panel=str(2010+g*2), decisions=rows, paths=paths,
                          blocks=[block(hits)]*size, fitted=fit)
        series.append(dict(calls=batch, evaluation=evaluation))
    # Remove Python references shared between the source records.
    return json.loads(wire(series))


class PublicReplay(TestCase):
    def setUp(self):
        # Use an invented writing contract. Neither files nor services are needed.
        self.enterContext(patch.multiple(w, PROMPT=Buffer(TEMPLATE.encode()),
                                         BASE=Buffer(b"synthetic"), TEXT=digest(TEMPLATE.encode()),
                                         PLAN=digest(b"synthetic")))
        self.enterContext(patch.object(w.delivery, "invoke", side_effect=AssertionError("live call")))
        self.records = build(2)

    def test_feedback_and_private_boundary(self):
        before = wire(self.records)
        out = n.replay(self.records)
        self.assertEqual(before, wire(self.records))
        for text in (b"private", b"hypothesis", b"rationale", b"falsifier", b"withheld",
                     b'"prompt":', b'"labels":', b'"seeds":', b'"id":', b'"doi":'):
            self.assertNotIn(text, before+wire(out))
        checks = out["checks"][0]
        self.assertEqual(checks["feedback"]["reassigned"], dict(available=4, equal=2))
        self.assertEqual((checks["distinct_inputs"], checks["distinct_outputs"]), (6, 3))
        rows = self.records[0]["evaluation"]["decisions"]
        slots = self.records[1]["calls"]["slots"]
        for arm in w.ARMS:
            for i in range(6):
                view = []
                if arm != "fresh":
                    source = (i+1) % 6 if arm == "reassigned" else i
                    report = None if arm == "concealed" else rows[arm][source]["report"]
                    view.append(dict(submitted=rows[arm][i]["program"], report=report))
                message = TEMPLATE.encode()+b"\n"+wire(dict(line=i, history=view))
                self.assertEqual(slots[f"g2-{arm}-{i}"]["prompt_sha256"], digest(message))

    def test_budget_failures_and_empty_panel(self):
        series = build(5, empty=(3,))
        out = n.replay(series)
        self.assertEqual(out["requests"], 102)
        self.assertEqual((out["model_unknown"], out["effort_unknown"]), (101, 101))
        self.assertEqual(out["usage"]["total_tokens"], dict(known=101*220, unknown=1))
        self.assertEqual(out["usage"]["reasoning_output_tokens"], dict(known=0, unknown=102))
        self.assertEqual([r["failures"] for r in out["checks"]], [2, 0, 0, 0, 0])
        self.assertEqual(out["generations"][2]["arms"], {})
        self.assertEqual(out["generations"][2]["baselines"]["slots"], 0)
        for a, result in out["aggregate"].items():
            self.assertEqual(result["upper"]["scheduled"], 30)
            self.assertEqual(result["by_year"][2]["scheduled"], 0)
            for index, year in enumerate(result["by_year"]):
                if index != 2:
                    self.assertEqual(year, out["generations"][index]["arms"][a]["submitted"])

    def test_scores_and_fixed_offer_controls(self):
        g1, g2 = n.replay(self.records)["generations"]
        first = g1["arms"]["linked"]
        self.assertEqual(first["status"], dict(missing=2, duplicate=1, offered=3))
        self.assertEqual((first["submitted"]["scheduled"], first["submitted"]["offers"]), (24, 16))
        self.assertEqual(first["submitted"]["scheduled_gain"], 12.5)
        self.assertEqual(first["submitted_with_fallback"]["scheduled_gain"], 17.5)
        self.assertEqual(first["realized_over_reference"], 18.75)
        path = g1["paths"][l.fingerprint(column(1, 20))]
        self.assertEqual((path["reference_hits"], path["forced_hits"], path["realized_hits"]),
                         (16, 48, 40))
        stats = g1["baselines"]
        self.assertEqual((stats["slots"], stats["uniform_hits"], stats["hidden"]), (80, 40, 96))
        self.assertEqual(stats["ranking"]["breadth"]["per100"], 20)
        up = g2["arms"]["linked"]["upper"]
        self.assertEqual(up["adaptive"], up["fixed"])
        self.assertEqual(up["actual"]["reached"], [6, 4, 4])
        self.assertEqual(up["actual"]["errors"], [2]+[0]*5)
        self.assertEqual(up["actual"]["loss"], 90*l.UNIT)
        self.assertEqual(up["actual"]["worst_share"], 0.5)
        self.assertEqual(up["actual"]["oracle"], up["fixed"]["realized"])
        self.assertEqual((up["actual"]["scheduled_gain"], up["fixed"]["scheduled_gain"]),
                         (15, 18.75))

    def test_reject_free_text_and_unbound_receipt(self):
        for k, value in (("version", "codex-cli user-company.com"), ("version", "codex-cli username123"),
                         ("raw", "private"), ("prompt", "private"), ("thread_id", "private"),
                         ("events", [["private", 0]]), ("observed_effort", "private"),
                         ("actual_model", "private"), ("problems", ["unexpected_tool"]),
                         ("answer_sha256", None), ("formula_digest", "1"*64),
                         ("usage_events", [])):
            with self.subTest(field=k, value=value), self.assertRaises(ValueError):
                data = deepcopy(self.records[:1])
                data[0]["calls"]["slots"]["g1-linked-0"][k] = value
                n.replay(data)
        for field in ("private_note", "question", "labels"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                data = deepcopy(self.records[:1])
                data[0]["evaluation"]["blocks"][0][field] = "private"
                n.replay(data)

    def test_reject_mixed_history_and_accounting(self):
        for mutation in ("waves", "generation", "receipt", "feedback", "budget", "slots",
                         "winner", "history", "path", "action", "decision", "program"):
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                data = deepcopy(self.records)
                one, two = [s["calls"]["slots"] for s in data]
                rec = data[0]["evaluation"]
                step = rec["paths"][l.fingerprint(column(1, 20))][0]
                if mutation == "waves":
                    one["g1-linked-3"].update(clock(0))
                elif mutation == "generation":
                    two[data[1]["calls"]["order"][0]].update(clock(0))
                elif mutation == "receipt":
                    two["g2-fresh-0"]["receipt"] = one["g1-linked-0"]["receipt"]
                elif mutation == "feedback":
                    two["g2-linked-0"]["prompt_sha256"] = two["g2-fresh-0"]["prompt_sha256"]
                elif mutation == "budget":
                    data[0]["calls"]["usage"]["total_tokens"]["known"] += 1
                elif mutation == "slots":
                    del two["g2-fresh-0"]
                elif mutation == "winner":
                    rec["fitted"]["reference"] = 0
                elif mutation == "history":
                    step["solo"][0] += 1
                elif mutation == "path":
                    step["weights"][0] += 1
                elif mutation == "action":
                    rec["decisions"]["linked"][0]["upper"]["action"] = 0
                elif mutation == "decision":
                    rec["decisions"]["linked"][0]["report"]["solo"][0] += 1
                else:
                    two["g2-linked-0"]["program"]["update"] = "private"
                n.replay(data)

    def test_zero_reach_and_empty_costs(self):
        with self.assertRaisesRegex(ValueError, "uniform"):
            n.metrics(dict(block([0]*12), reachable=0))
        blank = decisions.summarize([None, None])
        self.assertEqual((blank["offers"], blank["scheduled_gain"]), (0, 0))
        self.assertIsNone(blank["conditional_gain"])
        self.assertIsNone(blank["worst_share"])

    def test_width_summary_preserves_offers(self):
        original = self.records[0]["evaluation"]
        narrow = deepcopy(original)
        del narrow["fitted"]
        narrow["prior"] = digest(wire(original))
        result = decisions.thin(original, narrow)
        for a in w.ARMS:
            self.assertEqual(result[a]["transitions"], [[1, 0, 0, 0], [0]*4, [0]*4, [0, 0, 0, 2]])
            self.assertEqual(result[a]["summary"]["scheduled"], 6)
        with self.assertRaises(ValueError):
            decisions.thin(original, dict(narrow, prior="0"*64))
        narrow["decisions"]["linked"][0]["parent"] = "0"*64
        with self.assertRaises(ValueError):
            decisions.thin(original, narrow)

    def test_verified_requires_recount_of_same_evaluation(self):
        root = Path("invented")
        tr = Mock()
        tr.snapshot.side_effect = lambda folder, g: folder/f"evaluation-{g}.json"
        documents = {}
        for i, pair in enumerate(self.records, 1):
            record = pair["evaluation"]
            paths = record["paths"]
            counts = dict(record=digest(wire(record)), questions=16,
                          rankings=16*(27+len(paths)), episodes=4*len(paths))
            if i == 1:
                counts["calibration"] = dict(questions=1, rankings=27, episodes=0)
            documents[f"recount-{i}.json"] = counts
            documents[f"evaluation-{i}.json"] = record
            documents[f"calls-{i}.json"] = pair["calls"]
        tr.data.side_effect = lambda path, pin: deepcopy(documents[path.name])
        with patch.dict("sys.modules", {"trajectory": tr}):
            examples, output = n.verified(root, 2)
            tr.accepted.assert_called_once_with(root, 2)
            tr.advance.assert_called_once_with(root, 2)
            self.assertEqual(examples, self.records)
            self.assertEqual(output, n.replay(self.records))
            one = documents["recount-1.json"]
            two = documents["recount-2.json"]
            for i, altered in ((1, dict(one, record=two["record"])),
                               (1, dict(record=one["record"])),
                               (1, dict(one, calibration=dict(one["calibration"], questions=0))),
                               (2, dict(two, rankings=two["rankings"]+1)),
                               (2, dict(two, episodes=0))):
                with self.subTest(generation=i, altered=altered), \
                        patch.dict(documents, {f"recount-{i}.json": altered}), \
                        self.assertRaisesRegex(ValueError, "recount binding"):
                    n.verified(root, 2)
