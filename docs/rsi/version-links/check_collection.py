"""Independently check the closed 2019–2021 Europe PMC projection archive.

No network or raw response input. A response digest can be checked for form
and consistency of the receipt, not against unretained bytes. The source and
publication year are checked from the request and projected fields. This
cannot verify the publisher's assertions or recover omitted response fields.
"""
from collections import Counter
from datetime import date, datetime, timedelta
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.parse import quote_plus


HERE = Path(__file__).resolve().parent
CACHE = HERE.parents[3]/"version-link-validation"/"development"
ENDPOINT = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
BASE_FIELDS = {"name", "request", "stage", "attempt", "time"}
COMMON = {"number", "title", "doi", "tokens", "literal", "date", "links", "others", "ambiguous"}
IDENTIFIER = {"MED": re.compile(r"[1-9][0-9]{0,10}"),
              "PPR": re.compile(r"PPR[1-9][0-9]{0,10}")}
LITERAL = {sha256(("record-link/v1/"+t).encode()).hexdigest()[:24] for t in ("protein", "proteins")}


def require(ok, reason):
    if not ok:
        raise ValueError("Collection audit failed at " + reason)


def encode(data):
    return (json.dumps(data, sort_keys=True, allow_nan=False, separators=(",", ":"))+"\n").encode()


def digest(blob):
    return sha256(blob).hexdigest()


def decode(blob):
    try:
        value = json.loads(blob)
        require(encode(value) == blob, "canonical serialization")
    except (TypeError, ValueError, RecursionError):
        raise ValueError("Invalid projection or receipt encoding") from None
    return value


def hashed(value, width=64):
    return type(value) is str and len(value) == width and re.fullmatch("[0-9a-f]+", value) is not None


def ids(values, source):
    return (type(values) is list
            and all(type(x) is str and IDENTIFIER[source].fullmatch(x) for x in values)
            and values == sorted(set(values)))


def check_record(row, year):
    """Check the allowlist, not raw title/DOI reconstruction."""
    med = year is not None
    src, other = ("MED", "PPR") if med else ("PPR", "MED")
    fields = {"year", "venue", "elife"} if med else {"family", "family_missing"}
    require(type(row) is dict and set(row) == COMMON | fields, "record fields")
    require(ids([row["number"]], src) and ids(row["links"], other)
            and ids(row["others"], other), "link identifiers")
    require(all(row[k] == "" or hashed(row[k]) for k in ("title", "doi")), "alias hashes")
    tokens = row["tokens"]
    require(type(tokens) is list and all(hashed(x, 24) for x in tokens)
            and bool(tokens) == bool(row["title"]), "title projection")
    require(row["literal"] is (not LITERAL.isdisjoint(tokens)) and type(row["ambiguous"]) is bool,
            "literal or ambiguity flag")
    when = row["date"]
    try:
        valid = when == "" or date.fromisoformat(when).isoformat() == when
    except (TypeError, ValueError):
        valid = False
    require(valid, "bibliographic date")
    if med:
        # The first publication date and the catalog publication year can differ.
        require(type(row["year"]) is int and row["year"] == year, "annual source")
        require(type(row["elife"]) is bool and (row["venue"] == "" or hashed(row["venue"])), "venue")
    else:
        require(ids(row["family"], "PPR") and row["number"] in row["family"]
                and type(row["family_missing"]) is bool, "version membership")


def request_digest(phrase, page_size, cursor):
    # Preserve parameter order and form-encode cursor marks, including '+', '/' and '='.
    url = (ENDPOINT+"?query="+quote_plus(phrase)+"&resultType=core&format=json&pageSize="
           +str(page_size)+"&cursorMark="+quote_plus(cursor))
    return digest(url.encode("ascii"))


class Sequence:
    """Consume one complete run of attempts for each independently derived page."""

    def __init__(self, log, load):
        self.events = iter(log)
        self.names = set()
        self.previous = None
        self.load = load

    def event(self, name, key, attempt):
        item = next(self.events, None)
        require(type(item) is dict and BASE_FIELDS <= set(item)
                and item["name"] == name and item["request"] == key
                and type(item["attempt"]) is int and item["attempt"] == attempt,
                "query, order or attempt")
        try:
            stamp = datetime.fromisoformat(item["time"])
        except (ValueError, TypeError):
            raise ValueError("Invalid receipt time") from None
        require(stamp.utcoffset() == timedelta(0) and (self.previous is None or stamp >= self.previous),
                "receipt chronology")
        self.previous = stamp
        return item

    def page(self, name, key):
        require(name not in self.names, "second successful page")
        self.names.add(name)
        for attempt in range(1, 5):
            start = self.event(name, key, attempt)
            require(set(start) == BASE_FIELDS and start["stage"] == "start", "attempt start")
            end = self.event(name, key, attempt)
            stage = end["stage"]
            if stage == "interrupted":
                require(set(end) == BASE_FIELDS, "interruption")
                continue
            received = {"received", "size"}
            if received.intersection(end):
                require(received <= set(end) and hashed(end["received"]) and type(end["size"]) is int
                        and 0 <= end["size"] <= 40_000_000, "response receipt")
            if stage == "failed":
                fields = BASE_FIELDS | {"status", "error"}
                require(set(end) in (fields, fields | received)
                        and type(end["error"]) is str and re.fullmatch("[A-Za-z_][A-Za-z_0-9]*", end["error"]),
                        "failure receipt")
                status = end["status"]
                require(status is None or type(status) is int and 100 <= status <= 599, "error status")
                require(end["error"] != "ValueError" and
                        (end["error"] != "HTTPError" or status in (408, 429, 500, 502, 503, 504)),
                        "retry after terminal error")
                require((status == 200) == ("received" in end), "partial receipt")
                continue
            require(stage == "ok" and set(end) == BASE_FIELDS | received | {"status", "projection"}
                    and type(end["status"]) is int and end["status"] == 200 and end["size"] > 0,
                    "successful completion")
            blob = self.load(name)
            require(digest(blob) == end["projection"], "projection hash")
            data = decode(blob)
            require(type(data) is dict and set(data) == {"cursor", "rows", "size"}
                    and type(data["size"]) is int and data["size"] >= 0
                    and type(data["rows"]) is list and type(data["cursor"]) is str,
                    "page fields")
            return data
        raise ValueError("Exhausted attempts without completion")


