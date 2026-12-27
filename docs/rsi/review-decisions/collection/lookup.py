"""Batched bibliographic ID resolution. No scoring, article text or label exports."""
from datetime import datetime,timezone
from http.client import IncompleteRead
from urllib.parse import urlencode
from urllib.request import Request,urlopen
from urllib.error import HTTPError
import json,re,sys,time,subprocess
from pathlib import Path
import xml.etree.ElementTree as ET
from prepare_identity import check, key, normalize, wire, write, digest, need, PRIVATE, TERMS, PUBLIC, IDENTITY

HOST="https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
CACHE=PRIVATE/"identifiers"
LOG=Path("identity_attempts.jsonl")
CAP=180

def request(kind,parts):
    root=HOST+kind+".fcgi?"
    base={"db":"pubmed","tool":"VenusFactory2Bibliometrics"}
    if kind=="esearch":
        qs=[]
        for words in parts:
            need(3<=len(words)<=6 and all(re.fullmatch("[a-z]{3,30}",w) for w in words),"title tokens")
            qs.append("("+" AND ".join(w+"[ti]" for w in words)+")")
        need(1<=len(qs)<=12,"batch size")
        return root+urlencode(dict(**base,retmode="json",retmax=CAP,term=" OR ".join(qs)))
    need(kind=="efetch" and 1<=len(parts)<=CAP and
         all(re.fullmatch("[1-9][0-9]{0,9}",v) for v in parts),"batch ids")
    return root+urlencode(dict(**base,retmode="xml",id=",".join(parts)))

def batches(items):
    buf=[]
    for k in sorted(items):
        if buf and (len(buf)==12 or len(request("esearch",[items[i] for i in buf+[k]]))>1850):
            yield buf
            buf=[]
        buf.append(k)
    if buf:yield buf

def project_paper(article):
    c=article.find("MedlineCitation")
    need(c is not None,"citation")
    pmid=c.findtext("PMID")
    need(pmid and re.fullmatch("[1-9][0-9]{0,9}",pmid),"PMID")
    node=c.find("Article/ArticleTitle")
    title=normalize("".join(node.itertext())) if node is not None else ""
    dois=set()
    for field in (article.findall("PubmedData/ArticleIdList/ArticleId[@IdType='doi']")+
                  c.findall("Article/ELocationID[@EIdType='doi']")):
        d=re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)","",(field.text or "").strip().casefold())
        if d:dois.add(key(d))
    pub=c.find("Article/Journal/JournalIssue/PubDate")
    year=0
    if pub is not None:
        y=pub.findtext("Year") or pub.findtext("MedlineDate") or ""
        if re.match(r"(?:18|19|20)[0-9]{2}\b",y):
            year=int(y[:4])
    linked=(bool(c.findall("CommentsCorrectionsList/CommentsCorrections")) or
            c.find("PMID").get("Version","1")!="1" or c.find("Article").get("Version") is not None)
    return dict(pmid=pmid,title=key(title),dois=sorted(dois),year=year,links=linked)

def decode(kind,query,raw):
    if kind=="esearch":
        found=json.loads(raw)["esearchresult"]
        warnings=found.get("errorlist",{})
        need(not any(k in found for k in ("ERROR","error")) and
             not any(v for k,v in warnings.items() if k!="phrasesnotfound"),"query errors")
        ids=found["idlist"]
        count=int(found["count"])
        need(len(set(ids))==len(ids)==min(count,CAP) and all(re.fullmatch("[1-9][0-9]{0,9}",x) for x in ids),"identifiers")
        return dict(total=count,ids=sorted(ids,key=int),missing_terms=len(warnings.get("phrasesnotfound",[])))
    tree=ET.fromstring(raw)
    need(tree.tag=="PubmedArticleSet" and all(k.tag=="PubmedArticle" for k in tree),"not journal articles")
    rows=[project_paper(a) for a in tree]
    need(len(rows)==len(query) and {x["pmid"] for x in rows}==set(query),"incomplete metadata")
    return sorted(rows,key=lambda x:int(x["pmid"]))

def log(r):
    with LOG.open("ab") as f:
        f.write(wire(r))

def inputs():
    base=check()
    pre=json.loads(PUBLIC.read_bytes())
    need(pre["plan"]==IDENTITY and pre["before"]==digest(wire(base)) and pre["screen"]["eligible"]>=70,"blocked")
    raw=TERMS.read_bytes()
    need(pre["requests"]==digest(raw),"unverified requests")
    data=json.loads(raw)
    need(len(data["queries"])==pre["screen"]["unique"],"count")
    return pre,data

def loadlog():
    events={}
    if LOG.is_file():
        for row in map(json.loads,LOG.read_bytes().splitlines()):
            need(row["plan"]==IDENTITY,"log version")
            events.setdefault(row["query"],[]).append(row)
    return events

