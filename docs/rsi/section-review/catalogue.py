"""Coverage from public PubMed. No source documents on disk."""
from calendar import monthrange
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime
import gzip
import io
import json
from pathlib import Path
import re
import time
from urllib.parse import urlencode
from urllib.request import Request, build_opener
import xml.etree.ElementTree as ET
from inventory import sha, Fixed, NLM

PIN = "278a2e03315d95817b9a7eb01adcc80c844863d7868218c19c02ec8415a8fcfa"
MONTHS = (1, 2)
LIMIT = 32 * 1024 * 1024
LOG = Path("history.jsonl")
LABELS = {"BACKGROUND","OBJECTIVE","METHODS","RESULTS","CONCLUSIONS"}
MENTION = re.compile(r"\bproteins?\b", re.I)
HEADING = re.compile(r"^\s*(?:aims?|background|objectives?|methods?|results?|conclusions?|"
                     r"design|purpose|introduction|findings|discussion|materials? and methods?)"
                     r"\s*[:.\-\u2013\u2014]", re.I)


def need(ok):
    if not ok:
        raise ValueError("Validation failed")


def wire(val):
    return (json.dumps(val, sort_keys=True, separators=(",",":"),allow_nan=False)+"\n").encode()


def stamp(event, **values):
    now = datetime.now(UTC).isoformat()
    with LOG.open("ab") as f:
        f.write(wire(dict(event=event,utc=now,**values)))


def get(api, params, convert):
    address=NLM+api+".fcgi?"+urlencode(dict(db="pubmed",tool="ReviewFormatResearch",**params))
    key=sha(address.encode())
    for n in range(1,4):
        time.sleep(1 if n==1 else 3**(n-1))
        stamp("attempt",address=key,api=api,n=n)
        meta={}
        try:
            req=Request(address,headers={"User-Agent":"ReviewFormatResearch/1.0","Accept-Encoding":"gzip"})
            with build_opener(Fixed()).open(req,timeout=60) as response:
                need(response.status==200 and response.url==address)
                raw=response.read(LIMIT+1)
                need(len(raw)<=LIMIT)
                if response.headers.get("Content-Encoding","").lower()=="gzip":
                    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as zipped:
                        raw=zipped.read(LIMIT+1)
                    need(len(raw)<=LIMIT)
                meta.update(response=sha(raw),size=len(raw))
            item=convert(raw)
            stamp("pass",address=key,n=n,**meta)
            return item
        except Exception as exc:
            code=getattr(exc,"code",None)
            stamp("failure",address=key,n=n,error=type(exc).__name__,status=code,**meta)
            if n==3 or not (code in (429,500,502,503,504) or
                    (code is None and isinstance(exc,(OSError,TimeoutError)))):
                raise


def find(month):
    need(month in MONTHS)
    end=monthrange(2026,month)[1]
    term=('("protein"[Title/Abstract] OR "proteins"[Title/Abstract]) AND hasstructuredabstract '
          f'AND english[lang] AND 2026/{month:02d}/01:2026/{month:02d}/{end:02d}[crdt] AND 2026[dp]')
    def parse(raw):
        out=json.loads(raw)["esearchresult"]
        ids=out["idlist"]
        need(len(ids)==int(out["count"])==len(set(ids)) and 0<len(ids)<9999)
        need(not out.get("errorlist") and not out.get("warninglist"))
        need(all(x.isdecimal() and len(x)<=10 for x in ids))
        return tuple(sorted(ids,key=int))
    return get("esearch",dict(term=term,retmax=9999,retmode="json"),parse)


def text(element):
    return "" if element is None else " ".join("".join(element.itertext()).split())


def normalize(value):
    return " ".join(re.findall(r"[^\W_]+",value.casefold()))


def token(value):
    return sha(value.encode())


def collision_keys(p):
    article=p.find("./MedlineCitation/Article")
    keys=[("id",text(p.find("MedlineCitation/PMID")))]
    if article is None:
        return keys
    title=normalize(text(article.find("ArticleTitle")))
    body=normalize(" ".join(text(i) for i in article.findall("Abstract/AbstractText")))
    doi=[text(v).strip().casefold() for v in p.findall('./PubmedData/ArticleIdList/ArticleId[@IdType="doi"]')]
    if title:
        keys.append(("title",token(title)))
    if body:
        keys.append(("body",token(re.sub(r"\d+","#",body))))
    keys.extend(("doi",token(d)) for d in set(doi) if d)
    return keys


@dataclass(frozen=True)
class Entry:
    month:int
    day:int
    journal:str
    rank:str
    projection:tuple


