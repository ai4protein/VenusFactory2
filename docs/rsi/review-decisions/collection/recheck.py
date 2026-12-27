"""Independent, no-additions check of search and bibliographic identifiers."""
from collections import Counter
from datetime import datetime,timezone
from http.client import IncompleteRead
from pathlib import Path
import xml.etree.ElementTree as ET
import re,json,time,sys,subprocess
import audit_identity as audit
from audit_identity import LOCK,PRIVATE,digest,key,need,write,wire,w,first,u
from lookup import request,retrieve

LOG=Path("audit_attempts.jsonl")
CACHE=PRIVATE/"identity_recheck"
SNAPSHOT=Path("identity_recheck.json")
ROSTER=PRIVATE/"extended_exposures.json"

def extra_version(a):
    cite=a.find("MedlineCitation")
    versions=("VersionID","VersionDate","Version","version")
    attributed=any(k in node.attrib for node in (cite,cite.find("Article")) for k in versions)
    linked={x.text.strip() for x in cite.findall("CommentsCorrectionsList/CommentsCorrections/PMID")
            if x.text and re.fullmatch("[1-9][0-9]{0,9}",x.text.strip())}
    ids={x.text.strip() for x in a.findall("PubmedData/ArticleIdList/ArticleId[@IdType='pubmed']") if x.text}
    mismatch=bool(ids-{cite.findtext("PMID")})
    return dict(marked=attributed or mismatch,neighbors=sorted(linked,key=int))

def decode(kind,parts,raw):
    if kind=="esearch":
        found=json.loads(raw)["esearchresult"]
        need(not ("ERROR" in found or "error" in found),"query errors")
        warnings=any(bool(v) for k in ("warninglist","errorlist") for v in found.get(k,{}).values())
        count=int(found["count"])
        ids=found["idlist"]
        need(len(ids)==len(set(ids))==min(count,180) and all(re.fullmatch("[1-9][0-9]{0,9}",x) for x in ids),"identifiers")
        return dict(total=count,ids=sorted(ids,key=int),missing_terms=len(found.get("errorlist",{}).get("phrasesnotfound",[])),
                    warning=warnings)
    rows=w.decode(kind,parts,raw)
    extra={a.findtext("MedlineCitation/PMID"):extra_version(a) for a in ET.fromstring(raw)}
    for row in rows:row.update(extra[row["pmid"]])
    return rows

