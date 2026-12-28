"""Cross-check two public mirrors and count article numbers, without judgments."""
from collections import Counter
from pathlib import Path
import re
import sys
from urllib.request import build_opener

from supplement import HERE, SORT, Direct, digest, header, log, need, pack, retrieve, save, workbook

PUBLISHER = "https://static-content.springer.com/esm/art%3A10.1186%2F1471-2105-12-482/MediaObjects/12859_2011_5122_MOESM4_ESM.XLS"
PIN = "28287cd25b1af0c1fdc36457cd6de2bb127c995dcbe3b66932ca5a2f92f46b4c"
STATED = 89884


def publisher(path):
    log(path, dict(stage="publisher", state="begin"))
    try:
        with build_opener(Direct).open(PUBLISHER, timeout=50) as response:
            need(response.status == 200 and response.url == PUBLISHER)
            raw = response.read(8_000_001)
            need(raw.startswith(bytes.fromhex("d0cf11e0a1b11ae1")) and len(raw) < 8_000_001)
        match = digest(raw) == PIN
        log(path, dict(stage="publisher", state="received", size=len(raw), same=match,
                       sha256=digest(raw)))
        return match
    except Exception as exc:
        if hasattr(exc, "close"):
            exc.close()
        log(path, dict(stage="publisher", state="failed", kind=type(exc).__name__,
                       http=getattr(exc, "code", None)))
        return None


def canonical(x):
    if type(x) in (float, int) and 1 <= x < 10**9 and int(x) == x:
        return str(int(x))
    if type(x) is str and re.fullmatch(r"[1-9][0-9]{0,8}", x.strip()):
        return x.strip()
    return None


def select(worksheet):
    need(worksheet.ncols == 2 and header(worksheet, 0))
    counts = Counter(canonical(worksheet.cell_value(r, 0)) for r in range(1, worksheet.nrows))
    invalid = counts.pop(None, 0)
    order = lambda x:digest(SORT+x.encode("ascii"))
    unique = sorted((i for i, n in counts.items() if n == 1), key=order)
    return unique, dict(data_rows=worksheet.nrows-1, invalid=invalid, distinct=len(counts),
                        duplicate_keys=sum(n > 1 for n in counts.values()),
                        duplicate_rows=sum(n for n in counts.values() if n > 1),
                        unique=len(unique), unique_pin=digest(pack(unique)))


def inventory(wheel, log_path):
    data = retrieve(log_path, PIN)
    with workbook(wheel, data) as book:
        need(book.nsheets == 1)
        unique, info = select(book.sheet_by_index(0))
    need(info["data_rows"] == 65535)
    return unique, info


def main(wheel):
    events = HERE/"roster.jsonl"
    status = publisher(events)
    try:
        _, info = inventory(wheel, events)
        summary = dict(stated=STATED, layout_pin=PIN, publisher_match=status, **info)
        print(save(HERE/"roster.json", summary))
        print(summary)
    except Exception as e:
        log(events, dict(stage="roster", state="failed", kind=type(e).__name__))
        raise RuntimeError("Projection failed") from None


if __name__ == "__main__":
    need(len(sys.argv) == 2)
    main(Path(sys.argv[1]))
