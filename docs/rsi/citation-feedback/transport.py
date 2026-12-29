"""An auditable single-client reader for the Europe PMC public service."""
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import time
from urllib import error, parse, request

HERE = Path(__file__).resolve().parent
PRIVATE = HERE.parents[3] / 'citation-feedback-input'
API = 'https://www.ebi.ac.uk/europepmc/webservices/rest/'


def need(ok, reason='integrity'):
    if not ok:
        raise ValueError(reason)


def digest(data):
    return sha256(data).hexdigest()


def pack(obj):
    return (json.dumps(obj, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


def write(path, obj):
    with path.open('xb') as handle:
        handle.write(pack(obj))
        handle.flush()
        os.fsync(handle.fileno())


def lines(path):
    if not path.exists():
        return []
    need(path.is_file() and not path.is_symlink())
    data = path.read_bytes()
    rows = [json.loads(x) for x in data.splitlines()]
    need(b''.join(map(pack, rows)) == data)
    return rows


def append(path, row):
    need(not path.is_symlink())
    with path.open('ab') as handle:
        handle.write(pack(row))
        handle.flush()
        os.fsync(handle.fileno())


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds')


def address(params):
    return 'search?' + parse.urlencode(params)


class RefuseRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError('unexpected redirect')


class Client:
    def __init__(self, path):
        self.path = path
        self.opener = request.build_opener(RefuseRedirect)
        self.next_start = time.monotonic() + .65
        self.attempts = {}
        self.denial = False
        pending = None
        for row in lines(path):
            q = row['query']
            if row['event'] == 'start':
                need(pending is None)
                expected = self.attempts.get(q, 0) + 1
                need(row['attempt'] == expected <= 3)
                self.attempts[q] = expected
                pending = q
            else:
                need(q == pending and row['event'] in ('ok', 'failed', 'interrupted'))
                need(row['attempt'] == self.attempts[q])
                pending = None
                self.denial |= row.get('status') in (401, 403, 429)
        if pending is not None:
            self._log('interrupted', pending)

    def _log(self, event, key, **extra):
        append(self.path, dict(event=event, query=key, attempt=self.attempts[key],
                               utc=stamp(), **extra))

    def get(self, suffix, limit=8*1024**2):
        need(suffix.startswith('search?') or re.fullmatch(r'PMC[1-9][0-9]+/fullTextXML', suffix))
        url = API + suffix
        q = digest(url.encode())
        need(not self.denial, 'previous denial')
        while self.attempts.get(q, 0) < 3:
            self.attempts[q] = self.attempts.get(q, 0) + 1
            time.sleep(max(0, self.next_start - time.monotonic()))
            self._log('start', q)
            self.next_start = time.monotonic() + .65
            req = request.Request(url, headers={'User-Agent':'VenusFactory2-CitationResearch/1.0',
                                                'Accept-Encoding':'identity'})
            try:
                with self.opener.open(req, timeout=45) as r:
                    need(r.status == 200 and r.geturl() == url)
                    data = r.read(limit+1)
                    need(0 < len(data) <= limit, 'response size')
            except Exception as exc:
                code = getattr(exc, 'code', None)
                if isinstance(exc, error.HTTPError):
                    exc.close()
                self._log('failed', q, error=type(exc).__name__, status=code)
                self.denial |= code in (401, 403, 429)
                if self.denial or code in (400, 404, 410) or self.attempts[q] == 3:
                    raise
                time.sleep(2**self.attempts[q])
                continue
            self._log('ok', q, size=len(data), digest=digest(data))
            return data
        raise ValueError('exhausted transport')
