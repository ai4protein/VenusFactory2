import asyncio
import hashlib
import json
import os
import zipfile
from pathlib import Path
import pytest

from backend.web_v2 import research_delivery
from backend.web_v2.research_delivery import export_project, project_summary, report
from backend.web_v2.science_goals import ScienceGoalService, ROOT


def state():
    return {'definition': {'goal': {'objective': 'Build a protein model'}}, 'status': 'waiting_for_input',
            'progress': {'plan': {'steps': [{'title': 'Collect measurements', 'acceptance': 'Measured labels', 'status': 'pending'}]},
                         'questions': ['Please supply measured solubility data.']},
            'cycles': [{'index': 0, 'status': 'completed', 'summary': 'No measured labels found.'}]}


@pytest.mark.parametrize("file_count", [200, 201])
def test_project_summary_marks_an_incomplete_file_preview(tmp_path, file_count):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    for i in range(file_count):
        (workspace / f"{i:03d}.txt").touch()
    summary = project_summary(tmp_path, state())
    assert len(summary["files"]) == 200
    assert summary["truncated"] is (file_count == 201)
    assert summary["file_count"] == file_count
    assert summary["file_count_is_exact"] is True


@pytest.mark.parametrize("file_count, counted, exact", [(3, 3, True), (4, 4, False), (5, 4, False)])
def test_project_summary_bounds_the_count_independently_of_the_preview(tmp_path, monkeypatch, file_count, counted, exact):
    monkeypatch.setattr(research_delivery, "PROJECT_FILE_COUNT_LIMIT", 3)
    monkeypatch.setattr(research_delivery, "PROJECT_PREVIEW_LIMIT", 2)
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    for i in range(file_count):
        (workspace / f"{i}.txt").touch()
    summary = project_summary(tmp_path, state())
    assert summary["file_count"] == counted
    assert summary["file_count_is_exact"] is exact
    assert summary["truncated"] and len(summary["files"]) == 2


def test_project_exports_tree_evidence_and_checksums_without_control_files(tmp_path):
    work = tmp_path / 'workspace'; (work / 'src').mkdir(parents=True)
    (work / 'README.md').write_text('Run python src/predict.py')
    (work / 'src/predict.py').write_text('print(1)')
    (work / '.env').write_text('SECRET=hidden')
    (tmp_path / 'profile.json').write_text('private execution profile')
    (work / 'outside').symlink_to(tmp_path / 'profile.json')
    with export_project(tmp_path, state()) as file, zipfile.ZipFile(file) as z:
        assert 'project/src/predict.py' in z.namelist()
        assert all('profile' not in n and '.env' not in n and 'outside' not in n for n in z.namelist())
        assert 'waiting_for_input' in z.read('REPORT.md').decode()
        manifest = json.loads(z.read('checksums.json'))
        assert set(manifest) == set(z.namelist()) - {'checksums.json'}
        assert all(hashlib.sha256(z.read(n)).hexdigest() == v for n,v in manifest.items())
        assert json.loads(z.read('research/status.json'))['research_completed'] is False


@pytest.mark.parametrize(('run_status', 'completed', 'passed', 'expected'), [
    ('budget_exhausted', False, False, 'Host assessment: 0/3 recorded criteria passed.'),
    ('completed', True, True, 'Host assessment: 3/3 recorded criteria passed.'),
    ('interrupted', None, None, 'No host assessment is recorded.'),
])
def test_export_separates_assessment_from_role_claims(tmp_path, run_status, completed, passed, expected):
    saved = state()
    saved['status'] = run_status
    criteria = ['research_plan_completed', 'research_outputs_reviewed', 'capability_admission_resolved']
    saved['definition']['goal']['criteria'] = criteria
    if passed is not None:
        saved['assessment'] = {'criteria': {key: {'passed': passed} for key in criteria}}
        saved['progress']['research_completed'] = completed
    steps = saved['progress']['plan']['steps']
    steps[:] = [dict(steps[0], status='completed' if completed or i == 0 else 'pending') for i in range(7)]
    saved['progress']['last_review'] = {'summary': 'Reported that all tests passed.'}
    saved['cycles'][0]['summary'] = 'A model and final report were delivered.'
    with export_project(tmp_path, saved) as stream, zipfile.ZipFile(stream) as z:
        contents = z.read('REPORT.md').decode()
        recorded, notes = contents.split('## Role notes (unverified)')
        assert expected in recorded
        assert ('7/7' if completed else '1/7') + ' plan steps marked complete.' in recorded
        for claim in [saved['progress']['last_review']['summary'], saved['cycles'][0]['summary']]:
            assert claim not in recorded and '    ' + claim in notes
        assert 'ready to use' not in z.read('README.md').decode()
        assert json.loads(z.read('research/status.json'))['assessment'] == saved.get('assessment')


