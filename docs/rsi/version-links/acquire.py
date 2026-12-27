"""Metadata-only projection of the fixed development years."""
import argparse
from collections import Counter
from datetime import date
from functools import partial
import re
import sys
from reader import BASE, PRIVATE, address, digest, events, query, request, require, save, wire

sys.path.insert(0,str(BASE.parents[2]))
from scripts.evidence_lab.operator_titles import _normal

DEST = PRIVATE/"development"
YEARS = (2019,2020,2021)
PAGE, GROUP = 200,80


def check_id(s, kind):
    return isinstance(s,str) and bool(re.fullmatch(("PPR" if kind=="PPR" else "")+r"[1-9][0-9]{0,10}",s))


def doi_key(value):
    val = re.sub(r"^(https?://(dx\.)?doi\.org/|doi:\s*)", "", (value or "").strip().casefold())
    return digest(val) if val else ""


def project(article, src):
    other = "PPR" if src=="MED" else "MED"
    relation = "Preprint in" if src=="MED" else "Preprint of"
    fid = article["id"]
    require(article["source"]==src and check_id(fid,src),"source or id")
    if src=="MED":
        require(article.get("pmid")==fid,"publication identity")
    title = _normal(article.get("title") or "")
    words = title.split()
    when = article.get("firstPublicationDate","")
    if when:
        require(date.fromisoformat(when).isoformat()==when,"date")
    links, others, ambiguous = set(),set(),False
    for ref in article.get("commentCorrectionList",{}).get("commentCorrection",[]):
        if ref.get("type")==relation:
            if ref.get("source")==other and check_id(ref.get("id"),other):
                links.add(ref["id"])
            else:
                ambiguous = True
        elif ref.get("source")==other and check_id(ref.get("id"),other):
            others.add(ref["id"])
    common = dict(number=fid,title=digest(title) if title else "",doi=doi_key(article.get("doi")),
                  tokens=[digest("record-link/v1/"+s)[:24] for s in words],
                  literal=bool({"protein","proteins"} & set(words)),
                  date=when, links=sorted(links), others=sorted(others), ambiguous=ambiguous)
    if src=="MED":
        source = article.get("journalInfo",{}).get("journal",{})
        venue = (source.get("nlmid") or "").strip()
        journal = _normal(source.get("title") or "")
        common.update(year=int(article["pubYear"]), venue=digest(venue) if venue else "",
                      elife=journal=="elife" or
                      (article.get("doi") or "").strip().lower().startswith("10.7554/elife."))
    else:
        family = article.get("versionList",{}).get("version",[])
        common.update(family=sorted(set(r["id"] for r in family
                      if r.get("source")=="PPR" and check_id(r.get("id"),"PPR"))|{fid}),
                      family_missing=any(r.get("source")!="PPR" or not check_id(r.get("id"),"PPR")
                                         for r in family))
    return common


def extract(data,src):
    size = data["hitCount"]
    require(type(size) is int and size>=0,"hit count")
    rows = [project(r,src) for r in data["resultList"]["result"]]
    require(len(rows)==len({x["number"] for x in rows}),"duplicate page")
    return dict(size=size, rows=rows, cursor=data.get("nextCursorMark",""))


def med(year,live):
    require(year in YEARS,"unplanned year")
    phrase = query("MED","TITLE_ABS",year)
    pages, seen, rows = set(),set(),[]
    n, ptr = None,"*"
    while n is None or len(rows)<n:
        require(ptr and ptr not in pages,"cursor loop")
        url = address(phrase,"core",PAGE,ptr)
        key = f"med-{year}-{len(pages):04d}"
        obj = request(DEST,key,url,partial(extract,src="MED"),live)
        pages.add(ptr)
        if n is None:
            n = obj["size"]
        require(obj["size"]==n and len(obj["rows"])==min(PAGE,n-len(rows)), "annual pagination")
        ptr = obj["cursor"]
        for row in obj["rows"]:
            require(row["number"] not in seen and row["year"]==year,"repeated ID or wrong year")
            seen.add(row["number"])
            rows.append(row)
        if len(pages)%10==0:
            print(year,len(rows),n,flush=True)
    require(n==len(rows)==len(seen),"unreconciled annual count")
    print("MED",year,len(rows),len(pages),flush=True)
    return rows


def preprints(numbers,live):
    got = {}
    for pass_no in (1,2):
        pending = sorted(numbers-set(got))
        for start in range(0,len(pending),GROUP):
            batch = pending[start:start+GROUP]
            require(all(check_id(n,"PPR") for n in batch),"preprint id")
            phrase = "SRC:PPR AND ("+" OR ".join("EXT_ID:"+i for i in batch)+")"
            url = address(phrase,"core",GROUP)
            label = f"ppr-{pass_no}-{start//GROUP:04d}"
            obj = request(DEST,label,url,partial(extract,src="PPR"),live)
            require(obj["size"]==len(obj["rows"]),"lookup count")
            for r in obj["rows"]:
                require(r["number"] in batch and r["number"] not in got, "foreign or duplicate preprint")
                got[r["number"]]=r
            if (start//GROUP+1)%10==0:
                print("PPR",pass_no,len(got),len(numbers),flush=True)
        print("Pass",pass_no,len(got),len(numbers),flush=True)
    return got


def read_all(live=False):
    articles = [r for year in YEARS for r in med(year,live)]
    ids = {i for r in articles for i in r["links"]}
    require(ids,"no preprint references")
    pre = preprints(ids,live)
    return articles, pre


def receipt(articles, pre):
    log = events(DEST)
    ids = {i for r in articles for i in r["links"]}
    return dict(med=len(articles),unique_med=len(set(x["number"] for x in articles)),
                by_year=dict(Counter(r["year"] for r in articles)), ppr_requested=len(ids),
                ppr_returned=len(pre),unresolved=len(ids-set(pre)), stages=dict(Counter(x["stage"] for x in log)),
                literal_title=sum(x["literal"] for x in articles), missing_venue=sum(not x["venue"] for x in articles),
                med_projection=digest(wire(articles)),preprint_projection=digest(wire(pre)),
                log=digest(wire(log)))


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--fetch",action="store_true")
    args = p.parse_args()
    out = receipt(*read_all(args.fetch))
    print(out)
    save(BASE/"collection.json",out)
    save(BASE/"collection_log.json",events(DEST))
