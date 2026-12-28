"""Quantify disagreement with the search window, without emitting records or flags."""
from collections import Counter
from datetime import date, datetime, timezone
import json
from pathlib import Path

import intake as io

span = tuple(map(date.fromisoformat,("2009-09-13","2009-09-17","2009-01-01","2010-12-31")))
key = io.url(span)
info = dict(utc=datetime.now(timezone.utc).isoformat(),page=140,request=io.hashed(key))
with Path("date-check.json").open("xb") as log:
    try:
        io.need(info["request"]=="e159357a611d090e60ab3d9afc0b50ea2bbd595e4f6c19fa04ada29ebc89dcfc")
        with io.build_opener(io.Direct()).open(io.Request(key,headers={
                "Accept":"application/json","Accept-Encoding":"identity",
                "User-Agent":"VenusFactory2-DecisionUpdate/1.0"}),timeout=80) as response:
            io.need(response.geturl()==key and response.code==200)
            raw = response.read(io.LIMIT+1)
            io.need(len(raw)<=io.LIMIT)
        data = json.loads(raw)
        info.update(digest=io.digest(raw),returned=len(data["resultList"]["result"]))
        for k,lo,hi in (("firstPublicationDate",0,1),("firstIndexDate",2,3)):
            failures = Counter()
            for row in data["resultList"]["result"]:
                v = io.day(row.get(k))
                if v and not (str(span[lo])<=v<=str(span[hi])):
                    which = lo if v<str(span[lo]) else hi
                    failures[(date.fromisoformat(v)-span[which]).days] += 1
            info[k] = dict(failures)
        info.update(state="ok",http=200)
    except Exception as exc:
        if hasattr(exc,"close"):
            exc.close()
        info.update(state="failed",kind=type(exc).__name__,http=getattr(exc,"code",None))
    log.write(io.pack(info))
    print(info)
