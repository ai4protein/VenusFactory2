"""Read a fixed list of public NLM metadata shards, with no paper text retained."""

from collections import Counter
from datetime import datetime
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import time
from urllib import error, request
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent
PRIVATE = ROOT.parents[3] / "heading-link-input"
CITATIONS = ROOT.parent / "citation-feedback"
sys.path.insert(0, str(CITATIONS))
from transport import RefuseRedirect, append, digest, lines, need, pack, stamp, write  # noqa: E402

PREFIX = "https://ftp.ncbi.nlm.nih.gov/pubmed/baseline/"
PILOT = (181, 359, 557)
LOG = ROOT / "pilot_requests.jsonl"
CENSUS = ROOT / "pilot.json"
LIMIT = 65 * 1024 * 1024
CHUNK = 256 * 1024


def name(index):
    need(type(index) is int and 1 <= index <= 1334)
    return f"pubmed26n{index:04d}.xml.gz"


def path(folder, index):
    need(not folder.is_symlink() and folder.resolve() == folder.absolute())
    p = folder / (name(index) + ".keys.json")
    need(not p.is_symlink())
    return p


def provider_digest(token, filename):
    need(len(token) <= 4096)
    words = re.findall(r"\b[0-9a-fA-F]{32}\b", token.decode("ascii"))
    need(len(words) == 1)
    rest = token.decode("ascii").replace(words[0], "").strip()
    need(rest in ("", filename, "*" + filename, f"MD5 ({filename}) =", f"MD5({filename})="))
    return words[0].lower()


def integrity(raw, target):
    # The NLM file companion uses MD5 for accidental transfer corruption.
    # SHA-256 additionally binds the exact object to this study's receipt.
    need(hashlib.md5(raw, usedforsecurity=False).hexdigest() == target, "file checksum")
    return digest(raw)


class Reader:
    def __init__(self, ledger):
        self.ledger = ledger
        self.opener = request.build_opener(RefuseRedirect)
        self.earliest = 0
        self.stopped = False
        self.selected = set()

    def once(self, url, limit):
        req = request.Request(
            url,
            headers={
                "User-Agent": "VenusFactory2-BibliographicAudit/1.0",
                "Accept-Encoding": "identity",
            },
        )
        received = bytearray()
        with self.opener.open(req, timeout=90) as r:
            need(r.status == 200 and r.geturl() == url)
            expect = int(r.headers["Content-Length"]) if r.headers.get("Content-Length") else None
            need(expect is None or 0 < expect <= limit)
            while chunk := r.read(CHUNK):
                need(len(received) + len(chunk) <= limit)
                received.extend(chunk)
            if not received or (expect is not None and expect != len(received)):
                raise EOFError("truncated response")
        return received

    def get(self, index, aux):
        item = name(index) + (".md5" if aux else "")
        need(not self.stopped and item not in self.selected)
        self.selected.add(item)
        for attempt in range(1, 4):
            time.sleep(max(0, self.earliest - time.monotonic()))
            payload = dict(item=item, attempt=attempt)
            append(self.ledger, dict(event="start", utc=stamp(), **payload))
            start = time.monotonic()
            self.earliest = start + 1.02
            try:
                data = self.once(PREFIX + item, 4096 if aux else LIMIT)
            except BaseException as exc:
                code = getattr(exc, "code", None)
                if isinstance(exc, error.HTTPError):
                    exc.close()
                hard = code in (400, 401, 403, 404, 410, 429) or attempt == 3
                self.stopped = hard or not isinstance(
                    exc, (error.URLError, OSError, EOFError, TimeoutError)
                )
                append(
                    self.ledger,
                    dict(
                        event="failure",
                        utc=stamp(),
                        status=code,
                        error=type(exc).__name__,
                        stop=self.stopped,
                        **payload,
                    ),
                )
                if self.stopped:
                    raise
                self.earliest = time.monotonic() + 2**attempt
            else:
                append(
                    self.ledger,
                    dict(
                        event="received",
                        utc=stamp(),
                        size=len(data),
                        sha256=digest(data),
                        **payload,
                    ),
                )
                return data
        raise ValueError("incomplete")

    def read(self, index, folder, projection):
        output = path(folder, index)
        need(not output.exists())
        aux = self.get(index, True)
        try:
            checksum = provider_digest(aux, name(index))
        except Exception as exc:
            self.stopped = True
            append(
                self.ledger,
                dict(event="invalid_companion", part=index, error=type(exc).__name__, utc=stamp()),
            )
            raise
        data = self.get(index, False)
        try:
            content = integrity(data, checksum)
            result, rows = projection(articles(data))
            need(rows)
            write(output, rows)
            receipt = dict(
                part=index,
                companion=digest(aux),
                checksum=checksum,
                source=content,
                projection=digest(pack(rows)),
                summary=result,
            )
        except BaseException as exc:
            self.stopped = True
            append(
                self.ledger,
                dict(event="rejected", part=index, error=type(exc).__name__, utc=stamp()),
            )
            raise
        append(self.ledger, dict(event="recorded", utc=stamp(), **receipt))
        print(
            "part",
            index,
            "received",
            len(data),
            "records",
            result["records"],
            "retained",
            len(rows),
            flush=True,
        )
        return receipt


