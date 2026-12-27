"""Independent synthetic schema and telemetry tests with no private cache access."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import check_calibration as check
import probe


def key(text):
    return sha256(text.encode()).hexdigest()


def page(source):
    rows = []
    for i in (1, 2, 3):
        number = str(i) if source == "MED" else "PPR" + str(i)
        target = "PPR" + str(i+30) if source == "MED" else str(i+30)
        row = dict(source=source, id=number, pubYear="2018", title=f" Ｔest, VERSION–{i}! ",
                   doi=f"HTTPS://DX.DOI.ORG/10.9999/{source}.{i}", authorString="ignore",
                   commentCorrectionList={"commentCorrection": [{"id": target}]})
        if source == "MED":
            row["pmid"] = number
        else:
            row["versionList"] = {"version": [{"source": "PPR", "id": f"PPR{i+70}"}]}
        rows.append(row)
    return dict(hitCount=15, resultList={"result": rows})


class Probe(unittest.TestCase):
    def test_raw_and_normalized_fingerprints_are_retained(self):
        for src in ("MED", "PPR"):
            got = probe.project(page(src), src=src)
            self.assertEqual(set(got), {"original", "ids", "titles", "dois"})
            self.assertEqual(got["titles"], sorted(key(f"test version {i}") for i in (1, 2, 3)))
            self.assertEqual(got["dois"], sorted(key(f"10.9999/{src.lower()}.{i}") for i in (1, 2, 3)))
            originals, ids = set(), set()
            for i in (1, 2, 3):
                originals.update((key(f"ｔest, version–{i}!"),
                                  key(f"https://dx.doi.org/10.9999/{src.lower()}.{i}")))
                if src == "PPR":
                    ids.update((key(f"ppr{i}"), key(f"ppr{i+70}"), key(str(i+30))))
                else:
                    ids.update((key(str(i)), key(f"ppr{i+30}")))
            self.assertEqual(got["ids"], sorted(ids))
            self.assertEqual(got["original"], sorted(originals | ids))
            self.assertNotIn("ignore", json.dumps(got))
            self.assertNotIn("VERSION", json.dumps(got))

    def test_coverage_wrong_source_and_repeated_id(self):
        for src in ("MED", "PPR"):
            ref = page(src)
            for n in (0, 2, 4):
                data = deepcopy(ref)
                data["resultList"]["result"] = (data["resultList"]["result"] * 2)[:n]
                with self.assertRaises(ValueError):
                    probe.project(data)
            for total in (True, 1, 2, "3"):
                with self.assertRaises(ValueError):
                    probe.project({**ref, "hitCount": total})
            with self.assertRaises(ValueError):
                probe.project(ref, src="PPR" if src == "MED" else "MED")
            for fields in ({"pubYear": "2019"}, {"source": "other"}, {"id": ""},
                           {"id": "1", "pmid": "1"} if src == "MED" else {"id": "PPR1"}):
                data = deepcopy(ref)
                data["resultList"]["result"][1].update(fields)
                with self.assertRaises(ValueError):
                    probe.project(data)
        inconsistent = page("MED")
        inconsistent["resultList"]["result"][0]["pmid"] = "9"
        with self.assertRaises(ValueError):
            probe.project(inconsistent)

    def test_invalid_preprint_members_and_empty_aliases(self):
        for member in ({"source": "MED", "id": "PPR1"}, {"source": "PPR", "id": "1"},
                       {"source": "PPR"}, {"source": "PPR", "id": "PPR00"}):
            data = page("PPR")
            data["resultList"]["result"][0]["versionList"]["version"] = [member]
            with self.assertRaises(ValueError):
                probe.project(data)
        data = page("MED")
        data["resultList"]["result"][0].update(doi="", title="  ")
        got = probe.project(data)
        self.assertNotIn(key(""), got["dois"] + got["titles"])
        self.assertEqual(len(got["dois"]), 2)

    def test_duplicate_or_foreign_cached_alias(self):
        result = probe.project(page("PPR"))
        old = dict(rows=3, fingerprints=result["original"])
        relation = dict(previous=old)
        probe.check_projection(result, old, relation)
        for updates in ({"ids": result["ids"][:2]}, {"ids": sorted(result["ids"] + [key("other")])},
                        {"titles": result["titles"]*2}, {"original": result["original"][:-1]},
                        {"dois": ["unhashed"]}, {"raw": "unapproved"}):
            with self.assertRaises(ValueError):
                probe.check_projection({**result, **updates}, old, relation)
        with self.assertRaises(ValueError):
            probe.check_projection(result, old, {"previous": {**old, "rows": 2}})

    def test_reconcile_binds_each_source_without_network_or_cache(self):
        base, folder = Path("public-fixture"), Path("private-fixture")
        files, aliases, counts = {}, set(), {}
        for src in ("MED", "PPR"):
            result = probe.project(page(src))
            counts[src] = {k: len(v) for k, v in result.items()}
            aliases.update(key for group in result.values() for key in group)
            prev = {"rows": 3, "fingerprints": result["original"]}
            files[folder/"inventory"/f"fields-{src.lower()}.json"] = json.dumps(prev).encode()
            data = json.dumps({"previous": prev}).encode()
            files[folder/"relations"/f"relation-{src.lower()}.json"] = data
        text = json.dumps(sorted(aliases), separators=(",", ":")) + "\n"
        files[base/"probe_aliases.json"] = json.dumps(
            dict(counts=counts, log=[], combined=key(text))).encode()

        def reply(directory, name, url, project, live):
            self.assertFalse(live)
            src = name.split("-")[1].upper()
            with self.assertRaises(ValueError):
                project(page("MED" if src == "PPR" else "PPR"))
            return project(page(src))

        with patch.object(probe, "request", side_effect=reply) as calls, \
                patch.object(probe, "events", return_value=[]), \
                patch.object(probe, "BASE", base), patch.object(probe, "PRIVATE", folder), \
                patch.object(Path, "read_bytes", lambda p: files[p]):
            self.assertEqual(probe.reconcile(), aliases)
            self.assertEqual(calls.call_count, 2)
            files[base/"probe_aliases.json"] = b"{}"
            with self.assertRaises(ValueError):
                probe.reconcile()


def fixture():
    waves = [["single-a"], ["parallel-a", "parallel-b", "parallel-c"], ["single-b"]]
    slots = {}
    start = datetime(2020, 1, 1, tzinfo=timezone.utc)
    for wave in waves:
        for name in wave:
            slots[name] = dict(
                started=start.isoformat(), finished=(start+timedelta(seconds=401)).isoformat(),
                seconds=401.0, exit=0, actual_model=None, cost_usd=None, version="codex-cli 1.0",
                answer_sha256=key("answer-"+name), formula_digest=key("shared rule"), receipt=key(name),
                error=None, problems=[], input_tokens=100, output_tokens=50, total_tokens=150,
                cached_input_tokens=0, reasoning_output_tokens=30, turn_completed_seconds=400.0,
                completed_by_360s=False, reconnections=1, https_retry=True,
                events=[["thread.started", 1.0], ["turn.started", 2.0], ["reconnect", 3.0],
                        ["https_retry", 4.0], ["item.completed.agent_message", 390.0],
                        ["turn.completed", 400.0]])
        start += timedelta(seconds=420)
    totals = {k: dict(known=v, unknown=0) for k, v in
              zip(check.METRICS, (500, 250, 750, 0, 150), strict=True)}
    return dict(synthetic=True, requested="gpt-6.3-astra", effort="ultra", passed=True,
                waves=waves, seconds_limit=720, slots=slots, totals=totals,
                prompt_digest=check.PROMPT, errors={})


class Calibration(unittest.TestCase):
    def reject(self, report):
        with self.assertRaises(ValueError):
            check.verify(report, frozen=False)

    def test_public_report_and_consistent_rewrite(self):
        path = Path(__file__).with_name("calibration.json")
        summary = check.verify_file(path)
        self.assertEqual(summary, dict(total={"known": 78381, "unknown": 0}, reported_model=0, early=5))
        report = json.loads(path.read_bytes())
        for field in ("input_tokens", "total_tokens"):
            report["slots"]["single-a"][field] += 1
            report["totals"][field]["known"] += 1
        check.verify(report, frozen=False)
        with self.assertRaisesRegex(ValueError, "archive digest"):
            check.verify(report)

    def test_exact_projection_fields(self):
        self.assertEqual(check.verify(fixture(), frozen=False)["early"], 0)
        for fields in ({"raw": "private"}, {"prompt_digest": key("different prompt")},
                       {"passed": 1}, {"seconds_limit": 720.0}, {"synthetic": False},
                       {"requested": "other"}, {"effort": "low"}, {"errors": {"timeout": 1}}):
            self.reject({**fixture(), **fields})
        for fields in ({"answer_sha256": "not a digest"}, {"formula_digest": "x"},
                       {"receipt": key("single-b")}, {"exit": False}, {"prompt": "private"},
                       {"cost_usd": 0}, {"actual_model": "unrequested"}, {"version": "path/file"},
                       {"problems": ["turn_failed"]}, {"error": "timeout"}):
            report = fixture()
            report["slots"]["single-a"].update(fields)
            self.reject(report)
        report = fixture()
        del report["slots"]["single-a"]["version"]
        self.reject(report)

    def test_deadline_and_transport_tampering(self):
        for at in (360, 360.00001):
            report = fixture()
            slot = report["slots"]["parallel-c"]
            slot["events"][-2][1] = 359.0
            slot["events"][-1][1] = slot["turn_completed_seconds"] = at
            slot["completed_by_360s"] = at <= 360
            self.assertEqual(check.verify(report, frozen=False)["early"], int(at <= 360))
        for t in (401.1, 721.0):
            report = fixture()
            slot = report["slots"]["single-b"]
            slot["events"][-1][1] = slot["turn_completed_seconds"] = t
            if t > 720:
                slot["seconds"] = 722
                slot["finished"] = (datetime.fromisoformat(slot["started"])+timedelta(seconds=722)).isoformat()
            self.reject(report)
        for fields in ({"completed_by_360s": True}, {"completed_by_360s": 0},
                       {"turn_completed_seconds": 399.9}, {"reconnections": True},
                       {"https_retry": 1}, {"seconds": float("nan")}, {"seconds": 399.5}):
            report = fixture()
            report["slots"]["single-b"].update(fields)
            self.reject(report)
        for change in ("swap", "missing", "unknown", "repeat"):
            report = fixture()
            events = report["slots"]["single-b"]["events"]
            if change == "swap":
                events[1][1] = 0.0
            elif change == "missing":
                del events[-2]
            elif change == "unknown":
                events[0][0] = "unexpected_tool"
            else:
                events.append(events[-1])
            self.reject(report)

    def test_overlap_and_wave_order(self):
        for source, target in (("single-a", "parallel-a"), ("parallel-a", "single-b")):
            report = fixture()
            rows = report["slots"]
            for k in ("started", "finished"):
                rows[source][k] = rows[target][k]
            self.reject(report)
        report = fixture()
        report["slots"]["single-a"]["started"] = "2020-01-01T00:00:00"
        self.reject(report)

    def test_token_aliases_missing_subsets_and_tampering(self):
        report = fixture()
        report["slots"]["single-b"]["cached_input_tokens"] = None
        report["totals"]["cached_input_tokens"]["unknown"] = 1
        check.verify(report, frozen=False)
        for metric, value in (("total_tokens", 151), ("input_tokens", -1), ("output_tokens", True),
                              ("reasoning_output_tokens", 51), ("cached_input_tokens", 101),
                              ("input_tokens", 2**63), ("total_tokens", None)):
            report = fixture()
            report["slots"]["single-b"][metric] = value
            self.reject(report)
        for key in check.METRICS:
            report = fixture()
            report["totals"][key]["unknown"] = False
            self.reject(report)
            report["totals"][key]["unknown"] = 1
            self.reject(report)
