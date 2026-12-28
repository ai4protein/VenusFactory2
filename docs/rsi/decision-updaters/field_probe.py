"""Audit field formatting in the previously checked leaf. No article keys or outcomes."""
from collections import Counter
from datetime import date, datetime, timezone
from pathlib import Path
import json
import re

import intake as io

span = tuple(map(date.fromisoformat,("2009-09-13","2009-09-17","2009-01-01","2010-12-31")))
key = io.url(span)
info = dict(utc=datetime.now(timezone.utc).isoformat(),page=140,request=io.hashed(key))
with Path("field-check.json").open("xb") as log:
    try:
        io.need(info["request"]=="e159357a611d090e60ab3d9afc0b50ea2bbd595e4f6c19fa04ada29ebc89dcfc")
        with io.build_opener(io.Direct()).open(io.Request(key,headers={
                "Accept":"application/json","Accept-Encoding":"identity",
                "User-Agent":"VenusFactory2-DecisionUpdate/1.0"}),timeout=80) as response:
            io.need(response.geturl()==key and response.code==200)
            raw = response.read(io.LIMIT+1)
            io.need(len(raw)<=io.LIMIT)
        records = json.loads(raw)["resultList"]["result"]
        fields = [v.get("journalIssn") or "" for v in records]
        info.update(digest=io.digest(raw),returned=len(fields),missing=fields.count(""),
                    pattern=Counter(re.sub("[^,;/ |:-]","#",x)[:50] for x in fields),
                    multiple=Counter(len(set(re.findall(r"[0-9]{4}-?[0-9]{3}[xX0-9]",x))) for x in fields))
        info.update(state="ok",http=200)
    except Exception as exc:
        if hasattr(exc,"close"):
            exc.close()
        info.update(state="failed",kind=type(exc).__name__,http=getattr(exc,"code",None))
    log.write(io.pack(info))
    print(info)