def test_hardlink_cannot_export_other_session_file(tmp_path):
    (tmp_path / 'workspace').mkdir()
    secret = tmp_path / 'another-session.txt'; secret.write_text('not mine')
    os.link(secret, tmp_path / 'workspace/leak.txt')
    with pytest.raises((ValueError, OSError)):
        export_project(tmp_path, state())


@pytest.mark.parametrize('mode,port', [('local','8084'),('online','8085')])
def test_scientist_worker_keeps_its_own_deployment_configuration(tmp_path, monkeypatch, mode, port):
    from backend.web_v2.runtime_paths import AREAS
    monkeypatch.setenv('WEBUI_V2_MODE', mode)
    monkeypatch.setenv('MCP_HTTP_PORT', port)
    for key,relative in AREAS.items(): monkeypatch.setenv(key, str(tmp_path / mode / relative))
    monkeypatch.setenv('UNRELATED_ACCOUNT_SECRET', 'must-not-leak')
    svc = ScienceGoalService(ROOT, state_root=tmp_path/'goals')
    env = svc.environment()
    assert env['MCP_HTTP_PORT'] == port and env['WEBUI_V2_MODE'] == mode
    assert all(env[k] == os.environ[k] for k in AREAS)
    assert 'UNRELATED_ACCOUNT_SECRET' not in env


def test_nested_adapter_reuses_slot_without_gpu_deadlock(tmp_path, monkeypatch):
    from backend.web_v2.job_queue import JobQueue, resource_slot, run_in_slot
    monkeypatch.setenv('VENUS_JOB_QUEUE_ROOT', str(tmp_path/'queue'))
    monkeypatch.delenv('VENUS_QUEUE_JOB_ID', raising=False)
    monkeypatch.setenv('VENUS_QUEUE_GPU_SLOTS', '1')
    async def inner():
        async with resource_slot('gpu') as identity:
            return identity
    identity = run_in_slot('gpu', lambda: asyncio.run(asyncio.wait_for(inner(), 3)))
    q = JobQueue()
    assert q.get(identity)['status'] == 'completed'
    with q.connection() as c: assert c.execute('SELECT COUNT(*) FROM jobs').fetchone()[0] == 1



def test_final_gateway_failure_is_reported_separately_from_budget(tmp_path):
    from copy import deepcopy
    from agent.harness.model_availability import model_service_blocker

    receipts = tmp_path / "gateway.jsonl"
    receipts.write_text(json.dumps({"event": "response", "call": 6, "status": 429, "completed": False}))
    failure = model_service_blocker(receipts)
    saved = state()
    saved["status"] = "budget_exhausted"
    saved["usage"] = {"model_calls": 6, "tool_calls": 3, "wall_seconds": 27}
    saved["definition"]["goal"].update(max_cycles=1, model_calls=24, tool_calls=32, wall_seconds=300)
    saved["cycles"][0].update(status="failed", summary=failure["message"], execution_blocker=failure)
    saved["events"] = [{"event": "model_service_unavailable", "index": 0, "code": failure["code"],
                        "http_status": failure["http_status"]}]
    original = deepcopy(saved)
    reason = {"source": "model_gateway", "code": "rate_limit", "http_status": 429, "cycle": 1,
              "limits_reached": ["max_cycles"], "sc_review_recorded": False}
    assert research_delivery.model_stop_reason(saved, tmp_path) == reason
    with export_project(tmp_path, saved) as stream, zipfile.ZipFile(stream) as archive:
        status = json.loads(archive.read("research/status.json"))
        assert status["stop_reason"] == reason
        assert status["status"] == "budget_exhausted" and status["usage"] == original["usage"]
        assert status["budget"]["model_calls"] == 24
        for name in ("README.md", "REPORT.md"):
            text = archive.read(name).decode()
            assert "HTTP 429" in text and "SC review was not completed" in text
            assert "Run limits reached: iterations." in text and "continue when" not in text
    assert saved == original

    saved["status"] = "interrupted"
    saved["definition"]["goal"]["max_cycles"] = 2
    reviewed = tmp_path / "episodes" / "cycle_000" / "review.json"
    reviewed.parent.mkdir(parents=True)
    reviewed.write_text("{}")
    assert research_delivery.model_stop_reason(saved, tmp_path)["sc_review_recorded"] is False
    reviewed.write_text(json.dumps({"decision": "needs_revision", "summary": "Check the result.", "issues": []}))
    interrupted = research_delivery.model_stop_reason(saved, tmp_path)
    assert interrupted["limits_reached"] == [] and interrupted["sc_review_recorded"] is True
    assert "SC review was not completed" not in report(saved, tmp_path)