def retrieve(url,client,event):
    if client=="urllib":
        req=Request(url,headers={"User-Agent":"VenusFactory2Bibliometrics/1"})
        with urlopen(req,timeout=65) as resp:
            event.update(status=resp.status)
            need(resp.url.startswith(HOST),"unexpected redirect")
            return resp.read(33554433)
    proc=subprocess.run(["curl.exe","--max-time","70","--silent","--show-error","--proto","=https",
                         "--fail","--user-agent","VenusFactory2Bibliometrics/1","--write-out",
                         "%{http_code}",url],stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=80)
    if len(proc.stdout)>=3 and proc.stdout[-3:].isdigit():
        event["status"]=int(proc.stdout[-3:])
    if proc.returncode or event.get("status")!=200:
        raise ConnectionError("curl transfer")
    return proc.stdout[:-3]

def get(kind,parts,events,live):
    url=request(kind,parts)
    need(kind!="esearch" or len(url)<=1850,"query length")
    token=key(url)
    path=CACHE/(token+".json")
    prior=events.setdefault(token,[])
    if path.is_file():
        data=path.read_bytes()
        need(not path.is_symlink() and prior and prior[-1]["saved"]==digest(data),"changed response")
        return json.loads(data)
    need(live and not any("saved" in r for r in prior),"missing receipt")
    for i in range(len(prior),4):
        time.sleep([0.8,5,12,30][i])
        client="curl" if sys.platform=="win32" and i in [1,3] else "urllib"
        r=dict(plan=IDENTITY,kind=kind,attempt=i+1,client=client,query=token,requested=len(parts),
               utc=datetime.now(timezone.utc).isoformat())
        try:
            raw=retrieve(url,client,r)
            r.update(response=digest(raw),bytes=len(raw))
            need(len(raw)<=33554432,"excess size")
            obj=decode(kind,parts,raw)
            write(path,obj)
            r.update(saved=digest(wire(obj)),returned=len(obj) if kind=="efetch" else obj["total"])
            return obj
        except (OSError,ValueError,TypeError,KeyError,AttributeError,IncompleteRead,ET.ParseError,subprocess.TimeoutExpired) as e:
            r.update(failure=type(e).__name__,status=getattr(e,"code",r.get("status")))
            if isinstance(e,ValueError) and str(e) in ("incomplete metadata","not journal articles","query errors","identifiers"):
                r.update(mismatch=str(e))
            if r.get("status") in (400,401,403,404,429) or "mismatch" in r:
                raise RuntimeError("request or schema requires review") from None
        finally:
            prior.append(r)
            log(r)
    raise RuntimeError("incomplete search")

def identify(batch,queries,events,live,lookups,roster):
    obj=get("esearch",[queries[k] for k in batch],events,live)
    if obj["total"]>CAP:
        if len(batch)==1:
            lookups[batch[0]]=None
            return
        mid=len(batch)//2
        for half in (batch[:mid],batch[mid:]):
            identify(half,queries,events,live,lookups,roster)
    else:
        for k in batch:
            lookups[k]=obj["ids"]
        roster.update(obj["ids"])

def collect(live=False,limit=None):
    pre,data=inputs()
    if live:CACHE.mkdir(mode=0o700,exist_ok=True)
    need(CACHE.is_dir() and not CACHE.is_symlink(),"cache")
    events=loadlog()
    groups=list(batches(data["queries"]))
    print("groups",len(groups),"distinct",len(data["queries"]),flush=True)
    lookups={}
    roster=set()
    for i,batch in enumerate(groups,1):
        identify(batch,data["queries"],events,live,lookups,roster)
        if live and (i==1 or i%25==0):
            print("searched",i,"identifiers",len(roster),flush=True)
        if limit and i>=limit:
            return
    need(set(data["queries"])==set(lookups),"lookup coverage")
    ids=sorted(roster,key=int)
    rows=[]
    for j in range(0,len(ids),CAP):
        rows.extend(get("efetch",ids[j:j+CAP],events,live))
        if live and (j//CAP)%10==0:
            print("verified",len(rows),flush=True)
    need(len(rows)==len(roster)==len({r["pmid"] for r in rows}),"metadata coverage")
    summary=dict(identity=IDENTITY,plan=pre["requests"],groups=len(groups),
                 queries=len(lookups),overfull=sum(v is None for v in lookups.values()),
                 identifiers=len(rows),responses=len(events),attempts=sum(len(v) for v in events.values()),
                 audit=digest(LOG.read_bytes()),pools=digest(wire(lookups)),projected=digest(wire(rows)))
    if live:write(Path("id_inventory.json"),summary)
    else:need(json.loads(Path("id_inventory.json").read_bytes())==summary,"changed retrieval")
    print(summary)
    return data,lookups,rows

if __name__=="__main__":
    need(sys.argv[1:] in (["--first"],["--run"],["--check"]),"mode")
    try:
        collect(sys.argv[1]!="--check",1 if sys.argv[1]=="--first" else None)
    except Exception as e:
        print("incomplete",type(e).__name__,flush=True)
        raise SystemExit(1)
