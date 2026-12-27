"""Read-only restart preflight for a *stopped* reset-study collector.

No query is sent, nothing is repaired, and no sealed payload is opened. The
caller must independently establish process termination. A passing preflight
checks the persisted prefix and cannot certify the contents of the answer files.
"""
import argparse
import calendar
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.parse import urlencode


class UnsafeRestart(ValueError):
    """Do not retry the collector until the discrepancy has been investigated."""


def require(ok, reason):
    if not ok:
        raise UnsafeRestart(reason)


def digest(data):
    return sha256(data).hexdigest()


def fingerprint(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value)


def decoded(raw):
    # Exact round trip rejects duplicate keys, incomplete writes and extra bytes.
    data = json.loads(raw)
    expected = json.dumps(data, ensure_ascii=False, separators=(",", ":"),
                          sort_keys=True, allow_nan=False) + "\n"
    require(raw == expected.encode(), "noncanonical or incomplete record")
    return data


def direct(path):
    require(not path.is_symlink() and not getattr(path, "is_junction", lambda: False)(),
            "indirect path")


def read(path):
    direct(path)
    require(path.is_file() and path.stat().st_nlink == 1, "missing or indirect input")
    return path.read_bytes()


def stamp(kind, **params):
    base = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
    args = urlencode(dict(db="pubmed", tool="VenusFactory2Bibliometrics", **params))
    return digest((base + kind + ".fcgi?" + args).encode())


def schedule(folder, years, size):
    """Reconstruct the request order from the public query and local ID inputs."""
    searches, pages = [], []
    template = '("protein"[Title] OR "proteins"[Title]) AND english[la] AND {}[dp] AND medline[sb]'
    for year in years:
        union = set()
        for month in range(13):
            date = str(year)
            if month:
                last = calendar.monthrange(year, month)[1]
                date = f"{year}/{month:02d}/01:{year}/{month:02d}/{last}"
            raw = read(folder / f"{year}-{month:02d}.json")
            record = decoded(raw)
            ids = record["ids"]
            require(record["period"] == date and type(record["total"]) is int
                    and type(ids) is list and all(re.fullmatch("[1-9][0-9]*", i) for i in ids)
                    and len(set(ids)) == len(ids) == (record["total"] if month else 0),
                    "invalid search input")
            if not month:
                count = record["total"]
            union.update(ids)
            key = stamp("esearch", retmode="json", term=template.format(date),
                        retmax=9999 if month else 0)
            searches.append((key, digest(raw)))
        keys = decoded(read(folder / f"{year}-ids.json"))
        require(keys == sorted(union, key=int) and len(keys) == count > 0, "annual ID mismatch")
        for start in range(0, count, size):
            group = keys[start:start+size]
            label = f"{year}-{start//size:04d}.json"
            key = stamp("efetch", id=",".join(group), retmode="xml")
            pages.append((key, label, group))
    return searches, pages


def replay(raw, searches, pages):
    """Failed requests may be pending only at the next expected position."""
    completed = {}
    expected = [("esearch", k) for k, _ in searches] + [("efetch", k) for k, _, _ in pages]
    require(len(set(expected)) == len(expected), "ambiguous request identities")
    failures, pending, last = 0, False, None
    for line in raw.splitlines(keepends=True):
        event = decoded(line)
        t = datetime.fromisoformat(event["at"])
        require(t.tzinfo and (last is None or last <= t), "nonchronological receipt")
        last = t
        key = event["request"]
        require(key not in completed, "duplicate request after success")
        pos = len(completed)
        require(pos < len(expected) and (event["endpoint"], key) == expected[pos]
                and type(event["attempt"]) is int and 1 <= event["attempt"] <= 4,
                "unexpected or out-of-order request")
        if "projected" not in event:
            require(event.get("status") not in (401, 403, 404), "non-retryable response")
            failures += 1
            pending = True
            continue
        require("error" not in event and fingerprint(event.get("response"))
                and fingerprint(event["projected"]), "malformed success")
        completed[key] = event["projected"]
        pending = False
    for key, checksum in searches:
        require(completed.pop(key, None) == checksum, "missing or changed monthly projection")
    return completed, failures, pending


def check_files(folder, expected):
    # Do this before loading page inputs. A missing, partial or extra file must
    # never cause a previously successful HTTP request to be silently repeated.
    for kind in ("inputs", "sealed", "receipts"):
        directory = folder / kind
        direct(directory)
        if not directory.exists() and not expected:
            continue
        require(directory.is_dir(), "missing page directory")
        paths = list(directory.iterdir())
        found = {p.name for p in paths}
        require(not expected - found, f"orphaned success without {kind} file")
        require(not found - expected, f"unmatched file in {kind}")
        for path in paths:
            direct(path)
            require(path.is_file() and path.stat().st_size > 0, f"missing or empty {kind} file")


def audit(folder, years, size):
    direct(folder)
    log = folder / "metadata.jsonl"
    raw = read(log)
    searches, pages = schedule(folder, years, size)
    completed, failures, pending = replay(raw, searches, pages)
    n = len(completed)
    check_files(folder, {name for _, name, _ in pages[:n]})
    manifests = {y: {} for y in years}
    for request, name, ids in pages[:n]:
        rc = read(folder / "receipts" / name)
        ticket = decoded(rc)
        require(ticket["request"] == request and ticket["projected"] == completed[request]
                and fingerprint(ticket["sealed"]), "receipt binding mismatch")
        inputs = read(folder / "inputs" / name)
        require(digest(inputs) == ticket["inputs"], "changed anonymous page")
        require([r["id"] for r in decoded(inputs)] == ids, "page ID order mismatch")
        manifests[int(name[:4])][name] = digest(rc)
    expected_names = {f"{y}-pages.json" for y in years}
    require(all(p.name in expected_names for p in folder.glob("*-pages.json")),
            "unexpected annual manifest")
    for year in years:
        path = folder / f"{year}-pages.json"
        direct(path)
        end = sum(int(name[:4]) <= year for _, name, _ in pages)
        if path.exists():
            require(n >= end and decoded(read(path)) == manifests[year],
                    "partial or changed annual manifest")
        else:
            # Last page committed just before the year manifest was written.
            require(n < end or (n == end and not pending), "missing earlier annual manifest")
    require(read(log) == raw, "log changed during preflight")
    return dict(verified_pages=n, scheduled_pages=len(pages), failed_attempts=failures,
                pending_retry=pending, next_page=pages[n][1] if n < len(pages) else None,
                sealed_contents_checked=False, log_sha256=digest(raw))


def check_receipts(folder, *, confirmed_stopped=False):
    require(confirmed_stopped is True, "establish collector termination before checking files")
    try:
        return audit(Path(folder), range(1990, 2008), 180)
    except UnsafeRestart:
        raise
    except (OSError, KeyError, ValueError, TypeError, AttributeError, OverflowError) as exc:
        raise UnsafeRestart(f"unreadable or malformed archive ({type(exc).__name__})") from None


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--confirmed-stopped", action="store_true", required=True)
    options = parser.parse_args()
    try:
        report = check_receipts(options.folder, confirmed_stopped=options.confirmed_stopped)
    except UnsafeRestart as problem:
        parser.exit(1, f"Unsafe restart: {problem}\n")
    print(json.dumps(report, sort_keys=True))
