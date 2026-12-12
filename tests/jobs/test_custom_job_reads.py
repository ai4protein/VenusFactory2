"""Private custom-job history and idle streams must scale independently of workers."""
import asyncio
import json
import threading

import pytest
from fastapi import HTTPException

from backend.web_v2 import custom_model_api as api
from backend.web_v2.job_queue import JobQueue


@pytest.fixture
def queue(tmp_path, monkeypatch):
    monkeypatch.setenv('VENUS_JOB_QUEUE_ROOT', str(tmp_path / 'queue'))
    monkeypatch.setattr(api, 'get_web_v2_area_dir', lambda *args, **kwargs: tmp_path / 'artifacts')
    return JobQueue()


def submit(queue, owner='alice', task='predict', label='example'):
    return queue.submit(owner, 'custom:' + task, metadata={
        'task': task, 'args': {'model_name': label},
    })


def history(task='', **filters):
    options = {'owner': 'alice', 'query': '', 'limit': 10, 'offset': 0, **filters}
    return asyncio.run(api.custom_job_history(task=task, **options))


def test_custom_history_batches_reads_and_indexes_missing_numbers_once(queue, monkeypatch):
    earliest = submit(queue, label='earliest')
    queue.finish(earliest, 'completed')
    for _ in range(101):
        queue.finish(submit(queue), 'completed')
    submit(queue, 'bob')
    current = submit(queue)
    training = submit(queue, task='training')
    queue.submit('alice', 'platform:predict')

    first = history('predict')
    assert first['total'] == 103 and first['active'] == 1
    assert first['items'][0]['id'] == current
    assert first['items'][0]['position'] == 2
    assert {'owner', 'metadata', 'pid', 'token'}.isdisjoint(first['items'][0])
    assert history('training')['items'][0]['id'] == training
    assert len(asyncio.run(api.custom_jobs(task='predict', owner='alice'))) == 100

    def unexpected(*args, **kwargs):
        raise AssertionError('A warm list must not reload or register jobs individually')

    calls = []
    loop_thread = threading.get_ident()
    original = JobQueue.list_rows

    def snapshot(self, *args, **kwargs):
        assert threading.get_ident() != loop_thread
        calls.append(1)
        return original(self, *args, **kwargs)

    monkeypatch.setattr(JobQueue, 'list_rows', snapshot)
    monkeypatch.setattr(JobQueue, 'get', unexpected)
    monkeypatch.setattr(api, '_register_task', unexpected)
    page = history('predict', query='earliest')
    assert calls == [1]
    assert page['total'] == 1 and page['items'][0]['id'] == earliest
    assert page['items'][0]['job_number'].startswith('VF-')
    assert page['active'] == 1
    queue.finish(current, 'completed')
    assert history('predict')['active'] == 0


@pytest.mark.parametrize('source', ['database', 'legacy-file'])
def test_custom_history_stream_is_private_and_replays_without_registration(queue, monkeypatch, source):
    identity = submit(queue)
    files = queue.files(identity)
    spec = json.dumps({'command': ['example']})
    if source == 'database':
        with queue.connection(True) as db:
            db.execute('UPDATE jobs SET dispatch=? WHERE id=?', (spec, identity))
    else:
        (files / 'command.json').write_text(spec)
    (files / 'worker.log').write_text('example log\n')
    number = history()['items'][0]['job_number']
    for ref in (identity, number):
        with pytest.raises(HTTPException) as error:
            asyncio.run(api.custom_job(ref, owner='bob'))
        assert error.value.status_code == 404

    def unexpected(*args, **kwargs):
        raise AssertionError('An existing job should not be registered again')

    monkeypatch.setattr(api, '_register_task', unexpected)
    monkeypatch.setattr(api, '_CUSTOM_STREAM_HEARTBEAT', 0)

    async def check():
        stream = api._task_stream(number, 'alice')
        try:
            assert number in await anext(stream)
            assert 'queued' in await anext(stream)
            assert 'example log' in await anext(stream)
            assert (await anext(stream)).startswith(':')
        finally:
            await stream.aclose()
        assert queue.get(identity)['status'] == 'queued'
        queue.finish(identity, 'completed')
        frames = [event async for event in api._task_stream(identity, 'alice')]
        assert len(frames) == 4
        assert number in frames[0] and 'completed' in frames[1]
        assert 'example log' in frames[2] and 'done' in frames[3]

    asyncio.run(check())