def decide(p,month,projection):
    article=p.find("./MedlineCitation/Article")
    if article is None or not text(article.find("ArticleTitle")):
        return "title",None
    if [text(i) for i in article.findall("Language")]!=["eng"]:
        return "language",None
    j=text(p.find("MedlineCitation/MedlineJournalInfo/ISSNLinking"))
    if not re.fullmatch(r"[0-9]{4}-[0-9]{3}[0-9X]",j):
        return "journal",None
    dates=p.findall('PubmedData/History/PubMedPubDate[@PubStatus="entrez"]')
    if len(dates)!=1:
        return "missing_creation",None
    created=date(*(int(text(dates[0].find(k))) for k in ("Year","Month","Day")))
    if (created.year,created.month)!=(2026,month):
        return "creation",None
    years=[text(article.find("Journal/JournalIssue/PubDate/Year"))]
    years.extend(text(i) for i in article.findall('ArticleDate[@DateType="Electronic"]/Year'))
    if "2026" not in years:
        return "year",None
    parts=article.findall("Abstract/AbstractText")
    if not 3<=len(parts)<=9 or not all(text(i) for i in parts):
        return "sections",None
    categories={i.get("NlmCategory") for i in parts}
    if not categories<=LABELS or "RESULTS" not in categories or len(categories)<2:
        return "categories",None
    if any(HEADING.search(text(i)) for i in parts):
        return "heading",None
    combined=" ".join(text(i) for i in parts)
    matches=tuple(MENTION.finditer(combined))
    if not 1<=len(matches)<=40:
        return "mention",None
    labels=tuple(int(part.get("NlmCategory")=="RESULTS")
                 for part in parts for _ in MENTION.finditer(text(part)))
    need(len(labels)==len(matches))
    rank=token("order-v1-"+text(p.find("MedlineCitation/PMID")))
    return "kept", Entry(month,created.day,token("journal-v1-"+j),rank,projection(combined,matches,labels))


def parse_rows(payload, ids, month, projection):
    need(b"<!ENTITY" not in payload.upper())
    root=ET.fromstring(payload)
    need(root.tag=="PubmedArticleSet" and all(p.tag in ("PubmedArticle","PubmedBookArticle") for p in root))
    items=[]
    keys=[]
    for p in root:
        if p.tag=="PubmedBookArticle":
            number=text(p.find("BookDocument/PMID"))
            items.append(([("id",number)],"book_no_journal",None))
        else:
            number=text(p.find("MedlineCitation/PMID"))
            items.append((collision_keys(p),*decide(p,month,projection)))
        keys.append(number)
    need(Counter(keys)==Counter(ids))
    return items


def partition(all_rows):
    counts=Counter(key for keys,_,_ in all_rows for key in set(keys))
    reasons=Counter()
    bank=defaultdict(list)
    for marks,stage,item in all_rows:
        if any(counts[k]>1 for k in marks):
            stage="duplicate"
        reasons[stage]+=1
        if stage=="kept":
            bank[item.journal].append(item)
    for rows in bank.values():
        rows.sort(key=lambda x:(x.month,x.day,x.rank))
    total=Counter({j:len(rows) for j,rows in bank.items()})
    balanced=[min(sum(v.month==m for v in rows) for m in MONTHS) for rows in bank.values()]
    available={str(k):sum(n>=k for n in balanced) for k in (2,4,6)}
    report=dict(searched=len(all_rows),flow=dict(reasons),journals=len(bank),
                total={str(k):sum(n>=k for n in total.values()) for k in (4,8,12,16,20)},
                by_month=available,eligible=available["4"]>=64)
    need(sum(reasons.values())==len(all_rows) and sum(total.values())==reasons["kept"])
    return bank,report


def collect(projection):
    roster={m:find(m) for m in MONTHS}
    need(not set(roster[1]).intersection(roster[2]))
    fingerprint=sha(wire(roster))
    print("Search",list(map(len,roster.values())),fingerprint,flush=True)
    rows=[]
    for m,all_ids in roster.items():
        for i in range(0,len(all_ids),150):
            ids=all_ids[i:i+150]
            group=get("efetch",dict(id=",".join(ids),retmode="xml"),
                      lambda data:parse_rows(data,ids,m,projection))
            rows.extend(group)
            if i%1500==0 or i+150>=len(all_ids):
                print("Validated",m,i+len(ids),flush=True)
    need(roster=={m:find(m) for m in MONTHS})
    bank,flow=partition(rows)
    flow["membership"]=fingerprint
    return bank,flow


def run():
    need(sha(Path("CAPACITY.md").read_bytes())==PIN)
    code=sha(Path(__file__).read_bytes())
    stamp("begin",plan=PIN,code=code)
    try:
        _,flow=collect(lambda *args:())
        raw=wire(dict(counts=flow,plan=PIN,code=code))
        name=Path("flow-"+sha(raw)[:12]+".json")
        if name.exists():
            need(name.read_bytes()==raw)
        else:
            with name.open("xb") as fp:
                fp.write(raw)
        stamp("finish",data=sha(raw))
        print(sha(raw),flow)
    except Exception as exc:
        line=exc.__traceback__
        while line.tb_next:
            line=line.tb_next
        stamp("abort",kind=type(exc).__name__,line=line.tb_lineno,frame=exc.__traceback__.tb_lineno,stack=[v.lineno for v in __import__("traceback").extract_tb(exc.__traceback__)])
        print(type(exc).__name__,line.tb_lineno)
        raise SystemExit(1) from None


if __name__=="__main__":
    run()
