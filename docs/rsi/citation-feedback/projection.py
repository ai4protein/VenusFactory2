"""Write a private feature matrix and a separately committed answer key for each article.

No title, paragraph, text token, name, article number, source URL or DOI is written.
Only the allocation code receives the identity signatures. Models never see them.
"""
import json
import secrets

from identity import key
from similarity import FEATURES, SCALE, Library
from transport import PRIVATE, digest, need, pack, write

DESIGN = PRIVATE/'features'
ANSWERS = PRIVATE/'keys'


def name(row):
    return key('citation-article/'+row['i'])+'.json'


def files(row):
    paths = []
    for folder in (DESIGN,ANSWERS):
        need(not folder.is_symlink() and folder.resolve().parent==PRIVATE.resolve())
        p = folder/name(row)
        need(not p.is_symlink())
        paths.append(p)
    return tuple(paths)


def numeric(record, meta, citing, refs, anchors):
    """Deterministic row order from candidate identities, independent of citation list position."""
    need(len(refs)==meta['candidates'] and len(anchors)==meta['contexts'])
    order = sorted(refs,key=lambda rid:key('citation-candidates/'+record['i']+'/'+refs[rid].aliases[0]))
    need(len(set(refs[v].aliases[0] for v in order))==len(order))
    lib = Library([refs[rid].words for rid in order],citing)
    pos = {k:i for i,k in enumerate(order)}
    # Compute all similarities without using the identity of a cited title.
    matrix = [lib.score(a.left,a.right) for a in anchors]
    targets = [pos[a.rid] for a in anchors]
    markers = [refs[a.rid].aliases for a in anchors]
    need(len(set(targets))==len(targets)==len({a.paragraph for a in anchors}))
    return dict(meta, matrix=matrix, markers=markers), targets


def save_projection(i, record, meta, citing, refs, anchors):
    status = dict(candidates=meta['candidates'],contexts=meta['contexts'],
                  type='review' if meta['review'] else 'research')
    if not anchors:
        return dict(status,reason='empty')
    design,answers = files(record)
    need(not design.exists() and not answers.exists())
    block,indices = numeric(record,meta,citing,refs,anchors)
    hidden = dict(nonce=secrets.token_hex(32),positions=indices)
    write(answers,hidden)
    write(design,block)
    return dict(status,reason='saved',projection=digest(pack(block)),seal=digest(pack(hidden)))


def read_design(record,receipt):
    design,answers = files(record)
    need(receipt['reason']=='saved' and answers.is_file())
    raw = design.read_bytes()
    need(digest(raw)==receipt['projection'])
    block = json.loads(raw)
    m,n = block['contexts'],block['candidates']
    need(1<=m==receipt['contexts']<=n==receipt['candidates']<=200 and n>=12)
    need(len(block['markers'])==len(block['matrix'])==m)
    need(len(set(a for group in block['markers'] for a in group))==sum(map(len,block['markers'])))
    need(all(group and all(len(tag)==64 for tag in group) for group in block['markers']))
    need(all(len(rows)==n and all(len(row)==len(FEATURES) and
             all(type(x) is int and 0<=x<=SCALE for x in row) for row in rows)
             for rows in block['matrix']))
    return block
