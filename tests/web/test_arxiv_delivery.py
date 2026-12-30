"""Offline arXiv pacing, timeout boundaries and public search states."""
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
import requests

from agent.graph.search_results import confirmed_empty
from backend.web_v2.plaza_tools import _search_rows
from mcp_tools.tools.search.deepsearch import arxiv_search as arxiv


@pytest.fixture
def probe(tmp_path, monkeypatch):
    monkeypatch.setenv("VENUS_ARXIV_RATE_DIR", str(tmp_path / "limits"))
    now = [100.]
    sleeps = []

    def wait(n):
        assert 0 < n <= 3
        sleeps.append(n)
        now[0] += n

    def reply(status=200):
        response = requests.Response()
        response.status_code = status
        response._content = b'<feed xmlns="http://www.w3.org/2005/Atom"><totalResults>0</totalResults></feed>'
        return response

    get = Mock(return_value=reply())
    clock = SimpleNamespace(time=lambda: now[0], sleep=wait, perf_counter=lambda: now[0])
    monkeypatch.setattr(arxiv.requests, "get", get)
    monkeypatch.setattr(arxiv, "time", clock)
    return SimpleNamespace(now=now, sleeps=sleeps, get=get, reply=reply)


def test_search_spaces_requests_even_if_the_last_attempt_failed(probe):
    probe.get.side_effect = [requests.ReadTimeout("PRIVATE"), probe.reply(), probe.reply()]
    first = arxiv.query_arxiv("PRIVATE")
    assert not confirmed_empty(first)
    probe.now[0] += 0.5
    assert confirmed_empty(arxiv.query_arxiv("index"))
    probe.now[0] += 5
    assert confirmed_empty(arxiv.query_arxiv("index"))
    assert probe.sleeps == [2.5]
    assert probe.get.call_count == 3
    for call in probe.get.call_args_list:
        assert call.kwargs["timeout"] == (6, 30)
        assert call.kwargs["allow_redirects"] is False


@pytest.mark.parametrize("issue,code,notice", [
    (requests.ReadTimeout("PRIVATE"), "source_timeout", "timed out"),
    (requests.ConnectTimeout("PRIVATE"), "source_timeout", "timed out"),
    (429, "rate_limited", "rate limit"),
])
def test_provider_failure_is_private_and_never_looks_empty(probe, issue, code, notice):
    probe.get.side_effect = [probe.reply(issue) if isinstance(issue, int) else issue]
    raw = arxiv.query_arxiv("PRIVATE")
    assert probe.get.call_count == 1
    assert "PRIVATE" not in raw
    assert not confirmed_empty(raw)
    error = json.loads(raw)["error"]
    assert error["type"] == "QueryError" and error["code"] == code
    with pytest.raises(ValueError, match=notice):
        _search_rows(raw)


def test_a_redirect_does_not_send_the_search_to_another_host(probe):
    probe.get.return_value = probe.reply(302)
    result = json.loads(arxiv.query_arxiv("PRIVATE"))
    assert result["status"] == "error"
    assert probe.get.call_count == 1 and probe.get.call_args.kwargs["allow_redirects"] is False
    assert "PRIVATE" not in json.dumps(result)


def test_shared_paths(monkeypatch, tmp_path):
    monkeypatch.delenv("VENUS_ARXIV_RATE_DIR", raising=False)
    root = tmp_path / "runtime"
    for mode in ("online", "local"):
        monkeypatch.setenv("VENUS_RUNTIME_ROOT", str(root / mode))
        assert arxiv._rate_directory() == root / "rate-limits"
    monkeypatch.setenv("VENUS_RUNTIME_ROOT", str(tmp_path))
    assert arxiv._rate_directory() == tmp_path / "rate-limits"


def test_stated_rate_limit_survives_the_next_request(probe):
    limited = probe.reply(429)
    limited.headers["Retry-After"] = "18"
    probe.get.side_effect = [limited, probe.reply()]
    for _ in range(2):
        assert json.loads(arxiv.query_arxiv("PRIVATE"))["error"]["code"] == "rate_limited"
    assert not probe.sleeps and probe.get.call_count == 1
    probe.now[0] += 18
    assert confirmed_empty(arxiv.query_arxiv("index"))
    assert probe.get.call_count == 2


def test_separate_workers_use_one_connection(tmp_path, monkeypatch):
    import multiprocessing
    import time

    if "fork" not in multiprocessing.get_all_start_methods():
        pytest.skip("Linux service workers use fork")
    context = multiprocessing.get_context("fork")
    root = tmp_path / "gate"
    monkeypatch.setenv("VENUS_ARXIV_RATE_DIR", str(root))
    opened = context.Event()
    release = context.Event()
    records = context.Queue()

    def request(*args, **kwargs):
        records.put(time.monotonic())
        opened.set()
        assert release.wait(12)
        response = requests.Response()
        response.status_code = 200
        response._content = b'<feed xmlns="http://www.w3.org/2005/Atom"><totalResults>0</totalResults></feed>'
        return response

    def run():
        assert confirmed_empty(arxiv.query_arxiv("index"))

    monkeypatch.setattr(arxiv.requests, "get", request)
    processes = [context.Process(target=run) for _ in range(2)]
    try:
        processes[0].start()
        assert opened.wait(10)
        first = records.get(timeout=3)
        opened.clear()
        processes[1].start()
        assert not opened.wait(3.25)
        release.set()
        second = records.get(timeout=12)
        assert second - first >= 2.95
        for process in processes:
            process.join(10)
            assert process.exitcode == 0
    finally:
        release.set()
        for process in processes:
            if process.pid is not None and process.is_alive():
                process.terminate()
                process.join(5)
        records.close()
        records.join_thread()
