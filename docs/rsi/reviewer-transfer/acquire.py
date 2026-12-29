"""Acquire two complete, date-bounded projections and retain every attempt."""
from datetime import date, timedelta
import json
import sys

from frame import ARCHIVE, HERE, WINDOWS, counts, digest, hashed, intake, need, pack, save
import sample

CACHE = sample.CACHE.parent / "reviewer-transfer"
LEDGER = HERE / "ranges.jsonl"
HISTORY = "c44d45994528f43ba6a08b05fb5f0acda084e277a7f96070bcc3743bfaebd610"


def history():
    # The released study used the same normalizer. Only identity fields enter.
    raw = (ARCHIVE / "ranges.jsonl").read_bytes()
    need(digest(raw) == HISTORY)
    log = list(map(json.loads, raw.splitlines()))
    n = sample.replay(log)["records"]
    previous = []
    for row in sample.verified(log):
        if row["stage"] == "divide" or row["total"] > sample.SIZE:
            continue
        path = sample.CACHE / ("range-%d.json" % row["page"])
        need(not path.is_symlink())
        body = path.read_bytes()
        need(digest(body) == row["digest"])
        block = json.loads(body)
        need(len(block["rows"]) == block["total"] == row["total"])
        for identifiers, _ in block["rows"]:
            previous.append({k: identifiers[k] for k in ("i", "t", "d", "c", "aliases")})
    need(len(previous) == n == 36109)
    return previous


def traverse(read, windows, totals):
    page = 0
    def visit(w, a, b):
        nonlocal page
        page += 1
        size = read(w, (a, b), page)
        if size is not None:
            need(type(size) is int and size >= 0)
            if size <= sample.SIZE:
                return size
        need(a < b)
        mid = a + (b - a) // 2
        both = visit(w, a, mid) + visit(w, mid + timedelta(1), b)
        need(size is None or size == both)
        return both
    for w, ((lo, hi), expected) in enumerate(zip(windows, totals, strict=True)):
        subtotal = 0
        for year in range(lo.year, hi.year + 1):
            for month in (1, 4, 7, 10):
                start = date(year, month, 1)
                end = date(year + int(month == 10), 1 if month == 10 else month + 3, 1)
                need(lo <= start < end and end - timedelta(1) <= hi)
                subtotal += visit(w, start, end - timedelta(1))
        need(subtotal == expected)
    return page


def log():
    return list(map(json.loads, LEDGER.read_bytes().splitlines())) if LEDGER.exists() else []


def append(row):
    intake.audit(row, ledger=LEDGER)


def validate(rows, complete=True):
    # Only terminal or properly closed request records are resumable.
    need(bool(rows) and (rows[-1]["stage"] == "complete") == complete)
    slices = sample.verified(rows)
    i = 0
    for row in rows:
        if row["stage"] == "request":
            need(row["page"] == i + 1)
            if row["state"] == "ok":
                need(row["http"] == 200 and row["length"] <= intake.LIMIT)
        if row["stage"] in ("slice", "divide"):
            i += 1
            need(i == row["page"])
    need(i == len(slices))
    def read(w, span, page):
        item = slices[page-1]
        need(item["request"] == hashed(sample.url(span)) and item["window"] == w)
        return item["total"]
    if complete:
        totals = counts()
        need(traverse(read, WINDOWS, totals) == len(slices))
        need(rows[-1]["slices"] == i and rows[-1]["totals"] == totals)
    return slices


def collect(live=False):
    totals = counts()
    need(totals == [30647, 21592])
    records = log()
    if not live:
        need(records)
    ready = validate(records, not live) if records else []
    if live:
        need(not CACHE.is_symlink())
        CACHE.mkdir(exist_ok=True)
        opener = intake.build_opener(intake.Direct())
    frames = [[], []]
    def read(w, span, page):
        dest = CACHE / ("range-%d.json" % page)
        need(not dest.is_symlink())
        meta = dict(window=w, page=page, state="ok", request=hashed(sample.url(span)))
        if page <= len(ready):
            item = ready[page-1]
            need(all(item[k] == v for k, v in meta.items()))
            if item["stage"] == "divide":
                return None
            raw = dest.read_bytes()
            need(digest(raw) == item["digest"])
            block = json.loads(raw)
            need(block["total"] == item["total"])
        else:
            need(live and not dest.exists())
            previous = intake.url
            try:
                intake.url = sample.url
                block = intake.fetch(opener, span, page, log=append, parser=sample.parse)
            except RuntimeError:
                last = log()[-4:]
                if not (span[0] < span[1] and len(last) == 4 and all(
                        r["stage"] == "request" and r["state"] == "failed"
                        and r["page"] == page and r["request"] == meta["request"]
                        and r["attempt"] == i and (r.get("http") in intake.TEMPORARY
                        or "http" not in r) for i, r in enumerate(last, 1))):
                    raise
                append(dict(meta, stage="divide", total=None))
                return None
            finally:
                intake.url = previous
            append(dict(meta, stage="slice", digest=save(dest, block), total=block["total"]))
            if page % 10 == 0:
                print("verified range", page, flush=True)
        if block["total"] <= sample.SIZE:
            need(len(block["rows"]) == block["total"])
            frames[w].extend(block["rows"])
        return block["total"]

    n = traverse(read, WINDOWS, totals)
    need(list(map(len, frames)) == totals)
    if live:
        append(dict(stage="complete", state="ok", slices=n, totals=totals))
    need(len(validate(log())) == n)
    return frames


if __name__ == "__main__":
    need(sys.argv[1:] in (["--collect"], ["--check"]))
    if sys.argv[1] == "--check":
        print(len(validate(log())), "ranges")
    else:
        need(not any(r["stage"] == "complete" for r in log()))
        try:
            collect(True)
        except BaseException as exc:
            append(dict(stage="stopped", state="failed", kind=type(exc).__name__))
            print("Stopped", type(exc).__name__, flush=True)
            raise SystemExit(1) from None
        print("complete", counts())
