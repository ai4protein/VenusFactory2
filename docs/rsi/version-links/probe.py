"""Check schema exclusions under the exact normalization of the main sample."""
import argparse
from functools import partial
import json
import re
from acquire import check_id, doi_key, _normal
from inventory import inspect
from reader import BASE, PRIVATE, address, digest, events, query, request, require, save, wire

DIR=PRIVATE/"probe-aliases"


def project(data, *, src=None):
    """Validate raw membership before the existing, deliberately lossy projection."""
    rows = data["resultList"]["result"]
    require(type(rows) is list and len(rows) == 3 and all(type(r) is dict for r in rows)
            and type(data.get("hitCount")) is int and data["hitCount"] >= len(rows),
            "schema coverage")
    if src is None:
        src = rows[0].get("source")
    require(src in ("MED", "PPR"), "unknown schema source")
    seen = set()
    identifiers, titles, dois = set(), set(), set()
    original = inspect(data)
    for row in rows:
        key = row.get("id")
        require(row.get("source") == src and check_id(key, src) and key not in seen,
                "schema source or duplicate")
        seen.add(key)
        if src == "MED" and "pmid" in row:
            require(row["pmid"] == key, "schema publication identity")
        identifiers.add(digest(row["id"].strip().casefold()))
        for v in row.get("versionList",{}).get("version",[]):
            if src == "PPR":
                require(type(v) is dict and v.get("source") == "PPR" and check_id(v.get("id"), "PPR"),
                        "schema version member")
            if v.get("id"):
                identifiers.add(digest(v["id"].strip().casefold()))
        for v in row.get("commentCorrectionList",{}).get("commentCorrection",[]):
            if v.get("id"):
                identifiers.add(digest(v["id"].strip().casefold()))
        title = _normal(row.get("title") or "")
        doi = doi_key(row.get("doi"))
        if title:
            titles.add(digest(title))
        if doi:
            dois.add(doi)
    return dict(original=original["fingerprints"],ids=sorted(identifiers),
                titles=sorted(titles),dois=sorted(dois))


def check_projection(result, previous, schema):
    """An old projection can verify fingerprints, not recover original row multiplicity."""
    require(type(result) is dict and set(result) == {"original", "ids", "titles", "dois"},
            "schema projection fields")
    for keys in result.values():
        require(type(keys) is list and all(type(k) is str and re.fullmatch("[0-9a-f]{64}", k)
                                           for k in keys)
                and keys == sorted(set(keys)), "schema fingerprint list")
    require(previous["rows"] == schema["previous"]["rows"] == 3
            and result["original"] == previous["fingerprints"] == schema["previous"]["fingerprints"],
            "different schema records")
    require(len(result["ids"]) >= 3 and set(result["ids"]) <= set(result["original"])
            and len(result["titles"]) <= 3 and len(result["dois"]) <= 3, "schema alias coverage")


def reconcile(live=False):
    aliases, summary = set(), {}
    for src in ("MED","PPR"):
        url = address(query(src,"TITLE",2018),"core",3)
        key = "alias-"+src.lower()
        result = request(DIR,key,url,partial(project, src=src),live)
        previous = json.loads((PRIVATE/"inventory"/("fields-"+src.lower()+".json")).read_bytes())
        schema = json.loads((PRIVATE/"relations"/("relation-"+src.lower()+".json")).read_bytes())
        check_projection(result,previous,schema)
        summary[src] = {k:len(v) for k,v in result.items()}
        for values in result.values():
            aliases.update(values)
    report = dict(counts=summary,log=events(DIR),combined=digest(wire(sorted(aliases))))
    if live:
        save(BASE/"probe_aliases.json",report)
    else:
        require(json.loads((BASE/"probe_aliases.json").read_bytes())==report,"probe differs")
    return aliases


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--fetch",action="store_true")
    print("Keys",len(reconcile(p.parse_args().fetch)))
