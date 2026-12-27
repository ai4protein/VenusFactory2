"""Retrieve anonymous publication eligibility fields only. No label files."""
from collections import Counter
from datetime import datetime,timezone
from http.client import IncompleteRead
import json
import re
import subprocess
import sys
import time
from urllib.error import HTTPError
from urllib.parse import urlencode
import xml.etree.ElementTree as ET

import era_census as census
import refit as f
from era_census import wire,store
from refit import require,digest
import test_era_census

sys.path.insert(0,str(f.HERE.parents[2]))
from scripts.evidence_lab.operator_titles import _normal

PLAN = "be2dfd7f8b00bdcc770ad0c77b4d1f48de3cc98e38d6f98c01fdbdae784ad0b5"
FOLDER = census.FOLDER.parent/"metadata"
HOST = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
LIMIT = 180
KEYS = {"paper","title","doi","journal","literal","manual","completion","topics","complete"}


def key(s):
    return digest(s.encode("utf8")) if s else ""


def project(article):
    citation = article.find("MedlineCitation")
    require(citation is not None,"no record")
    number = citation.findtext("PMID")
    node = citation.find("Article/ArticleTitle")
    title = _normal("".join(node.itertext())) if node is not None else ""
    dois = set()
    for field in (article.findall("PubmedData/ArticleIdList/ArticleId[@IdType='doi']")+
                  citation.findall("Article/ELocationID[@EIdType='doi']")):
        value = re.sub(r"^(https?://(dx\.)?doi\.org/|doi:\s*)","",(field.text or "").strip().casefold())
        if value:
            dois.add(key(value))
    identifiers = set()
    complete = True
    for heading in citation.findall("MeshHeadingList/MeshHeading"):
        desc = heading.find("DescriptorName")
        if desc is None or not desc.get("UI"):
            complete = False
            continue
        if desc.get("Type")=="Geographic" or desc.get("AutoHM")=="Y":
            continue
        identifiers.add(desc.get("UI"))
        for value in (desc,*heading.findall("QualifierName")):
            if value.get("AutoHM")!="Y" and value.get("MajorTopicYN") not in {"Y","N"}:
                complete = False
    return dict(paper=number,title=key(title),doi=sorted(dois),
                journal=key(citation.findtext("MedlineJournalInfo/NlmUniqueID","").strip()),
                literal=bool({"protein","proteins"} & set(title.split())),
                manual=citation.get("IndexingMethod")=="Manual",
                completion=int(citation.findtext("DateCompleted/Year","0")),
                topics=len(identifiers),complete=complete)


def decode(raw,group):
    rows = {}
    for article in ET.fromstring(raw).findall("PubmedArticle"):
        data = project(article)
        require(data["paper"] not in rows,"duplicate record")
        rows[data["paper"]] = data
    require(len(group)==len(rows) and set(rows)==set(group),"partial response")
    return [rows[k] for k in group]


def checked_source():
    require(digest(f.read(f.HERE/"ERA_METADATA.md"))==PLAN,"plan")
    data = f.read(f.HERE/"era_census.json")
    historical = json.loads(f.read(f.HERE/"era_screen.json"))
    require(historical["census"]==digest(data) and historical["above_count"] is True
            and min(historical["period_counts"])>=2880,"identifier bound")
    years,report = census.census()
    require(wire(report)==data,"year inputs")
    test_era_census.validate(report)
    return years


def groups(years):
    seen = set()
    for year in census.YEARS:
        ids = [k for k in years[year] if k not in seen]
        seen.update(ids)
        for pos in range(0,len(ids),LIMIT):
            yield year,ids[pos:pos+LIMIT]


def url(group):
    require(0<len(group)<=LIMIT and len(group)==len(set(group))
            and all(k.isascii() and k.isdecimal() for k in group),"numbers")
    return HOST+"?"+urlencode(dict(db="pubmed",tool="VenusFactory2Bibliometrics",
                                    id=",".join(group),retmode="xml"))


