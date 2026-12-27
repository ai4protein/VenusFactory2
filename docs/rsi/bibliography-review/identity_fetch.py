"""Collect development question identities. Ignore bibliographies, keywords and headings."""
from datetime import datetime, timezone, timedelta
from http.client import IncompleteRead
import json, re, sys, time
from urllib.parse import urlencode
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

import history_checks as h
from tally import ROOT, need, digest, protect, wire
from review_index import PRIVATE, DEVELOPMENT, BACKGROUND, priority

PLAN = "8c0bb15b075276144430cbff18707005b87a15325b2e7d726c64a392a71decab"
SOURCE = "ed8b72abf6839f615c6dac1c58768f1ca280ea398e84d284b5c313ed54957a37"
CODE = "e376e39dd740880db06d43d2c57877b2550e48a294e0fa123a8ba6776187df07"
CACHE = PRIVATE / "identities"
LOG = CACHE / "requests.jsonl"
PUBLIC = ROOT / "identity_requests.json"
HOST = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"

def module():
    # Private collection and public reproduction use separate sibling directories.
    loc = h.WORDS if h.WORDS.is_dir() else ROOT.parent/"keyword-choice"
    need(digest((loc/"project_metadata.py").read_bytes()) == CODE, "dependency")
    sys.path.insert(0, str(loc))
    import project_metadata as m
    need(m.HERE == loc.resolve(), "identity module")
    return m

pm = module()


def ordered():
    need(digest((ROOT/"IDENTITY.md").read_bytes()) == PLAN and
         digest(h.PUBLIC.read_bytes()) == SOURCE, "identity plan")
    report = json.loads(h.PUBLIC.read_bytes())
    raw = h.QUEUES.read_bytes()
    need(digest(raw) == report["membership"] and not h.QUEUES.is_symlink(), "private queue")
    rows = json.loads(raw)
    seen = set()
    for k, ids in rows.items():
        cell = report["by_year"][k]
        need(cell["order"] == digest(wire(ids)) and ids == sorted(set(ids), key=priority) and
             len(ids) == cell["flow"].get("eligible",0) and seen.isdisjoint(ids), "priority")
        seen.update(ids)
    return rows


def batches():
    queues = ordered()
    for year in DEVELOPMENT:
        ids = queues[str(year)][:2000]
        for i in range(0,len(ids),100):
            yield year, ids[i:i+100]


def project(article):
    need(article.tag in ("PubmedBookArticle","PubmedArticle"), "unrecognized type")
    is_book = article.tag == "PubmedBookArticle"
    node = article.find("BookDocument" if is_book else "MedlineCitation")
    k = node.findtext("PMID")
    need(k and re.fullmatch("[1-9][0-9]{0,9}",k), "identifier")
    body = node if is_book else node.find("Article")
    title = pm.normalize(pm.text(body.find("ArticleTitle")))
    abstract = pm.normalize(" ".join(pm.text(x) for x in body.findall("Abstract/AbstractText")))
    aliases = {pm.text(x).strip() for x in article.findall("PubmedData/ArticleIdList/ArticleId[@IdType='pubmed']")}
    versions = (any(a in parent.attrib for a in ("VersionID","VersionDate","Version","version")
                    for parent in (node,body)) or node.find("PMID").get("Version","1") != "1"
                or bool(node.findall("CommentsCorrectionsList/CommentsCorrections")) or bool(aliases-{k}))
    neighbors = set(aliases-{k})
    for x in node.findall("CommentsCorrectionsList/CommentsCorrections/PMID"):
        neighbors.add(pm.text(x).strip())
    journals = node.findall("MedlineJournalInfo/NlmUniqueID")
    journal = pm.normalize(pm.text(journals[0])) if len(journals)==1 else ""
    names = body.findall("AuthorList")
    lang = [pm.normalize(pm.text(x)) for x in body.findall("Language")]
    types = {pm.normalize(pm.text(x)) for x in body.findall("PublicationTypeList/PublicationType")}
    return dict(number=k, title=pm.fingerprint(title), abstract=pm.fingerprint(abstract),
                journal=pm.fingerprint(journal), dois=pm.source_dois(article),
                authors=pm.identity(names[0]) if len(names)==1 else [],
                links=sorted((i for i in neighbors if re.fullmatch("[1-9][0-9]{0,9}",i)), key=int),
                version=versions, review=(not is_book and lang==["eng"] and "review" in types))


def decode(raw, ids):
    root = ET.fromstring(raw)
    need(root.tag=="PubmedArticleSet", "return type")
    by_number = {}
    for node in root:
        row = project(node)
        k = row["number"]
        need(k in ids and k not in by_number, "unexpected result")
        by_number[k] = row
    need(by_number, "empty response")
    return [by_number.get(k, dict(number=k, missing=True)) for k in ids]


