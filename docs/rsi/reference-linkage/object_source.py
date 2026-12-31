"""Access only version 1 XML files from the NLM public Open Data collection."""
import http.client
import re
import socket
import time
import urllib.error
import urllib.request

from catalogue import LocalOnlyRedirect, need, sha

OFFICIAL = "https://pmc-oa-opendata.s3.amazonaws.com/"
LIMIT = 8*1024**2
TRANSIENT = (urllib.error.URLError,TimeoutError,ConnectionError,socket.gaierror,
             http.client.IncompleteRead,http.client.RemoteDisconnected)
RETRY=(500,502,503,504)


def address(row):
    pmc=row["c"]
    need(type(pmc) is str and re.fullmatch("PMC[1-9][0-9]+",pmc))
    return OFFICIAL+pmc+".1/"+pmc+".1.xml"


def read_xml(url,limit):
    need(limit==LIMIT)
    tail=url.removeprefix(OFFICIAL)
    need(tail!=url and re.fullmatch(r"(PMC[1-9][0-9]+)[.]1/\1[.]1[.]xml",tail))
    req=urllib.request.Request(url,headers={"User-Agent":"VenusFactory2-Literature-Validation/1.0",
                                          "Accept":"application/xml,text/xml",
                                          "Accept-Encoding":"identity"})
    with urllib.request.build_opener(LocalOnlyRedirect).open(req,timeout=50) as response:
        need(response.status==200 and response.geturl()==url)
        data=response.read(limit+1)
        need(data)
        if len(data)<=limit and response.headers.get("Content-Length") is not None:
            need(len(data)==int(response.headers["Content-Length"]))
    return data


def get(s,row,slot):
    url=address(row)
    need(re.fullmatch(r"(?:edition|reading)-[0-9]+",slot))
    for j in range(3):
        if s.last is not None:
            s.wait(max(0.,s.last+1.05-time.monotonic()))
        s.note("start",slot=slot,attempt=j+1)
        s.last=time.monotonic()
        try:
            data=s.fetch(url,LIMIT)
            need(type(data) is bytes and 0<len(data)<=LIMIT+1)
        except Exception as e:
            code=e.code if isinstance(e,urllib.error.HTTPError) else None
            if code is not None:
                e.close()
            s.note("failed",slot=slot,attempt=j+1,error=type(e).__name__,http=code)
            if code in (404,410):
                return "missing",None
            if not (code in RETRY or (code is None and isinstance(e,TRANSIENT))):
                raise
            if j==2:
                return "unavailable",None
            s.wait(3*(j+1))
        else:
            if len(data)>LIMIT:
                s.note("oversize",slot=slot,attempt=j+1,bytes=len(data))
                return "oversize",None
            s.note("received",slot=slot,attempt=j+1,bytes=len(data),sha256=sha(data))
            return "received",data
    raise AssertionError("unreachable")


def recover(logs,slot):
    for i in range(3):
        a,b=next(logs),next(logs)
        need(a["event"]=="start" and a["slot"]==b["slot"]==slot and a["attempt"]==b["attempt"]==i+1)
        if b["event"]=="received":
            need(re.fullmatch("[a-f0-9]{64}",b["sha256"]) and 0<b["bytes"]<=LIMIT)
            return "received",b["sha256"]
        if b["event"]=="oversize":
            need(b["bytes"]==LIMIT+1)
            return "oversize",None
        need(b["event"]=="failed")
        if b["http"] in (404,410):
            return "missing",None
        need(b["http"] in (*RETRY,None))
    return "unavailable",None
