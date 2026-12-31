"""Count disjoint bibliographic strata. Read no articles, assignments or answers."""
import json
import sys
from urllib.parse import urlencode

import abstracts
import catalogue as c
import frame
from catalogue import HERE, need, new, read, sha, pack

BASE = c.QUERY.split(" AND (TITLE:")[0]
DATE = ("FIRST_PDATE:[2026-01-01 TO 2026-01-31] OR "
        "FIRST_PDATE:[2026-08-01 TO 2026-12-31]")
PROTEIN = '(TITLE_ABS:"protein" OR TITLE_ABS:"proteins")'
TOPIC = '(TITLE:"protein" OR TITLE:"proteins")'
PANEL = ("residual","proteomics","classes")
MAX = 3000
SOURCES = ("SCOPE.md","scope.py","test_scope.py","abstracts.json","abstracts.lock","frame.json",
           "catalogue.py","frame.py","abstracts.py")
PAST = ("return-learning/DESIGN.md","section-review/catalogue.py","section-review/pilot.py",
        "section-review/transfer/acquire.py","program-audits/collect.py","program-audits/ranged.py")
LOCK = HERE/"scope.lock"
TRACE = HERE/"scope.jsonl"
REPORT = HERE/"scope.json"


def any_term(field,terms):
    return "("+" OR ".join(f'{field}:"{v}"' for v in terms.split())+")"


OMICS = any_term("TITLE_ABS","proteome proteomes proteomic proteomics")
CLASSES = any_term("TITLE","peptide peptides enzyme enzymes antibody antibodies")


def query(panel):
    need(panel in PANEL)
    start=BASE+" AND PUB_YEAR:2026 AND "
    if panel=="residual":
        return start+'FIRST_PDATE:[2026-01-01 TO 2026-12-31] AND '+TOPIC+' AND NOT TITLE_ABS:"protein"'
    topic=OMICS if panel=="proteomics" else CLASSES+" AND NOT "+OMICS
    return start+f"({DATE}) AND {topic} AND NOT {PROTEIN}"


def search(panel,cursor=None):
    q=dict(query=query(panel),format="json",resultType="idlist",pageSize=1)
    if cursor is not None:
        need(panel!="residual" and type(cursor) is str and 0<len(cursor)<=2048)
        q.update(resultType="lite",pageSize=frame.WIDTH,cursorMark=cursor)
    return "search?"+urlencode(q)


def method():
    need(sha(read(abstracts.REPORT))=="5d48fcb2d310eac04de5ce84a0df91917358515251788c57e733c7743a63b420")
    need(sha(read(frame.REPORT))=="89d863bb3d85a762cd61de637e052cb6002b832d3c58c268743c72a2dd8ba1ed")
    return dict(files=c.hashes(SOURCES),past={k:sha(read(HERE.parent/k)) for k in PAST},
                queries=list(map(query,PANEL)),order=list(PANEL),limit=MAX,service=c.API)


def count(raw,panel):
    obj=json.loads(raw)
    n=obj["hitCount"]
    req=obj["request"]
    need(type(n) is int and 0<=n<=100000 and not obj.get("errorMessage"))
    need(req["queryString"]==query(panel) and req["resultType"].lower()=="idlist")
    need(len(obj.get("resultList",{}).get("result",[]))==int(n>0))
    return n


def collect(pin):
    need(not REPORT.exists())
    s=c.Session(TRACE)
    try:
        s.note("plan",digest=pin)
        for i,panel in enumerate(PANEL):
            n=count(s.obtain(search(panel),f"scope-{i}",limit=32768),panel)
            s.note("count",group=panel,records=n)
            print(panel,n,flush=True)
        s.note("complete")
    except BaseException as exc:
        s.note("interrupted",error=type(exc).__name__)
        raise RuntimeError(type(exc).__name__) from None
    finally:
        s.close()


def follow(ns):
    need(set(ns)==set(PANEL) and all(type(n) is int and 0<=n<=100000 for n in ns.values()))
    return [k for k in PANEL[1:] if 0<ns[k]<=MAX]


def verify(pin,build=False):
    need(read(LOCK)==pack(method()) and sha(read(LOCK))==pin)
    logs=frame.events(read(TRACE),pin)
    summary={}
    for i,panel in enumerate(PANEL):
        frame.receive(logs,f"scope-{i}",limit=32768)
        value=next(logs)
        need(value["event"]=="count" and value["group"]==panel)
        summary[panel]=value["records"]
    need(next(logs,None) is None)
    result=dict(plan=pin,counts=summary,ledger=sha(read(TRACE)),metadata=follow(summary))
    if build:
        new(REPORT,result)
    need(read(REPORT)==pack(result))
    print("scope",summary,"metadata",result["metadata"],"digest",sha(read(REPORT)))
    return result


def main(args):
    if args==["--plan"]:
        need(not (REPORT.exists() or TRACE.exists()))
        new(LOCK,method())
        print("plan",sha(read(LOCK)))
        return
    need(len(args)==2 and args[0] in ("--collect","--verify"))
    need(read(LOCK)==pack(method()) and sha(read(LOCK))==args[1])
    if args[0]=="--collect":
        collect(args[1])
    verify(args[1],args[0]=="--collect")


if __name__=="__main__":
    main(sys.argv[1:])
