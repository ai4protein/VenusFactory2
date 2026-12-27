"""Count candidate articles. Restrict the field inspection to the excluded year."""
import argparse
from collections import Counter
import json
import re

from reader import BASE, PRIVATE, address, digest, events, query, request, require, save, wire

CACHE = PRIVATE/"inventory"


def inspect(data):
    rows = data["resultList"]["result"]
    require(type(rows) is list and len(rows)<=3, "sample size")
    paths = set()
    identifiers = set()

    def visit(prefix, item):
        if type(item) is dict:
            for k,v in item.items():
                if not re.fullmatch("[A-Za-z][A-Za-z0-9_]{0,65}",k):
                    continue
                name = prefix+"."+k if prefix else k
                paths.add(name)
                if k.lower() in ("id","pmid","doi","pmcid","referenceid","extid","title"):
                    identifiers.add(digest(str(v).strip().casefold()))
                if re.search("preprint|version|correction|relation|reference|link",name,re.I):
                    visit(name,v)
        elif type(item) is list:
            for child in item:
                visit(prefix,child)

    for row in rows:
        require(row["pubYear"]=="2018","schema year")
        visit("",row)
    return dict(rows=len(rows), paths=sorted(paths), fingerprints=sorted(identifiers))


def count(data):
    total = data["hitCount"]
    require(type(total) is int and total>=0,"invalid count")
    return dict(total=total)


def run(live):
    output = {}
    for source in ("MED","PPR"):
        for field in ("TITLE","TITLE_ABS"):
            text = query(source,field,"[2019 TO 2025]")
            value = request(CACHE, (source+"-"+field.replace("_","")).lower(),
                            address(text,"idlist",1),count,live)
            output[text] = value["total"]
            print(source,field,value["total"],flush=True)
    schema = {}
    for source in ("MED","PPR"):
        url = address(query(source,"TITLE",2018),"core",3)
        sample = request(CACHE,"fields-"+source.lower(),url,inspect,live)
        subset = [k for k in sample["paths"] if re.search("preprint|version|correction|relation",k,re.I)]
        print(source, sample["rows"],subset,flush=True)
        schema[source] = dict(n=sample["rows"],fields=subset,projection=digest(wire(sample)))
    log = events(CACHE)
    report = dict(counts=output, schema=schema, attempts=log, stages=dict(Counter(x["stage"] for x in log)))
    save(BASE/"inventory.json",report)


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--fetch",action="store_true")
    run(p.parse_args().fetch)
