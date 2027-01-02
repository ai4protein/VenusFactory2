"""Create a private, restartable record of two public annotation sources.

Offline by default. A first acquisition requires a verified admission record
from the writing study. No XML or annotation field is interpreted here.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from hashlib import sha256
from http.client import HTTPException
import json
import os
from pathlib import Path
import re
import ssl
import time
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

HERE = Path(__file__).resolve().parent
SOURCE = "https://ftp.ncbi.nlm.nih.gov/pub/lu/NLMGene/"
VERSION = "14578232bb6cdf290fea9dd7fee60a3e01ee6fd5"
MED = f"https://raw.githubusercontent.com/chanzuckerberg/MedMentions/{VERSION}/full/data/"
LIMITS = {"list": 131072, "xml": 2**20, "gz": 20*2**20}
ATTEMPTS = 4
STATUS_RETRY = {408, 425, 429, 500, 502, 503, 504}


def need(ok, message="Inconsistent acquisition"):
    if not ok:
        raise ValueError(message)


def digest(data):
    return sha256(data).hexdigest()


def encoded(record):
    return (json.dumps(record, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()


def path(base, name):
    need(re.fullmatch("[A-Za-z0-9_.-]+", name) and name not in (".", ".."))
    file = base/name
    need(file.resolve() == file and not file.is_symlink(), "Indirect source path")
    return file


def content(base, name, limit=8192):
    file = path(base, name)
    need(file.is_file() and 0 < file.stat().st_size <= limit, "Missing or invalid file")
    raw = file.read_bytes()
    need(len(raw) <= limit)
    return raw


def write(base, name, data):
    need(data)
    file = path(base, name)
    with file.open("xb") as handle:
        need(handle.write(data) == len(data))
        handle.flush()
        os.fsync(handle.fileno())
    need(file.read_bytes() == data, "Short write")


def instant():
    return datetime.now(timezone.utc).isoformat()


def when(text):
    t = datetime.fromisoformat(text)
    need(t.tzinfo == timezone.utc)
    return t.timestamp()


def retry_after(headers):
    value = headers.get("Retry-After")
    if not value:
        return 0
    if value.strip().isdigit():
        return int(value.strip())
    try:
        return max(0, int(parsedate_to_datetime(value).timestamp()-time.time())+1)
    except (ValueError, TypeError, OverflowError):
        return None


class Direct(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def download(url, limit):
    need(url.startswith((SOURCE, MED)) and ".." not in url)
    request = Request(url, headers={"User-Agent": "VenusFactory2-literature-audit/1.0",
                                    "Accept-Encoding": "identity"})
    try:
        with build_opener(Direct).open(request, timeout=75) as response:
            need(response.status == 200 and response.url == url)
            data = response.read(limit+1)
            length = response.headers.get("Content-Length")
            if not data or len(data) > limit or (length is not None and len(data) != int(length)):
                return "invalid_size", None, b""
            return "ok", 0, data
    except HTTPError as err:
        with err:
            return "http_"+str(err.code), retry_after(err.headers) if err.code in STATUS_RETRY else None, b""
    except (ssl.SSLError, URLError, HTTPException, OSError) as err:
        if isinstance(getattr(err, "reason", err), ssl.SSLError):
            return "tls", None, b""
        return "transport", 0, b""


def attempt(base, name, url, size, number, wait, get):
    # An unfinished reservation is a hard stop. Only a recorded transient
    # failure permits another request for a resource.
    tag = name+f".try{number}"
    start = path(base, tag+".begin")
    done = path(base, tag+".json")
    if not start.exists():
        need(get is not None and not done.exists() and not path(base, name).exists(), "Missing attempt")
        delay = max(0.0, wait-time.time())
        if delay > 0:
            time.sleep(delay+0.02)
        head = dict(source=digest(url.encode()), started=instant(), attempt=number)
        need(when(head["started"]) >= wait)
        write(base, start.name, encoded(head))
        status, retry, raw = get(url, size)
        end = instant()
        if status == "ok":
            need(0 < len(raw) <= size)
            write(base, name, raw)
        else:
            need(not raw)
        result = dict(reservation=digest(encoded(head)), status=status, ended=end, retry=retry,
                      length=len(raw), sha256=digest(raw))
        write(base, done.name, encoded(result))
    a, b = content(base, start.name), content(base, done.name)
    first, last = json.loads(a), json.loads(b)
    need(a == encoded(first) and b == encoded(last))
    need(first == dict(source=digest(url.encode()), started=first["started"], attempt=number))
    need(set(last) == {"reservation", "status", "ended", "retry", "length", "sha256"})
    need(last["reservation"] == digest(a) and when(last["ended"]) >= when(first["started"]) >= wait)
    status = last["status"]
    if status == "ok":
        data = content(base, name, size)
        need(len(data) == last["length"] and digest(data) == last["sha256"] and last["retry"] == 0)
    else:
        data = b""
        need(last["length"] == 0 and last["sha256"] == digest(b""))
        need(status in ("invalid_size", "tls", "transport") or re.fullmatch("http_[1-5][0-9][0-9]", status))
        if last["retry"] is not None:
            need(type(last["retry"]) is int and last["retry"] >= 0)
            need(status == "transport" or status in {"http_"+str(c) for c in STATUS_RETRY})
    return first, last, data


def identifiers(raw):
    ids = raw.decode("ascii").splitlines()
    need(all(re.fullmatch("[1-9][0-9]{0,8}", n.strip()) for n in ids))
    result = {n.strip() for n in ids}
    need(len(ids) == len(result) and result, "Duplicate article number")
    return result


def files(base, get=None):
    trace, counts, known, ready = [], Counter(), set(), 0.0

    def obtain(name, url, kind):
        nonlocal ready
        need(name not in known)
        for n in range(1, ATTEMPTS+1):
            start, last, body = attempt(base, name, url, LIMITS[kind], n, ready, get)
            known.update((name+f".try{n}.begin", name+f".try{n}.json"))
            trace.append((name, start, last))
            counts[last["status"]] += 1
            ready = when(start["started"])+2
            if body:
                known.add(name)
                if get and len(trace) % 25 == 0:
                    print("Completed requests", len(trace), flush=True)
                return body
            need(last["retry"] is not None and n < ATTEMPTS, "Unavailable resource")
            ready = max(ready, when(last["ended"])+max(3**n, last["retry"]))
        raise AssertionError("Unreachable")

    fit = identifiers(obtain("train.lst", SOURCE+"Pmidlist.Train.txt", "list"))
    test = identifiers(obtain("test.lst", SOURCE+"Pmidlist.Test.txt", "list"))
    need(len(fit) == 450 and len(test) == 100 and fit.isdisjoint(test), "NLM split")
    for idx, number in enumerate(sorted(fit | test, key=int)):
        raw = obtain(f"a{idx:03}.xml", SOURCE+"Corpus/"+number+".BioC.XML", "xml")
        need(raw.lstrip().startswith((b"<?xml", b"<collection", b"<document", b"<!DOCTYPE", b"\xef\xbb\xbf")))
    parts = {}
    for k in ("all", "trng", "dev", "test"):
        parts[k] = identifiers(obtain("mm_"+k+".lst", MED+"corpus_pubtator_pmids_"+k+".txt", "list"))
    total = parts.pop("all")
    need(set.union(*parts.values()) == total and len(total) == sum(map(len, parts.values())) == 4392,
         "MedMentions split")
    need(obtain("mm.gz", MED+"corpus_pubtator.txt.gz", "gz")[:2] == b"\x1f\x8b", "Invalid archive")
    need(counts["ok"] == 557)
    return known, dict(attempts=len(trace), status=dict(counts), log=digest(encoded(trace)),
                       first=trace[0][1]["started"], last=trace[-1][2]["ended"],
                       version=VERSION, partitions={k: len(v) for k, v in parts.items()})


def run(base, admission, signature, fetch=False):
    need(base == base.resolve() and base.is_dir() and not base.is_symlink())
    need(HERE.parents[2] not in base.parents and base != HERE.parents[2])
    need(admission == admission.resolve() and admission.name == "admission.json")
    meta = content(admission.parent, "admission.json", 128*1024)
    gate = json.loads(meta)
    need(digest(meta) == signature and gate["admitted"] is True and gate["failures"] == [],
         "Admission not confirmed")
    lock = dict(gate=signature, source={n: digest(content(HERE, n, 100000))
                                       for n in ("SAMPLE.md", "ANALYSIS.md", "acquire.py")})
    if fetch and not path(base, "plan.json").exists():
        need(not any(base.iterdir()), "Use an empty location")
        write(base, "plan.json", encoded(lock))
    need(content(base, "plan.json") == encoded(lock), "Changed plan")
    names, report = files(base, download if fetch else None)
    report["plan"] = digest(encoded(lock))
    if fetch and not path(base, "complete.json").exists():
        write(base, "complete.json", encoded(report))
    need(content(base, "complete.json") == encoded(report), "Changed acquisition")
    need(names | {"plan.json", "complete.json"} == {f.name for f in base.iterdir()})
    print("Verified archive", digest(encoded(report)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("admission", type=Path)
    parser.add_argument("signature")
    parser.add_argument("--fetch", action="store_true", help="Opt in to the public HTTPS requests.")
    args = parser.parse_args()
    need(__debug__)
    run(args.folder, args.admission, args.signature, args.fetch)


if __name__ == "__main__":
    main()
