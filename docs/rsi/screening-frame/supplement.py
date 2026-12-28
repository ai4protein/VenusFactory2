"""Project a public supplement to article identifiers in memory."""

from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys
from urllib.request import HTTPRedirectHandler, Request, build_opener

HERE = Path(__file__).resolve().parent
S4 = "https://pmc-oa-opendata.s3.amazonaws.com/PMC3314711.1/1471-2105-12-482-S4.XLS"
SIZE = 3343872
XL = "ea762c3d29f4cca48d82df517b6d89fbce4db3107f9d78713e48cd321d5c9aa9"
SORT = b"vf-frame-order-01/"


def need(valid):
    if not valid:
        raise ValueError("Article inventory check failed")


def digest(raw):
    return sha256(raw).hexdigest()


def pack(obj):
    return json.dumps(obj, separators=(",", ":"), sort_keys=True, allow_nan=False).encode()


def save(path, obj):
    data = pack(obj)
    with path.open("xb") as f:
        f.write(data)
    return digest(data)


def log(path, item):
    with path.open("ab") as f:
        f.write(pack(dict(item, time=datetime.now(timezone.utc).isoformat()))+b"\n")
        f.flush()
        os.fsync(f.fileno())


class Direct(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def retrieve(path, pin=None):
    log(path, dict(stage="supplement", state="begin"))
    try:
        with build_opener(Direct).open(Request(S4), timeout=60) as r:
            need(r.status == 200 and r.url == S4)
            data = r.read(SIZE+1)
        sha = digest(data)
        need(len(data) == SIZE and data.startswith(bytes.fromhex("d0cf11e0a1b11ae1")))
        need(pin is None or sha == pin)
        log(path, dict(stage="supplement", state="received", sha256=sha, size=len(data)))
        return data
    except Exception as e:
        if hasattr(e, "close"):
            e.close()
        log(path, dict(stage="supplement", state="failed", kind=type(e).__name__,
                       http=getattr(e, "code", None)))
        raise RuntimeError("Supplement unavailable or unexpected") from None


def workbook(path, data):
    need(digest(path.read_bytes()) == XL)
    sys.path.insert(0, str(path.resolve()))
    try:
        import xlrd
        need(xlrd.__version__ == "2.0.2" and xlrd.__file__.startswith(str(path.resolve())))
        return xlrd.open_workbook(file_contents=data, on_demand=True, logfile=NoneStream())
    finally:
        sys.path.pop(0)


class NoneStream:
    def write(self, data):
        return len(data)

    def flush(self):
        pass


def header(sheet, col):
    # Only test whether the header denotes the identifier. Never emit its value.
    first = sheet.cell_value(0, col) if sheet.nrows else ""
    return isinstance(first, str) and re.sub("[^a-z]", "", first.lower()) in {
        "pmid", "pmids", "pubmedid", "pubmedidentifier", "pubmedidentificationnumber"}


def inspect(wheel):
    log_path = HERE/"layout.jsonl"
    raw = retrieve(log_path)
    try:
        with workbook(wheel, raw) as book:
            result = []
            for i in range(book.nsheets):
                sheet = book.sheet_by_index(i)
                result.append(dict(rows=sheet.nrows, cols=sheet.ncols,
                                   identifiers=[j for j in range(sheet.ncols) if header(sheet, j)]))
                book.unload_sheet(i)
        log(log_path, dict(stage="schema", state="ok", shape=result))
        print(digest(raw), result)
    except Exception as e:
        log(log_path, dict(stage="schema", state="failed", kind=type(e).__name__))
        raise RuntimeError("Layout check failed") from None


if __name__ == "__main__":
    need(len(sys.argv)==2)
    inspect(Path(sys.argv[1]))
