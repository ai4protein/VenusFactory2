import json

import pytest
from backend.web_v2.model_platform import Platform, write


def job(service, status='running'):
    value = dict(id='a'*32, owner='alice', kind='predict', status=status, progress=20,
                 created=1, payload={'name': 'ProSST-2048'}, steps=[])
    write(service.path('jobs', value['id']), value)
    service.register_job(value)
    return value


def test_polling_uses_index_metadata_and_immediately_reads_final_state(tmp_path, monkeypatch):
    service = Platform(tmp_path/'platform')
    value = job(service); value['created'] = 10**12
    write(service.path('jobs', value['id']), value)
    def unnecessary(*args, **kwargs):
        raise AssertionError('Polling must not reload models or rewrite registration')
    monkeypatch.setattr(service, 'register_job', unnecessary)
    monkeypatch.setattr(service, 'model', unnecessary)
    assert service.job_page('alice')['active'] == 1
    value.update(status='completed', progress=100, result={'preview': [], 'rows': 0})
    write(service.path('jobs', value['id']), value)
    result = service.job_page('alice')
    assert result['active'] == 0 and result['items'][0]['status'] == 'completed'
    assert result['items'][0]['title'] == 'ProSST-2048'
    assert service.job('alice', value['id'])['status'] == 'completed'
    assert service.job_page('bob')['items'] == []
    with pytest.raises(FileNotFoundError): service.job('bob', value['id'])


def test_completion_between_file_and_scheduler_reads_is_not_interrupted(tmp_path, monkeypatch):
    service = Platform(tmp_path/'platform'); value = job(service)
    value['queue_id'] = 'b'*32; write(service.path('jobs', value['id']), value)
    def complete(*args):
        value.update(status='completed', progress=100, result={'rows': 1})
        write(service.path('jobs', value['id']), value)
        return {'status': 'completed'}
    monkeypatch.setattr(service.queue, 'public', complete)
    result = service.job('alice', value['id'])
    assert result['status'] == 'completed' and result['result']['rows'] == 1


def test_worker_uses_published_queue_handle_without_waiting_for_a_pid(tmp_path, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event
    from agent.rsi.engine import storage

    service = Platform(tmp_path / 'platform')
    value = job(service)
    value.update(kind='train', status='queued', pid=0)
    path = service.path('jobs', value['id'])
    write(path, value)
    lock, entered = storage.file_lock, Event()

    def observe_lock(path):
        entered.set()
        return lock(path)

    monkeypatch.setattr(storage, 'file_lock', observe_lock)
    monkeypatch.setattr(service, 'train', lambda *args: {'rows': []})
    with ThreadPoolExecutor(max_workers=1) as pool:
        with lock(service.root / '.jobs.lock'):
            future = pool.submit(service.execute, value['id'])
            assert entered.wait(2) and not future.done()
            value['queue_id'] = 'a' * 32
            write(path, value)
        future.result(timeout=2)
    saved = json.loads(path.read_text())
    assert saved['status'] == 'completed' and saved['queue_id'] == value['queue_id']


def test_worker_recovers_queue_handle_if_submitter_exits(tmp_path, monkeypatch):
    service = Platform(tmp_path / 'platform')
    value = job(service)
    value.update(kind='train', status='queued')
    path = service.path('jobs', value['id'])
    write(path, value)
    queue_id = service.queue.submit(value['owner'], 'platform:train', metadata={'platform_job_id': value['id']})
    monkeypatch.setenv('VENUS_QUEUE_JOB_ID', queue_id)
    monkeypatch.setattr(service, 'train', lambda *args: {'rows': []})
    service.execute(value['id'])
    saved = json.loads(path.read_text())
    assert saved['queue_id'] == queue_id and saved['status'] == 'completed'