def articles(data):
    parser = ET.XMLPullParser(("start", "end"))
    root, stack, n, total, tail = None, [], 0, 0, b""
    with gzip.GzipFile(fileobj=io.BytesIO(data)) as stream:
        while chunk := stream.read(CHUNK):
            total += len(chunk)
            need(total <= 850 * 1024 * 1024)
            combined = tail + chunk
            need(b"\x00" not in chunk and b"<!ENTITY" not in combined.upper())
            need(not re.search(rb"<!DOCTYPE\s[^>]*\[", combined, re.I))
            tail = combined[-1024:]
            parser.feed(chunk)
            for action, node in parser.read_events():
                if action == "start":
                    if root is None:
                        root = node
                        need(root.tag == "PubmedArticleSet")
                    stack.append(node)
                else:
                    need(stack.pop() is node)
                    if len(stack) == 1:
                        need(
                            node.tag == "PubmedArticle" and node.find("MedlineCitation") is not None
                        )
                        n += 1
                        yield node
                        node.clear()
                        root.remove(node)
    parser.close()
    need(not stack and n > 0 and root is not None)


def med_id(c):
    value = c.findtext("PMID")
    need(value and re.fullmatch(r"[1-9][0-9]{0,8}", value))
    return value


def pilot(nodes):
    years, counts, ids = Counter(), Counter(), []
    for node in nodes:
        item = node.find("MedlineCitation")
        year = item.findtext("Article/Journal/JournalIssue/PubDate/Year") or ""
        years[year if re.fullmatch(r"\d{4}", year) else "missing"] += 1
        counts["english"] += item.findtext("Article/Language") == "eng"
        counts["medline"] += item.get("Status") == "MEDLINE"
        counts["manual"] += item.get("IndexingMethod") == "Manual"
        ids.append(digest(("med/" + med_id(item)).encode("ascii")))
    need(len(ids) == len(set(ids)))
    return dict(records=len(ids), years=years, flags=counts), ids


def inspect(log, numbers, folder=None, prefix=()):
    order = iter([*prefix, *lines(log)])
    results = []
    previous = None
    for i in numbers:
        pair = []
        for suffix in (".md5", ""):
            for attempt in range(1, 4):
                start = next(order)
                when = datetime.fromisoformat(start["utc"])
                need(
                    when.tzinfo is not None
                    and (previous is None or (when - previous).total_seconds() >= 1)
                )
                previous = when
                need(
                    start
                    == dict(item=name(i) + suffix, event="start", attempt=attempt, utc=start["utc"])
                )
                end = next(order)
                need(end["attempt"] == attempt and end["item"] == start["item"])
                need(datetime.fromisoformat(end["utc"]) >= when)
                if end["event"] == "received":
                    need(0 < end["size"] <= (4096 if suffix else LIMIT))
                    need(re.fullmatch(r"[a-f0-9]{64}", end["sha256"]))
                    pair.append(end["sha256"])
                    break
                need(end["event"] == "failure" and end["stop"] is False)
                need(end.get("status") not in (400, 401, 403, 404, 410, 429) and attempt < 3)
        record = next(order)
        need(record["event"] == "recorded" and record["part"] == i)
        need(pair == [record["companion"], record["source"]])
        need(re.fullmatch(r"[a-f0-9]{32}", record["checksum"]))
        if folder is not None:
            raw = path(folder, i).read_bytes()
            need(digest(raw) == record["projection"])
        results.append({k: v for k, v in record.items() if k not in ("event", "utc")})
    need(next(order, None) is None)
    return results


DIAGNOSTIC = ROOT / "companion_diagnostic.jsonl"
AFTER = ROOT / "calendar_requests.jsonl"
KNOWN = b"MD5(pubmed26n0181.xml.gz)= 990706621dd6b357d7f3fe9c43dea567\n"


def recovery():
    need(
        digest(LOG.read_bytes())
        == "b0954416baaef2fce24accb378f5a0a96627dc49afee68a555eb93c14e9d4920"
    )
    need(
        digest(DIAGNOSTIC.read_bytes())
        == "9635674dfb0b6591efdbfa45251b4573d489fc94f15155126f5f4e7fdce361dc"
    )
    previous, verified = lines(LOG), lines(DIAGNOSTIC)
    need(previous[-1]["event"] == "invalid_companion" and previous[-1]["part"] == PILOT[0])
    need(len(previous) == 3 and len(verified) == 2)
    for row in (previous[1], verified[1]):
        need(row["sha256"] == digest(KNOWN) and row["size"] == len(KNOWN))
        need(row["item"] == name(PILOT[0]) + ".md5")
    return verified


class Calendar(Reader):
    def get(self, index, aux):
        if index == PILOT[0] and aux:
            recovery()
            item = name(index) + ".md5"
            need(item not in self.selected and not self.stopped)
            self.selected.add(item)
            return KNOWN
        return super().get(index, aux)


def pilot_run(online=False, private=False):
    folder = PRIVATE / "calendar"
    prefix = recovery()
    if online:
        need(not any(p.exists() or p.is_symlink() for p in (AFTER, CENSUS)))
        need(not PRIVATE.is_symlink() and not folder.is_symlink() and not list(folder.iterdir()))
        r = Calendar(AFTER)
        for n in PILOT:
            r.read(n, folder, pilot)
    results = inspect(AFTER, PILOT, folder if private or online else None, prefix)
    result = dict(
        parts=results,
        ledger={f.name: digest(f.read_bytes()) for f in (LOG, DIAGNOSTIC, AFTER)},
        method=digest(Path(__file__).read_bytes()),
    )
    if online:
        write(CENSUS, result)
    need(CENSUS.read_bytes() == pack(result))
    for row in results:
        a = row["summary"]
        need(a["records"] == sum(a["years"].values()))
        if private or online:
            ids = json.loads(path(folder, row["part"]).read_bytes())
            need(len(ids) == len(set(ids)) == a["records"])
        print(
            row["part"],
            a["records"],
            a["flags"],
            "most frequent years",
            Counter(a["years"]).most_common(4),
        )


if __name__ == "__main__":
    argv = sys.argv[1:]
    need(argv in (["--pilot"], ["--check"], ["--public"]))
    pilot_run(argv == ["--pilot"], argv == ["--check"])
