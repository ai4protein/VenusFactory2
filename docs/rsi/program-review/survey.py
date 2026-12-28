"""Count one new search frame. Do not retain IDs or extract any response flags."""
from datetime import date,timedelta
import json
from pathlib import Path
import sys
from urllib.parse import urlencode

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"decision-updaters"))
import intake
from intake import audit, digest, hashed, need, pack, save
from filtered import BASE

QUERY="SRC:MED AND (TITLE_ABS:protein OR TITLE_ABS:proteins) NOT LANG:eng"
LO,HI=date(1998,1,1),date(2009,12,31)
BINS=HERE/"count.jsonl"


def url(span,full=False):
    a,b=span
    query=f"({QUERY}) AND FIRST_PDATE:[{a} TO {b}]"
    return BASE+urlencode(dict(query=query,pageSize=1000 if full else 1,
                               resultType="lite" if full else "idlist",format="json"))


def size(raw,span):
    data=json.loads(raw)
    need(not data.get("error") and not data.get("errorMessage"))
    n=data["hitCount"]
    need(type(n) is int and 0<=n<1000000)
    need(len(data["resultList"].get("result",[]))==min(1,n))
    return dict(total=n)


def count():
    need(not BINS.exists())
    old=intake.url
    try:
        intake.url=url
        opener=intake.build_opener(intake.Direct())
        def event(row):
            audit(row,ledger=BINS)
            print(row.get("http"),row.get("state"),row.get("total"))
        intake.fetch(opener,(LO,HI),1,log=event,parser=size)
    finally:
        intake.url=old


if __name__=="__main__":
    need(sys.argv[1:]==["--count"])
    count()
