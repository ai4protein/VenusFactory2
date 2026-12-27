"""Process-level compatibility for PubMed book records returned by the same query."""
from contextlib import contextmanager
from pathlib import Path
from xml.etree import ElementTree as ET
import re,sys,json
import lookup as w
import recheck as r
from lookup import need,normalize,digest,key

BOOK="3fac83ebb1d847f20ce731240412b6e216def9da67e0697366fcc2c9c284b147"
EXPECTED="25f04e7231d0b3ed74deb4247fa86a1b9590c5c0f86767ada995f1c84286d798"
FAILED="4f7e92639a4e19b78e9b97cd375b9410f36249c1a70b513fc4d0796715c85a5a"
original=w.decode
expanded=r.decode

def record(node):
    pmid=node.findtext("BookDocument/PMID")
    need(pmid and re.fullmatch("[1-9][0-9]{0,9}",pmid),"book identifier")
    t=node.find("BookDocument/ArticleTitle")
    h=key(normalize("".join(t.itertext()))) if t is not None else None
    dois=set()
    for n in node.findall(".//ArticleIdList/ArticleId[@IdType='doi']"):
        d=re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)","",(n.text or "").strip().casefold())
        if d:dois.add(key(d))
    return dict(pmid=pmid,title=h,dois=sorted(dois),year=0,links=True)

def decode(kind,ids,raw,extra=False):
    if kind=="esearch":
        return (expanded if extra else original)(kind,ids,raw)
    target=key(w.request(kind,ids))
    if target==FAILED:
        need(digest(raw)==EXPECTED,"changed failed response")
    tree=ET.fromstring(raw)
    need(tree.tag=="PubmedArticleSet" and all(a.tag in ("PubmedArticle","PubmedBookArticle") for a in tree),
         "not journal articles")
    rows=[]
    books=0
    for a in tree:
        if a.tag=="PubmedArticle":
            row=w.project_paper(a)
            if extra:row.update(r.extra_version(a))
        else:
            row=record(a)
            books+=1
            if extra:row.update(marked=True,neighbors=[])
        rows.append(row)
    need(len(rows)==len(ids) and {x["pmid"] for x in rows}==set(ids),"incomplete metadata")
    if target==FAILED:need(books>0,"unknown cause")
    if books:print("non-journal",books,"matching original",target==FAILED,flush=True)
    return sorted(rows,key=lambda x:int(x["pmid"]))

@contextmanager
def adapter():
    need(digest(Path("BOOK.md").read_bytes())==BOOK,"compatibility protocol")
    need(w.decode is original and r.decode is expanded,"modified decoder")
    try:
        w.decode=decode
        r.decode=lambda kind,parts,raw:decode(kind,parts,raw,True)
        yield
    finally:
        w.decode=original
        r.decode=expanded

def main():
    hits=[x for x in map(json.loads,w.LOG.read_bytes().splitlines()) if x["query"]==FAILED]
    need(hits and hits[0]["response"]==EXPECTED and hits[0]["mismatch"]=="not journal articles","failure")
    need(sys.argv[1:] in (["--resume"],["--second"]),"mode")
    with adapter():
        if sys.argv[1]=="--resume":
            w.collect(True)
        else:
            r.fetch()

if __name__=="__main__":
    try:main()
    except Exception as e:
        print(type(e).__name__,str(e) if type(e) in (ValueError,RuntimeError) else "",flush=True)
        raise SystemExit(1)