def logs(folder):
    path = folder/"attempts.jsonl"
    return [json.loads(s) for s in path.read_bytes().splitlines()] if path.is_file() else []


def append(folder,row):
    with (folder/"attempts.jsonl").open("ab") as file:
        file.write(wire(row))


def read(group,folder,live,events):
    endpoint = url(group)
    code = key(endpoint)
    target = folder/(code+".json")
    if target.exists():
        require(target.is_file() and not target.is_symlink(),"cache")
        blob = target.read_bytes()
        require([e["saved"] for e in events if e["request"]==code and "saved" in e]==
                [digest(blob)],"corrupt projection")
        rows = json.loads(blob)
        require(all(set(r)==KEYS for r in rows) and [r["paper"] for r in rows]==group,"membership")
        return rows
    if any(e["request"]==code and e.get("split") for e in events):
        require(len(group)>1,"invalid split")
        k = len(group)//2
        return read(group[:k],folder,live,events)+read(group[k:],folder,live,events)
    require(live,"missing projection")
    for attempt in range(4):
        time.sleep(.8 if not attempt else 4*2**attempt)
        client = "urllib" if attempt in (0,2) or sys.platform!="win32" else "curl"
        record = dict(request=code,size=len(group),attempt=attempt+1,client=client,
                      utc=datetime.now(timezone.utc).isoformat())
        split = False
        try:
            payload = census.get(endpoint,client)
            record["response"] = digest(payload)
            rows = decode(payload,group)
            store(target,rows)
            record["saved"] = digest(wire(rows))
            return rows
        except (OSError,IncompleteRead,KeyError,ValueError,subprocess.TimeoutExpired,ET.ParseError) as exc:
            record.update(failure=type(exc).__name__,status=getattr(exc,"code",None))
            if record["status"] in (401,403,404):
                raise
            if attempt==3:
                if len(group)==1 or "response" not in record:
                    raise
                split = record["split"] = True
        finally:
            append(folder,record)
        if split:
            pos = len(group)//2
            return read(group[:pos],folder,True,events)+read(group[pos:],folder,True,events)


def collect(live):
    years = checked_source()
    if live:
        FOLDER.mkdir(exist_ok=True,mode=0o700)
    require(FOLDER.is_dir() and not FOLDER.is_symlink(),"folder")
    events = logs(FOLDER)
    data = []
    for i,(year,group) in enumerate(groups(years),1):
        data.extend(read(group,FOLDER,live,events))
        if live and (i==1 or i%25==0):
            print(i,year,len(data),flush=True)
    fresh = logs(FOLDER)
    valid = [e for e in fresh if "saved" in e]
    require(sum(e["size"] for e in valid)==len(data)==len({row["paper"] for row in data}),
            "unmatched article")
    require(len({e["request"] for e in valid})==len(valid),"repeated retrieval")
    done = {e["request"] for e in valid} | {e["request"] for e in fresh if e.get("split")}
    require(all(e["request"] in done for e in fresh),"unresolved attempt")
    require({p.name for p in FOLDER.iterdir()}=={e["request"]+".json" for e in valid}|
            {"attempts.jsonl"},"unknown files")
    return years,data,dict(protocol=PLAN,screen=digest(f.read(f.HERE/"era_screen.json")),
                           rows=len(data),projection=digest(wire(data)),attempts=fresh)


if __name__=="__main__":
    require(sys.argv[1:] in (["--collect-metadata"],["--verify-private"]),"mode")
    live = sys.argv[1:]==["--collect-metadata"]
    years,data,receipt = collect(live)
    if live:
        store(f.HERE/"era_receipts.json",receipt)
    else:
        require(f.read(f.HERE/"era_receipts.json")==wire(receipt),"projection differs")
    print(len(data),Counter(e.get("failure","ok") for e in receipt["attempts"]))
