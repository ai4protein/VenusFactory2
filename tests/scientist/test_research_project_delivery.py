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
