"""Inspect structured field names and relation categories in the excluded year."""
import argparse
from collections import Counter
import re
from inventory import inspect
from reader import BASE, PRIVATE, address, events, query, request, require, save

CACHE = PRIVATE/"relations"


def project(data):
    prior = inspect(data)
    pairs = Counter()
    fields = set()
    status = Counter()
    for row in data["resultList"]["result"]:
        for seg in row.get("commentCorrectionList",{}).get("commentCorrection",[]):
            code = seg.get("type","")
            require(re.fullmatch("[a-zA-Z _-]{1,64}",code) and seg.get("source","").isalpha(),
                    "unexpected relation")
            pairs[seg["source"]+"/"+code] += 1
        obj = row.get("journalInfo",{})
        fields.update(obj)
        fields.update("journal."+f for f in obj.get("journal",{}))
        for k in ["versionNumber","pubYear","doi","id","pmid","firstPublicationDate","title"]:
            status[k] += int(bool(row.get(k)))
    require(all(re.fullmatch(r"[a-zA-Z.]{1,60}",f) for f in fields),"unexpected keys")
    return dict(previous=prior,relation=dict(pairs),fields=sorted(fields),status=dict(status))


def run(live):
    summary = {}
    for src in ("MED","PPR"):
        url = address(query(src,"TITLE",2018),"core",3)
        row = request(CACHE,"relation-"+src.lower(),url,project,live)
        summary[src] = {k:v for k,v in row.items() if k!="previous"}
        print(src,summary[src])
    save(BASE/"relations.json",dict(schema=summary,events=events(CACHE)))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--fetch",action="store_true")
    run(p.parse_args().fetch)
