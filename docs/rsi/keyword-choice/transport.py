"""Keep the original query and attempt count. Diagnose an HTTP failure without logging record text."""
from urllib.error import HTTPError
from pathlib import Path
import blind_collect as job
import json,re

plain=job.retrieve
path=job.FEATURES.parent/"transport.jsonl"

def observed(url):
    try:return plain(url)
    except HTTPError as e:
        body=e.read(65536)
        flags=[]
        lower=body.lower()
        for flag,pattern in [
            ("long",b"too (?:long|large)|uri length|header size"),
            ("bad_request",b"bad request|invalid request"),
            ("server_error",b"internal error|backend|temporar|server error"),
            ("format",b"(?:invalid|incorrect) (?:argument|id|parameter)|cannot parse"),
            ("upstream_limit",b"rate limit|too many requests"),
            ("policy",b"denied|refused|blocked|prohibited|access restrict"),
            ("document",b"<html"),("structured",b"<error>")]:
            if re.search(pattern,lower):flags.append(flag)
        row=dict(query=job.digest(url.encode()),status=e.code,bytes_prefix=len(body),fingerprint=job.digest(body),
                 flags=flags,utc=job.datetime.now(job.timezone.utc).isoformat())
        with path.open("ab") as f:f.write(job.wire(row))
        print("transfer failed",e.code,len(body),flags,flush=True)
        raise

if __name__=="__main__":
    job.retrieve=observed
    try:job.collect(True)
    except Exception as e:
        print("halted",type(e).__name__,flush=True)
        raise SystemExit(1)
