"""Offline reconstruction of the historical exclusion index, without keyword labels."""
import contextlib
import gc
from hashlib import sha256
import json
import os
import re
from collections import Counter
from pathlib import Path
import sys

from transport import HERE, PRIVATE, digest, need, pack, write

OLD = PRIVATE.parent/'lag-validation'
REPORT = HERE/'legacy.json'
BUNDLE = PRIVATE/'legacy-v2'


def offline(event, args):
    if event in {'socket.connect', 'socket.getaddrinfo', 'subprocess.Popen', 'os.system'}:
        raise PermissionError('offline historical inventory')


def mirror(folder, public):
    base = OLD/folder
    files = sorted(base.glob('*.py'))
    need(files and all(not p.is_symlink() and
                       (HERE.parent/public/p.name).read_bytes() == p.read_bytes() for p in files))
    return {p.name:digest(p.read_bytes()) for p in files}


def raw_history():
    mirrors = dict(words=mirror('author_words','keyword-choice'),
                   reviews=mirror('review_catalogue','review-decisions/collection'))
    with contextlib.chdir(OLD/'author_words'):
        sys.path.insert(0, str(Path.cwd()))
        import blind_collect as b
        import commitments as c
        _, sources = b.eligible()
        counts = c.snapshot(sources)
        need(counts == json.loads(c.PUBLIC.read_bytes()))
        need(all((HERE.parent/'keyword-choice'/p.name).read_bytes() == p.read_bytes()
                 for p in (c.PUBLIC, b.PUBLIC, b.HERE/'inventory.json')))
        print('committed histories verified', flush=True)
        ids, titles, dois, probes = sources
        numbers = set().union(*ids)
        cells, _ = b.roster.census(False)
        for values in cells.values():
            numbers.update(values)
        seen = b.collect(False)
        for topic, year, row in seen.values():
            if row['title']:
                titles.add(bytes.fromhex(row['title']))
            dois.update(row['dois'])
            numbers.update(row['links'])
        summary = dict(sources=counts, scripts=digest(pack(mirrors)),
                       incoming=sum(map(len, cells.values())), projections=len(seen),
                       receipts=digest(b.PUBLIC.read_bytes()))
    return numbers, titles, dois, probes, summary


def label_for(v):
    if re.fullmatch('[1-9][0-9]{0,8}', v):
        return 'med'
    if re.fullmatch('PMC[1-9][0-9]*', v, re.I):
        return 'pmc'
    if re.fullmatch('[0-9a-fA-F]{64}', v):
        return 'signature'
    if re.fullmatch('10[.][0-9]+/.+', v):
        return 'doi'
    return 'other'


def export(label, items, rebuild):
    size = 0
    h = sha256()
    path = BUNDLE/(label+'.dat')
    need(not path.is_symlink())
    with path.open('xb' if rebuild else 'rb') as f:
        for v in sorted(items):
            if label == 'numbers':
                need(v.isascii() and '\n' not in v and '\r' not in v)
                raw = v.encode() + b'\n'
            else:
                raw = v if isinstance(v, bytes) else bytes.fromhex(v)
                need(len(raw) == 32)
            h.update(raw)
            if rebuild:
                f.write(raw)
            else:
                need(f.read(len(raw)) == raw)
            size += len(raw)
        if rebuild:
            f.flush()
            os.fsync(f.fileno())
        else:
            need(f.read(1) == b'')
    return dict(n=len(items), size=size, sha256=h.hexdigest())


def audit(rebuild=False):
    sys.addaudithook(offline)
    need(not PRIVATE.is_symlink() and not BUNDLE.is_symlink())
    numbers, titles, dois, probes, summary = raw_history()
    summary['kinds'] = dict(Counter(map(label_for, numbers)))
    print('identifier types', summary['kinds'], flush=True)
    gc.collect()
    if rebuild:
        BUNDLE.mkdir()
    parts = dict(numbers=numbers, titles=titles, dois=dois, probes=probes)
    summary['lookup'] = {k:export(k,v,rebuild) for k,v in parts.items()}
    if rebuild:
        write(REPORT, summary)
    need(pack(summary) == REPORT.read_bytes())
    print('verified combined inventory', {k:len(v) for k,v in parts.items()})


if __name__ == '__main__':
    need(sys.argv[1:] in (['--build'], ['--audit']))
    audit(sys.argv[1:] == ['--build'])
