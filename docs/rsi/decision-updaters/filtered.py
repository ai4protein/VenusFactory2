"""Queries for bibliographic coverage six or more years before the latest sampling frame."""
from collections import Counter
from datetime import datetime,timezone
from hashlib import sha256
import json
from pathlib import Path
import time
from urllib.parse import urlencode
from urllib.request import urlopen

BASE = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?"
TOPIC = "SRC:MED AND LANG:eng AND (TITLE_ABS:protein OR TITLE_ABS:proteins) AND OPEN_ACCESS:N NOT (TITLE:protein OR TITLE:proteins OR PUB_TYPE:\"Review\")"
FIELDS = ("hasDbCrossReferences","hasTMAccessionNumbers","hasLabsLinks","hasSuppl",
          "hasReferences","isOpenAccess","inPMC","hasTextMinedTerms")


def query(year):
    return (TOPIC+f" AND FIRST_PDATE:[{year}-01-01 TO {year}-12-31]"
            +f" AND FIRST_IDATE:[{year}-01-01 TO {year+1}-12-31]")


if __name__=="__main__":
    with Path("filtered.jsonl").open("xb") as ledger:
        for year in range(2007,2011):
            size = 1000 if year==2007 else 1
            url = BASE+urlencode(dict(query=query(year),pageSize=size,resultType="lite",format="json"))
            event = dict(year=year,size=size,utc=datetime.now(timezone.utc).isoformat())
            try:
                with urlopen(url,timeout=80) as reply:
                    if reply.geturl()!=url or reply.status!=200:
                        raise ValueError
                    raw = reply.read(12000001)
                    if len(raw)>12000000:
                        raise ValueError
                data = json.loads(raw)
                rows = data["resultList"]["result"]
                event.update(length=len(rows),reported=data['hitCount'])
                if len(rows)!=min(size,data['hitCount']) or type(data["hitCount"]) is not int:
                    raise ValueError
                event.update(http=200,state="ok",hits=data["hitCount"],digest=sha256(raw).hexdigest())
                if year==2007:
                    flag = lambda v:v if v in ("Y","N") else "other"
                    event["counts"] = {k:dict(Counter(flag(r.get(k)) for r in rows)) for k in FIELDS}
            except Exception as exc:
                if hasattr(exc,"close"):
                    exc.close()
                event.update(state="failed",kind=type(exc).__name__,http=getattr(exc,"code",None))
            ledger.write((json.dumps(event,sort_keys=True)+"\n").encode())
            ledger.flush()
            print(event,flush=True)
            time.sleep(1)