def address(ids):
    need(1 <= len(ids) <= 100 and len(set(ids))==len(ids) and
         all(re.fullmatch("[1-9][0-9]{0,9}", x) for x in ids), "identifier sequence")
    return HOST + "?" + urlencode(dict(db="pubmed", tool="VenusFactory2Bibliometrics",
                                       retmode="xml", id=",".join(ids)))

def validate(data, ids):
    need([r["number"] for r in data]==ids, "identifier mismatch")
    schema = set("number title abstract journal dois authors links version review".split())
    for row in data:
        need(set(row)==schema or row==dict(number=row["number"],missing=True),"unexpected field")
    return sum(bool(x.get("missing")) for x in data)


def retrieve(url):
    req = Request(url, headers={"User-Agent":"VenusFactory2Bibliometrics/1"})
    with urlopen(req, timeout=85) as response:
        need(response.status==200 and response.url == url, "origin")
        return response.read(67108865)


def batch(year, ids, ledger, live):
    url = address(ids)
    token = digest(url.encode())
    path = CACHE / (token+".json")
    need(not path.is_symlink(), "projection")
    before = [r for r in ledger if r["request"]==token]
    fields = dict(plan=PLAN, request=token, year=year, count=len(ids))
    for i, r in enumerate(before,1):
        need(r["attempt"]==i<=4 and all(r[k]==v for k,v in fields.items()),"receipt")
        if "saved" in r:
            b = path.read_bytes()
            rows = json.loads(b)
            need(i==len(before) and digest(b)==r["saved"] and wire(rows)==b and
                 validate(rows, ids)==r["missing"] and r["status"]==200, "projection mismatch")
            return rows
        need("failure" in r and "response" not in r and r["status"] not in (400,401,403,404,429),
             "unresolved request")
    need(live and not path.exists(), "no projection")
    for i in range(len(before),4):
        time.sleep((1,8,20,40)[i])
        r = dict(**fields, utc=datetime.now(timezone.utc).isoformat(), attempt=i+1)
        try:
            raw = retrieve(url)
            r.update(response=digest(raw), status=200, size=len(raw))
            need(len(raw)<=67108864,"large payload")
            records = decode(raw, ids)
            missing = validate(records, ids)
            data = wire(records)
            protect(path, data)
            r.update(saved=digest(data), missing=missing)
            return records
        except (OSError, IncompleteRead, ValueError, KeyError, TypeError, AttributeError, ET.ParseError) as exc:
            r.update(failure=type(exc).__name__, status=getattr(exc, "code", r.get("status")))
            if "response" in r or r["status"] in (400,401,403,404,429) or type(exc) is ValueError:
                raise
        finally:
            ledger.append(r)
            with LOG.open("ab") as f:
                f.write(wire(r))
    raise RuntimeError("transfer exhausted")


def collect(live=False):
    need(not any(p.is_symlink() for p in (CACHE,PRIVATE,LOG,PUBLIC)),"path")
    if live:
        CACHE.mkdir(mode=0o700, exist_ok=True)
    plan = list(batches())
    log = list(map(json.loads,LOG.read_bytes().splitlines())) if LOG.is_file() else []
    records = {}
    for i, (y, ids) in enumerate(plan, 1):
        for r in batch(y, ids, log, live):
            need(r["number"] not in records,"duplicate projection")
            records[r["number"]] = (y,r)
        if live and (i==1 or i%10==0):
            print("Completed",i,"of",len(plan),flush=True)
    expected = [digest(address(ids).encode()) for _, ids in plan]
    need([r["request"] for r in log if "saved" in r]==expected and
         {r["request"] for r in log}==set(expected),"batch flow")
    need({p.name for p in CACHE.iterdir()}=={LOG.name}|{s+".json" for s in expected},"files")
    times = [datetime.fromisoformat(r["utc"]) for r in log]
    need(all(b-a >= timedelta(seconds=1) for a,b in zip(times,times[1:])), "spacing")
    need(b"".join(map(wire,log))==LOG.read_bytes(), "log")
    doc = dict(protocol=PLAN, origin=SOURCE, projection_code=CODE, attempts=log,
               ledger=digest(LOG.read_bytes()), articles=len(records),
               missing=sum(x.get("missing",0) for x in log), batches=len(plan))
    if live:
        protect(PUBLIC, wire(doc))
    need(PUBLIC.read_bytes()==wire(doc), "public output")
    return records


if __name__=="__main__":
    need(sys.argv[1:] in (["--acquire"],["--verify"]),"mode")
    print(len(collect(sys.argv[1]=="--acquire")))