@pytest.mark.parametrize("events", [
    [],
    [{"event": "model_service_unavailable", "index": 1, "http_status": 429, "code": "rate_limit"}],
    [{"event": "model_service_unavailable", "index": 0, "http_status": 429, "code": "access"}],
    [{"event": "model_service_unavailable", "index": 0, "http_status": 429, "code": "rate_limit"},
     {"event": "insufficient_cycle_model_calls"}],
])
def test_ordinary_budget_stop_does_not_inherit_a_gateway_cause(tmp_path, events):
    saved = state()
    saved.update(status="budget_exhausted", events=events)
    assert research_delivery.model_stop_reason(saved, tmp_path) is None
    text = report(saved, tmp_path)
    assert "budget_exhausted" in text and "HTTP 429" not in text


@pytest.mark.parametrize(("decision", "label"), [
    ("needs_revision", "Revision requested"), ("ready_for_host_validation", "Ready for host validation")])
def test_project_retains_current_sc_verdict_separately_from_host(tmp_path, decision, label):
    saved = state()
    saved["progress"]["last_review"] = {"decision": "needs_revision", "summary": "Host checks are pending."}
    folder = tmp_path / "episodes" / "cycle_000"
    folder.mkdir(parents=True)
    verdict = {"decision": decision, "summary": "Compared two fixtures.", "issues": ["Recheck blank values."]}
    (folder / "review.json").write_text(json.dumps({**verdict, "evidence_ids": ["test"]}))
    with export_project(tmp_path, saved) as output, zipfile.ZipFile(output) as archive:
        assert json.loads(archive.read("research/status.json"))["sc_review"] == {"cycle": 1, **verdict}
        text = archive.read("REPORT.md").decode()
        assert label in text and verdict["issues"][0] in text and "Host checks are pending." in text
    saved["cycles"].append({"index": 1, "status": "failed"})
    assert research_delivery.latest_sc_review(saved, tmp_path) is None
    assert "Independent SC review" not in report(saved, tmp_path)

@pytest.mark.parametrize("role", ["PI", "CB", "SC"])
def test_rate_limited_role_is_bound_to_the_last_physical_request(tmp_path, role):
    saved = state()
    saved.update(status="budget_exhausted", events=[{"event": "model_service_unavailable",
                 "index": 0, "code": "rate_limit", "http_status": 429}])
    ledger = tmp_path / "episodes/cycle_000/model_requests.jsonl"
    ledger.parent.mkdir(parents=True)
    request = {"event": "request", "call": 2, "role_output": role}
    rejection = {"event": "upstream_rejection", "call": 2, "status": 429}
    response = {"event": "response", "call": 2, "status": 429, "completed": False}

    def check(rows):
        ledger.write_text("\n".join(json.dumps(row) for row in rows))
        return research_delivery.model_stop_reason(saved, tmp_path)

    rows = [request, rejection, response]
    assert check([*rows, {"event": "upstream_retry_suppressed", "status": 429}])["role"] == role
    with export_project(tmp_path, saved) as stream, zipfile.ZipFile(stream) as archive:
        assert json.loads(archive.read("research/status.json"))["stop_reason"]["role"] == role
        assert f"The {role} request was rate-limited." in archive.read("REPORT.md").decode()

    invalid = [
        [request, response], [request, response, rejection],
        [request, {**rejection, "call": 1}, response], [request, rejection, {**response, "call": True}],
        [request, {**rejection, "status": 403}, response], [request, rejection, {**response, "completed": True}],
        [request, request, rejection, response], [*rows, {"event": "request", "call": 3}],
        [{"event": "request", "call": 2, "text": "SC"}, rejection, response],
        [{**request, "role_output": "unknown"}, rejection, response],
        [*rows, {"event": "request", "call": 3}, {**rejection, "call": 3}, {**response, "call": 3}],
    ]
    for invalid_rows in invalid:
        assert "role" not in check(invalid_rows)


def test_export_uses_one_review_snapshot_even_if_a_verdict_arrives_later(tmp_path, monkeypatch):
    from collections import Counter
    from utils import scoped_files

    saved = state()
    saved.update(status="budget_exhausted", events=[{"event": "model_service_unavailable",
                 "index": 0, "http_status": 429, "code": "rate_limit"}])
    episode = tmp_path / "episodes/cycle_000"
    episode.mkdir(parents=True)
    verdict = {"decision": "needs_revision", "summary": "Check the totals.", "issues": []}
    reads = Counter()
    open_at = scoped_files._open_at

    def count_reads(directory, name, **kwargs):
        reads[name] += 1
        if name == "review.json" and reads[name] == 2:
            (episode / name).write_text(json.dumps(verdict))
        return open_at(directory, name, **kwargs)

    monkeypatch.setattr(scoped_files, "_open_at", count_reads)
    with export_project(tmp_path, saved) as file, zipfile.ZipFile(file) as archive:
        status = json.loads(archive.read("research/status.json"))
        assert status["stop_reason"]["sc_review_recorded"] is False
        assert "sc_review" not in status
        assert "Independent SC review" not in archive.read("REPORT.md").decode()
        assert reads == {"review.json": 1, "model_requests.jsonl": 1}
    # A later independent request must see the newly available verdict.
    assert verdict["summary"] in report(saved, tmp_path)
