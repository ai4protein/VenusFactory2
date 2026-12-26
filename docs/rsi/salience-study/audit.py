"""Run the standard-library checks on the public part of the pilot."""
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import re

import check_support
import check_diagnostic


ROOT = Path(__file__).resolve().parent


def blob(name):
    return (ROOT/name).read_bytes().replace(b"\r\n",b"\n")


def require(flag, name):
    if not flag:
        raise ValueError(name)


def load(name):
    return json.loads(blob(name+".json"))


def check():
    info, partition = load("inventory"), load("roster")
    require(sha256(blob("SAMPLING.md")).hexdigest()==info["plan"], "sampling")
    require(sha256(blob("metadata.jsonl")).hexdigest()==info["metadata"], "receipts")
    records = [json.loads(line) for line in blob("metadata.jsonl").splitlines()]
    require(len(records)==info["successes"]==315 and info["failed"]==0, "request counts")
    require(len({r["request"] for r in records})==len(records) and
            len({r["projected"] for r in records})==len(records),"duplicate pages")
    require({r["endpoint"] for r in records}=={"esearch","efetch"},"endpoints")
    searches, pages = [[datetime.fromisoformat(r["at"]) for r in records if r["endpoint"]==kind]
                       for kind in ("esearch","efetch")]
    require((len(searches),len(pages))==(26,289),"phase counts")
    # Separate collectors can overlap. Log order is completion order,
    # whereas the timestamps record the beginning of each request.
    require(searches==sorted(searches) and pages==sorted(pages) and
            searches[12] < pages[0] and searches[25] < pages[151], "year-specific timing")
    for row in records:
        require(set(row)=={"attempt","endpoint","at","request","response","projected"}
                and row["attempt"]==1 and all(re.fullmatch(r"[0-9a-f]{64}",row[k])
                for k in ("request","response","projected")), "receipt fields")
    forms = [("train",9187,2009),("dev",3408,60),("test11",2184,67),("test16",3912,67)]
    require(set(partition)==set(load("routing"))=={t[0] for t in forms}, "folds")
    for label,n,venues in forms:
        require((partition[label]["n"],partition[label]["journals"])==(n,venues), "allocation")
    for y,total,chosen in (("2011",27174,19142),("2016",24695,16611)):
        r = info["years"][y]
        require(sum(r["flow"].values())==r["raw"]==total and r["flow"]["included"]==chosen,
                "article flow")
    data = load("development")
    require(len(data["blocks"])==60 and 24*sum(data["blocks"])==3408, "blocks")
    require(sha256(blob("development.json")).hexdigest()==
            "f8b32649c71c29b79e1f850cc03a9869b4b9de60e6425192add562dbe9f507f3", "panel digest")
    result = check_support.verify(data,load("support"))
    require(result["adequate"] is False and result["minimum_support"]=={"adjusted":6,"title":3},
            "development decision")
    table = check_diagnostic.verify(data,load("diagnostic"))
    return dict(first=records[0]["at"],last=records[-1]["at"],actions=table,**result)


if __name__ == "__main__":
    print(json.dumps(check(), sort_keys=True))