def replay(log, load):
    reader = Sequence(log, load)
    articles, previous = [], set()
    counts, pages = {}, {}
    for year in (2019, 2020, 2021):
        phrase = (f"SRC:MED AND HAS_PREPRINT:Y AND PUB_YEAR:{year} "
                  "AND (TITLE_ABS:protein OR TITLE_ABS:proteins)")
        cursor, cursors = "*", set()
        remaining = None
        while remaining is None or remaining:
            require(cursor and cursor not in cursors, "MED cursor")
            page = reader.page(f"med-{year}-{len(cursors):04d}", request_digest(phrase, 200, cursor))
            cursors.add(cursor)
            if remaining is None:
                counts[year] = remaining = page["size"]
            require(page["size"] == counts[year] and len(page["rows"]) == min(remaining, 200),
                    "MED coverage")
            for row in page["rows"]:
                check_record(row, year)
                require(row["number"] not in previous, "duplicate MED across pages or years")
                previous.add(row["number"])
                articles.append(row)
            remaining -= len(page["rows"])
            cursor = page["cursor"]
        pages[year] = len(cursors)
        require(len(cursors) == max(1, (counts[year]+199)//200), "annual page count")

    wanted = {link for article in articles for link in article["links"]}
    require(wanted, "no incoming references")
    found, lookups = {}, []
    for attempt in (1, 2):
        pending = sorted(wanted.difference(found))
        before = len(found)
        for index in range(0, len(pending), 80):
            subset = pending[index:index+80]
            phrase = "SRC:PPR AND (EXT_ID:"+" OR EXT_ID:".join(subset)+")"
            page = reader.page(f"ppr-{attempt}-{index//80:04d}", request_digest(phrase, 80, "*"))
            require(page["size"] == len(page["rows"]) <= len(subset), "PPR lookup size")
            for row in page["rows"]:
                check_record(row, None)
                number = row["number"]
                require(number in subset and number not in found, "unrequested or duplicate PPR")
                found[number] = row
        lookups.append(dict(requested=len(pending), pages=(len(pending)+79)//80,
                            returned=len(found)-before, missing=len(wanted)-len(found)))
    sentinel = object()
    require(next(reader.events, sentinel) is sentinel, "additional request")
    report = dict(med=len(articles), unique_med=len(previous), by_year=counts,
                  ppr_requested=len(wanted), ppr_returned=len(found), unresolved=len(wanted)-len(found),
                  literal_title=sum(row["literal"] for row in articles),
                  missing_venue=sum(row["venue"] == "" for row in articles),
                  stages=dict(Counter(e["stage"] for e in log)), med_projection=digest(encode(articles)),
                  preprint_projection=digest(encode(found)), log=digest(encode(log)))
    return report, dict(med_pages=pages, preprint_passes=lookups), reader.names


def read(path):
    require(path.is_file() and not path.is_symlink(), "indirect or missing file")
    return path.read_bytes()


def verify(base=HERE, cache=CACHE):
    """Read only a completed run. No calls to the acquisition or screening code."""
    public = read(base/"collection.json").replace(b"\r\n", b"\n")
    log = decode(read(base/"collection_log.json").replace(b"\r\n", b"\n"))
    require(type(log) is list and not cache.is_symlink() and not cache.parent.is_symlink(),
            "archive inputs")
    require(read(cache/"attempts.jsonl") == b"".join(encode(e) for e in log), "public/private log")
    report, counts, names = replay(log, lambda name: read(cache/(name+".json")))
    require({p.name for p in cache.iterdir()} == {"attempts.jsonl"} | {n+".json" for n in names},
            "unmatched files")
    require(encode(report) == public, "published aggregate")
    return dict(**report, **counts)


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2, sort_keys=True))
