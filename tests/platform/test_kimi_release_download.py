import hashlib
import io
import json
import re
import threading
from urllib.error import HTTPError

import pytest

from scripts.bootstrap import assets, range_transfer

URL = 'https://api.github.com/repos/MoonshotAI/kimi-code/releases/assets/7?download=1'
REDIRECT = 'https://release-assets.githubusercontent.com/test?signature=fixture'
DATA = b'0123456789abcdef'
SHA = hashlib.sha256(DATA).hexdigest()


class Response(io.BytesIO):
    def __init__(self, content, status, headers=None):
        super().__init__(content)
        self.status = status
        self.headers = headers or {}

    def geturl(self):
        return REDIRECT


def ranged(req):
    start, end = map(int, re.fullmatch(r'bytes=(\d+)-(\d+)', req.get_header('Range')).groups())
    return start, end, Response(DATA[start:end + 1], 206, {'Content-Range': f'bytes {start}-{end}/{len(DATA)}'})


def download(path, expected=SHA):
    return assets.download(URL, path, expected=expected, max_bytes=len(DATA), range_size=3,
                           accept='application/octet-stream')


def test_failed_parallel_batch_resumes_contiguous_prefix(tmp_path, monkeypatch):
    dest = tmp_path / 'archive.zip'
    log = []
    lock = threading.Lock()
    def transfer(req, **kwargs):
        start, _, response = ranged(req)
        with lock: log.append((start, req.full_url))
        if start == 6:
            raise TimeoutError()
        return response
    monkeypatch.setattr(range_transfer.time, 'sleep', lambda _: None)
    monkeypatch.setattr(range_transfer, 'urlopen', transfer)
    with pytest.raises(TimeoutError):
        download(dest)
    assert dest.with_name('archive.zip.part').read_bytes() == DATA[:6]
    assert log.count((6, REDIRECT)) == 3
    assert not dest.exists()
    observed = []
    def resumed(req, **kwargs):
        start, _, response = ranged(req)
        observed.append((start, req.full_url))
        return response
    monkeypatch.setattr(range_transfer, 'urlopen', resumed)
    assert download(dest).read_bytes() == DATA
    assert observed[0] == (6, URL)
    assert all(start >= 6 for start, _ in observed)
    assert json.loads((tmp_path/'archive.zip.source.json').read_text()) == {
        'url': URL, 'bytes': len(DATA), 'sha256': SHA}
    assert not (tmp_path/'archive.zip.part.json').exists()


def test_ignored_range_restarts_at_zero(tmp_path, monkeypatch):
    dest = tmp_path/'a'
    (tmp_path/'a.part').write_bytes(DATA[:4])
    (tmp_path/'a.part.json').write_text(json.dumps({'url': URL, 'expected': SHA, 'algorithm':'sha256'}))
    calls = []
    def ignored(req, **kwargs):
        calls.append(req.get_header('Range'))
        return Response(DATA, 200, {'Content-Length': str(len(DATA))})
    monkeypatch.setattr(range_transfer, 'urlopen', ignored)
    assert download(dest).read_bytes() == DATA
    assert calls == ['bytes=4-6']


def test_server_ignoring_later_ranges_falls_back_once(tmp_path, monkeypatch):
    calls = []
    def ignored(req, **kwargs):
        header = req.get_header('Range')
        calls.append(header)
        return ranged(req)[2] if header == 'bytes=0-2' else Response(DATA, 200)
    monkeypatch.setattr(range_transfer, 'urlopen', ignored)
    assert download(tmp_path/'a').read_bytes() == DATA
    assert calls.count(None) == 1


@pytest.mark.parametrize('kind', ['wrong-offset','wrong-total','oversized-full','bad-sha'])
def test_malformed_or_corrupt_data_never_published(tmp_path, monkeypatch, kind):
    def response(req, **kwargs):
        _, _, result = ranged(req)
        if kind == 'oversized-full':
            return Response(DATA + b'!', 200)
        if kind == 'wrong-total':
            result.headers['Content-Range'] = 'bytes 0-2/99'
        if kind == 'wrong-offset':
            result.headers['Content-Range'] = 'bytes 1-3/16'
        return result
    monkeypatch.setattr(range_transfer, 'urlopen', response)
    path = tmp_path / 'a'
    with pytest.raises(ValueError):
        download(path, '0'*64 if kind == 'bad-sha' else SHA)
    assert not path.exists()
    assert not (tmp_path/'a.source.json').exists()


def test_expired_redirect_renews_from_canonical_asset(tmp_path, monkeypatch):
    renewed = []
    def response(req, **kwargs):
        start, _, result = ranged(req)
        if start == 6:
            if req.full_url == REDIRECT:
                raise HTTPError(REDIRECT, 403, 'expired', {}, io.BytesIO())
            renewed.append(start)
        return result
    monkeypatch.setattr(range_transfer.time, 'sleep', lambda _: None)
    monkeypatch.setattr(range_transfer, 'urlopen', response)
    assert download(tmp_path/'a').read_bytes() == DATA
    assert renewed == [6]