def log(r):
    with LOG.open("ab") as f:f.write(wire(r))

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
        r=dict(plan=LOCK,kind=kind,attempt=i+1,client=client,query=token,requested=len(parts),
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

STAGED=PRIVATE/"upper_matches.json"

def upper(hist):
    data,parts,rows,before=audit.retrieve()
    summary,keep=audit.bound(data,parts,rows,before,hist)
    if summary["permitted"]:write(STAGED,keep)
    return summary

def jobs():
    data,parts,rows,before=audit.retrieve()
    bound=json.loads(audit.BOUND.read_bytes())
    need(bound["plan"]==LOCK and bound["permitted"] and bound["coverage"]==before and
         bound["restricted"]["eligible"]>=70,"failed feasibility")
    keep=json.loads(STAGED.read_bytes())
    need(digest(wire(keep))==bound["match"],"unverified match")
    items=[]
    for batch,initial in parts["panels"]:
        if set(batch).isdisjoint(keep):continue
        need(initial["missing_terms"]==0,"unresolved terms")
        terms=[data["queries"][k] for k in batch]
        token=key(request("esearch",terms))
        if not any(r[0]==token for r in items):
            items.append((token,"esearch",terms))
    ids=sorted(parts["seen"],key=int)
    for start in range(0,len(ids),180):
        group=ids[start:start+180]
        items.append((key(request("efetch",group)),"efetch",group))
    return data,parts,rows,keep,items

def fetch():
    *_,items=jobs()
    CACHE.mkdir(exist_ok=True,mode=0o700)
    need(not CACHE.is_symlink(),"cache")
    history={}
    if LOG.exists():
        for e in map(json.loads,LOG.read_bytes().splitlines()):
            history.setdefault(e["query"],[]).append(e)
    print("required requests",len(items),flush=True)
    for i,(_,kind,parts) in enumerate(items,1):
        get(kind,parts,history,True)
        if i==1 or i%25==0:
            print("checked",i,kind,flush=True)
    print("complete",len(items),flush=True)

def compare(parts,queries,keep,rerun):
    flagged=set(parts["flagged"])
    mismatch=warnings=0
    for batch,initial in parts["panels"]:
        if set(batch).isdisjoint(keep):
            continue
        observed=rerun([queries[k] for k in batch])
        diff=observed["total"]!=initial["total"] or observed["ids"]!=initial["ids"]
        warnings+=int(observed["warning"])
        mismatch+=int(diff)
        if observed["warning"] or diff:
            flagged.update(batch)
    return flagged,mismatch,warnings

def merged(rows,new):
    original={r["pmid"]:r for r in rows}
    lookup={r["pmid"]:r for r in new}
    need(original.keys()<=lookup.keys() and len(new)==len(lookup),"set equality")
    changed=set()
    links=set()
    for record in new:
        n=record["pmid"]
        links.update(record["neighbors"])
        if n in original and any(record[k]!=value for k,value in original[n].items()):
            changed.add(n)
    impacted={r["pmid"] for r in new if r["marked"] or r["neighbors"] or r["pmid"] in links}
    unsafe=changed|impacted
    result=[dict(r,links=r["links"] or r["pmid"] in unsafe) for r in new]
    return result,changed,links,impacted

def finish(hist):
    data,parts,rows,keep,items=jobs()
    base=reconstruct_upper(data,parts,rows,hist)
    need(base==keep,"replay")
    records=list(map(json.loads,LOG.read_bytes().splitlines()))
    logs=audit.audit_log(records,CACHE,LOCK)
    need(set(logs)=={r[0] for r in items},"unexpected events")
    visited=set()
    fresh=set()
    def run(query):
        obj=audit.read("esearch",query,logs,visited,CACHE)
        fresh.update(obj["ids"])
        return obj
    excluded,diff,warnings=compare(parts,data["queries"],keep,run)
    new=[]
    for _,kind,group in items:
        if kind=="efetch":new.extend(audit.read(kind,group,logs,visited,CACHE))
    need(visited==set(logs) and {r["pmid"] for r in new}==parts["seen"],"completeness")
    expanded,changed,links,affected=merged(rows,new)
    previous,checks=audit.adjusted(hist,expanded)
    stats,ok=audit.variant(data,parts["pools"],expanded,previous,excluded)
    # New title or DOI mappings cannot replace original matches.
    safe={k:v for k,v in ok.items() if keep.get(k)==v}
    inconsistent=len(ok)-len(safe)
    need(not inconsistent,"new eligibility on replay")
    inventory=sorted(set(parts["seen"])|links|fresh,key=int)
    write(ROSTER,inventory)
    receipt=dict(plan=LOCK,bound=digest(audit.BOUND.read_bytes()),audited=digest(LOG.read_bytes()),
                 requests=len(logs),attempts=len(records),changed_searches=diff,warning_batches=warnings,
                 changed_metadata=len(changed),marked_or_related=len(affected),linked=len(links),overlap=checks,
                 exposure=len(inventory),exposure_digest=digest(wire(inventory)),results=stats,
                 matched=digest(wire(safe)),capacity=stats["components"]>=70)
    write(SNAPSHOT,receipt)
    print(receipt)
    if receipt["capacity"]:
        write(PRIVATE/"verified_identity.json",{k:key(v) for k,v in safe.items()})

def reconstruct_upper(data,parts,rows,hist):
    previous,_=audit.adjusted(hist,rows)
    stats,matches=audit.variant(data,parts["pools"],rows,previous,parts["flagged"])
    need(stats==json.loads(audit.BOUND.read_bytes())["restricted"],"upper screen")
    return matches

if __name__=="__main__":
    try:
        need(sys.argv[1:] in (["--upper"],["--check-public"],["--finish"]),"mode")
        if sys.argv[1]=="--upper":print(upper(audit.prior_sets()))
        elif sys.argv[1]=="--check-public":fetch()
        else:finish(audit.prior_sets())
    except Exception as e:
        print("incomplete",type(e).__name__,str(e) if type(e) in (RuntimeError,ValueError) else None,flush=True)
        raise SystemExit(1)
