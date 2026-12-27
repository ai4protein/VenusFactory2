"""Count-only bound for a new bibliographic endpoint. Never request IDs."""
from pathlib import Path
from hashlib import sha256
from urllib.parse import urlencode
from urllib.request import Request,urlopen
from http.client import IncompleteRead
from datetime import datetime,timezone
import json,re,sys,time

HERE=Path(__file__).resolve().parent
PLAN="95fb8992372f3f55540fbd574bb60f69e5404f4db8d52912758b4532c85edfc2"
HOST="https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
TERMS=(("antibody","antibodies"),("enzyme","enzymes"),("peptide","peptides"))
YEARS=(2017,2018,2019,2021)
LOG=HERE/"frame_attempts.jsonl"
OUT=HERE/"frame_counts.json"

def need(ok,reason):
    if not ok:raise ValueError(reason)

def digest(raw):
    return sha256(raw).hexdigest()

def wire(data):
    return (json.dumps(data,sort_keys=True,separators=(",",":"))+"\n").encode()

def query(fields,years):
    need(fields in TERMS and (years==YEARS or years in [(i,) for i in YEARS]),"locked frame")
    year="("+" OR ".join(str(y)+"[dp]" for y in years)+")"
    key="("+" OR ".join(n+"[ti]" for n in fields)+")"
    return (key+" AND english[la] AND journal article[pt] AND hasabstract AND haskeyword AND "+
            year+" NOT (protein[ti] OR proteins[ti])")

def requests():
    for names in TERMS:
        for years in [*((t,) for t in YEARS),YEARS]:
            text=query(names,years)
            link=HOST+"?"+urlencode(dict(db="pubmed",tool="VenusFactory2Bibliometrics",
                                         term=text,retmode="json",retmax="0"))
            yield names[0],years[0] if len(years)==1 else "union",text,link

def project(raw):
    doc=json.loads(raw)
    need("error" not in doc,"search service")
    search=doc["esearchresult"]
    need(search["idlist"]==[] and int(search["retmax"])==0,"identifier in count response")
    warnings={k:sum(bool(v) for v in search.get(k,{}).values()) for k in ("warninglist","errorlist")}
    warnings["error"]=int("ERROR" in search or "error" in search)
    translated=search.get("querytranslation","")
    need(isinstance(translated,str) and len(translated)<6000,"translation")
    # Only group-level terms and publication years. No results or identifiers.
    return dict(total=int(search["count"]),translation=translated,flags=warnings)

def audit(row):
    need(not any(row["flags"].values()) and row["total"]>=0,"search warnings")
    text=row["translation"].lower()
    need(all(k in text for k in ("protein","english","journal article","haskeyword","hasabstract","title")),
         "search filters")
    from word_syntax import check
    check(row)
    return row["total"]

def request(name,year,query,url,events,live):
    h=digest(url.encode())
    prior=[e for e in events if e["url_digest"]==h]
    for i,e in enumerate(prior):
        need(e["attempt"]==i+1 and e["plan"]==PLAN and e["query"]==query and
             e["topic"]==name and e["year"]==year,"history")
        if "total" in e:
            need(i+1==len(prior),"repeated result")
            return audit(e)
    need(live,"missing response")
    for i in range(len(prior),4):
        time.sleep([1,6,12,30][i])
        row=dict(plan=PLAN,url_digest=h,topic=name,year=year,query=query,
                 utc=datetime.now(timezone.utc).isoformat(),attempt=i+1)
        try:
            with urlopen(Request(url,headers={"User-Agent":"VenusFactory2Bibliometrics/1"}),timeout=65) as r:
                need(r.url==url and r.status==200,"response")
                raw=r.read(200001)
                row.update(status=r.status,body=digest(raw),size=len(raw))
            need(len(raw)<=200000,"size")
            row.update(project(raw))
            return audit(row)
        except (OSError,IncompleteRead,ValueError,KeyError) as e:
            row.update(failure=type(e).__name__,code=getattr(e,"code",None))
            if "body" in row or row["code"] in (400,401,403,404,429):raise
        finally:
            with LOG.open("ab") as f:f.write(wire(row))
    raise RuntimeError("exhausted")

def run(live):
    need(digest((HERE/"COUNT.md").read_bytes().replace(b"\r\n",b"\n"))==PLAN,"plan")
    need(not LOG.is_symlink() and not OUT.is_symlink(),"path")
    if live:
        # The review metadata client must have finished before another starts.
        prior=HERE.parent/"review_catalogue"
        need((prior/"identity_recheck.json").is_file(),"earlier study unresolved")
    old=[json.loads(line) for line in LOG.read_bytes().splitlines()] if LOG.is_file() else []
    info={term[0]:{} for term in TERMS}
    for name,year,q,url in requests():
        info[name][str(year)]=request(name,year,q,url,old,live)
    data=LOG.read_bytes()
    events=list(map(json.loads,data.splitlines()))
    need(len({e["url_digest"] for e in events})==15 and sum("total" in e for e in events)==15,"coverage")
    for row in info.values():
        counts=[row[str(y)] for y in YEARS]
        need(max(counts)<=row["union"]<=sum(counts),"union")
    record=dict(plan=PLAN,topics=info,minimum=4000,large_enough=all(x["union"]>=4000 for x in info.values()),
                attempts=len(events),ledger=digest(data))
    if live and not OUT.exists():
        with OUT.open("xb") as f:f.write(wire(record))
    need(OUT.read_bytes()==wire(record),"snapshot")
    print(record)

if __name__=="__main__":
    need(sys.argv[1:] in (["--count"],["--verify"]),"mode")
    run(sys.argv[1]=="--count")
