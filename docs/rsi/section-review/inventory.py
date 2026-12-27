"""Explore catalogue coverage only. No results or identifiers requested."""
from datetime import datetime,UTC
from urllib.parse import urlencode
from urllib.request import Request,build_opener,HTTPRedirectHandler
import json,hashlib,time
from pathlib import Path

NLM="https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
EBI="https://www.ebi.ac.uk/europepmc/webservices/rest/search"
PAUSE=1.0


def sha(data):
    return hashlib.sha256(data).hexdigest()


class Fixed(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise ValueError("Unplanned redirect")


def record(**data):
    data["utc"]=datetime.now(UTC).isoformat()
    with Path("inventory.jsonl").open("a",encoding="utf8",newline="\n") as f:
        print(json.dumps(data,sort_keys=True),file=f)
    print(data,flush=True)


def query(url,params,name,func):
    qs=url+"?"+urlencode(params)
    record(state="start",kind=name,address=sha(qs.encode()))
    info={}
    try:
        time.sleep(PAUSE)
        with build_opener(Fixed()).open(Request(qs,headers={"User-Agent":"AbstractRoleStudy/1.0"}),timeout=30) as r:
            if r.status!=200 or r.url!=qs:
                raise ValueError("HTTP")
            data=r.read(2000001)
            info["bytes"]=len(data)
            info["digest"]=sha(data)
            if len(data)>2000000:
                raise ValueError("Limit")
            result=func(data)
            record(state="pass",kind=name,**info,**result)
    except Exception as exc:
        record(state="fail",kind=name,error=type(exc).__name__,code=getattr(exc,"code",None),**info)


def nlm(raw):
    result=json.loads(raw)["esearchresult"]
    if result.get("errorlist") or result.get("warninglist"):
        return dict(count=int(result["count"]),warnings=sorted(result.get("warninglist",{})),
                    errors=sorted(result.get("errorlist",{})))
    return dict(count=int(result["count"]))


def ebi(raw):
    result=json.loads(raw)
    return dict(count=int(result["hitCount"]))


if __name__=="__main__":
    for name,tag in [("ti","Title"),("ab","Title/Abstract")]:
        term=f'("protein"[{tag}] OR "proteins"[{tag}]) AND hasstructuredabstract AND english[lang] AND 2026/01/01:2026/09/30[crdt] AND 2026[dp]'
        query(NLM+"esearch.fcgi",dict(db="pubmed",term=term,retmax=0,retmode="json"),"nlm-"+name,nlm)
    q='SRC:MED AND (TITLE_ABS:protein OR TITLE_ABS:proteins) AND FIRST_PDATE:[2026-01-01 TO 2026-09-30] AND FIRST_IDATE:[2026-01-01 TO 2026-09-30] AND HAS_ABSTRACT:Y AND LANG:eng'
    query(EBI,dict(query=q,format="json",pageSize=1,resultType="idlist"),"ebi",ebi)
