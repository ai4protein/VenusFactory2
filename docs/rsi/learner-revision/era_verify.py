"""Offline consistency checks for the anonymous 1980–89 literature inventory.

Run from docs/rsi/learner-revision after all four public reports have closed.
No imports from collectors, projections, HTTP clients, cache or model files.
Public hashes bind the reports. Without identifiers one cannot prove the actual
membership/order of equal-sized requests or subsets, recompute response hashes,
or verify title matching, indexing provenance, journal identity or source truth.
A passing capacity bound is not a test of predictive or scientific performance.
"""

from collections import Counter
from datetime import date, datetime, timedelta
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.parse import quote_plus

CENSUS = "56ccaa7fc642a0db4a48580536ec1324575106931202b1e9d21e490dfcc996bc"
METADATA = "be2dfd7f8b00bdcc770ad0c77b4d1f48de3cc98e38d6f98c01fdbdae784ad0b5"
LOCKS = {
    "ERA.md": CENSUS,
    "ERA_METADATA.md": METADATA,
    "era_census.json": "22d0cb29db6593d29913efd8cb8eeac47b9082a46e4e0541a4cd7578d3048a70",
    "era_screen.json": "799720cd34e86d224e17369418f6ef835bc027a05830ce6c8a95bf76b3d89218",
}
YEARS = tuple(str(y) for y in range(1980, 1990))
PERIODS = (YEARS[:5], YEARS[5:])
LIMIT = 180
BLOCK = 24
LARGE = 120
SMALL = 2500
EARLY = {"multiple", "prior", "version", "lag", "probe"}
LATE = {"title", "prior_title", "prior_doi", "duplicate_title", "duplicate_doi",
        "indexing", "completion", "journal", "excluded_journal", "headings", "included"}
LEVELS = ("eligible", "untrained", "unseen")
METRICS = ("total_journals", "papers", "large_journals", "blocks", "small_papers")


def need(ok, label):
    if not ok:
        raise ValueError(label)


def fields(obj, names):
    need(type(obj) is dict and obj.keys() == set(names), "field mismatch")


def nat(n):
    need(type(n) is int and n >= 0, "nonnegative integer required")
    return n


def fingerprint(v):
    need(type(v) is str and re.fullmatch("[0-9a-f]{64}", v), "invalid digest")
    return v


def encode(obj):
    return (json.dumps(obj, allow_nan=False, sort_keys=True, separators=(",", ":")) + "\n").encode()


def digest(obj):
    return sha256(encode(obj)).hexdigest()


def flow(record, labels):
    need(type(record) is dict and record.keys() <= labels
         and all(nat(v) > 0 for v in record.values()), "unexpected flow")
    return Counter(record)


class Ledger:
    """One ordered request tree. Saved leaves are never queried again."""

    def __init__(self, events, prior_time=None):
        need(type(events) is list and events, "missing ledger")
        self.events = events
        self.pos = self.splits = self.restarts = self.saved = self.rows = 0
        self.previous = prior_time
        self.requests, self.projections, self.responses = set(), set(), set()
        self.clients, self.errors, self.retries, self.codes = (Counter() for _ in range(4))

    def peek(self):
        need(self.pos < len(self.events), "incomplete ledger")
        item = self.events[self.pos]
        need(type(item) is dict and "request" in item, "invalid request")
        return item

    def request(self, expected, size=None):
        metadata = size is not None
        common = {"request", "attempt", "client", "utc", *expected}
        key = fingerprint(self.peek()["request"])
        need(key not in self.requests, "request revisited")
        self.requests.add(key)
        failed = 0
        while True:
            e = self.peek()
            self.pos += 1
            need(e["request"] == key and common <= e.keys()
                 and all(type(e[k]) is type(v) and e[k] == v for k, v in expected.items()),
                 "request grouping or order")
            attempt = nat(e["attempt"])
            need(attempt == failed % 4 + 1, "attempt sequence")
            if failed and attempt == 1:
                self.restarts += 1
            client = e["client"]
            need(client == "urllib" or (client == "curl" and attempt in (2, 4)), "transport")
            self.clients[client] += 1
            need(type(e["utc"]) is str, "timestamp")
            stamp = datetime.fromisoformat(e["utc"])
            need(stamp.utcoffset() == timedelta() and stamp.isoformat() == e["utc"]
                 and (self.previous is None or stamp - self.previous > timedelta(milliseconds=500)),
                 "clock order or rate")
            if attempt > 1:
                need(stamp - self.previous >= timedelta(seconds=4 * 2**(attempt-1), milliseconds=-1),
                     "retry delay")
            self.previous = stamp
            if "response" in e:
                fingerprint(e["response"])
            if "failure" not in e:
                extra = {"saved"} if metadata else {"content", "count"}
                fields(e, common | {"response"} | extra)
                projection = fingerprint(e["saved" if metadata else "content"])
                if metadata:
                    need(projection not in self.projections and e["response"] not in self.responses,
                         "duplicate nonempty saved group")
                    self.projections.add(projection)
                    self.responses.add(e["response"])
                    self.rows += size
                self.saved += 1
                self.retries[failed] += 1
                return e
            extras = {"failure", "status"} | ({"response", "split"} & e.keys())
            fields(e, common | extras)
            why, status = e["failure"], e["status"]
            need(type(why) is str and re.fullmatch("[A-Za-z_][A-Za-z0-9_]{0,63}", why),
                 "invalid failure type")
            if why == "HTTPError":
                need(300 <= nat(status) <= 599 and status not in (401, 403, 404)
                     and "response" not in e, "invalid or terminal HTTP failure")
            elif metadata and why == "ParseError":
                # ElementTree's ParseError.code is an XML error, not an HTTP status.
                need("response" in e and (status is None or 0 < nat(status) < 100), "XML failure")
            else:
                need(status is None, "unexpected status")
            self.errors[why] += 1
            if status is not None:
                self.codes[f"{why}/{status}"] += 1
            failed += 1
            split = metadata and attempt == 4 and size > 1 and "response" in e
            if split:
                need(e.get("split") is True, "expected a split")
                self.splits += 1
                self.retries[failed - 1] += 1
                return None
            need("split" not in e, "unexpected split")

    def metadata(self, size):
        if self.request({"size": size}, size) is None:
            left = size // 2
            self.metadata(left)
            self.metadata(size - left)

    def query(self, period, limit):
        term = ('("protein"[Title] OR "proteins"[Title]) AND english[la] AND '
                + period + '[dp] AND medline[sb]')
        address = ("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
                   "?db=pubmed&tool=VenusFactory2Bibliometrics&retmode=json&term="
                   + quote_plus(term) + "&retmax=" + str(limit))
        record = self.request(dict(period=period, limit=limit, request=sha256(address.encode()).hexdigest()))
        count = nat(record["count"])
        if not limit or not count:
            need(record["content"] == digest(dict(ids=[], period=period, total=count)),
                 "count-only digest")
        return count

    def interval(self, a, b):
        n = self.query(f"{a:%Y/%m/%d}:{b:%Y/%m/%d}", 9999)
        if n > 9999:
            need(a < b, "oversized day")
            self.splits += 1
            pivot = a + timedelta(days=(b-a).days // 2)
            x = self.interval(a, pivot)
            y = self.interval(pivot + timedelta(days=1), b)
            need(max(x, y) <= n <= x+y, "split interval union")
        return n

    def finish(self, roots, *, metadata):
        failures = sum(self.errors.values())
        retries = self.pos - len(self.requests)
        need(self.pos == len(self.events) and len(self.requests) == roots + 2*self.splits
             and self.pos == self.saved + failures
             and self.saved == roots + (1 if metadata else 2)*self.splits
             and retries == sum(n*k for n, k in self.retries.items())
             and sum(self.retries.values()) == len(self.requests), "ledger coverage")
        return dict(attempts=self.pos, unique_requests=len(self.requests), roots=roots,
                    splits=self.splits, saved=self.saved, failures=failures, retries=retries,
                    restarts=self.restarts, within_run_retries=retries-self.restarts,
                    errors=dict(self.errors), codes=dict(self.codes), clients=dict(self.clients),
                    retry_histogram={str(k): v for k, v in sorted(self.retries.items())})


def census_check(census):
    fields(census, ("protocol", "annual", "unique", "observations", "multiple", "requests"))
    need(census["protocol"] == CENSUS, "census protocol")
    fields(census["annual"], YEARS)
    log = Ledger(census["requests"])
    total = excluded = 0
    repeated, unique = nat(census["multiple"]), nat(census["unique"])
    for y in YEARS:
        annual = census["annual"][y]
        fields(annual, ("size", "duplicates_within_year", "excluded_multiple_years", "roster"))
        n = nat(annual["size"])
        need(n == log.query(y, 0) and n <= unique and fingerprint(annual["roster"]), "annual count")
        if not n:
            need(annual["roster"] == digest([]), "empty annual roster")
        starts = [date(int(y), m, 1) for m in range(1, 13)] + [date(int(y)+1, 1, 1)]
        monthly = [log.interval(a, b-timedelta(days=1)) for a, b in zip(starts, starts[1:])]
        need(sum(monthly) == n + nat(annual["duplicates_within_year"]) and max(monthly) <= n,
             "monthly reconciliation")
        k = nat(annual["excluded_multiple_years"])
        need(k <= min(n, repeated), "annual repeat bound")
        total += n
        excluded += k
    need(total == nat(census["observations"]) and repeated <= unique <= total
         and total - excluded == unique - repeated and 2*repeated <= excluded <= 10*repeated,
         "cross-year counts")
    return log.finish(13*len(YEARS), metadata=False), log.previous


def screening(census, screen):
    fields(screen, ("census", "history", "by_year", "period_counts", "minimum", "above_count"))
    need(screen["census"] == digest(census), "census binding")
    history = screen["history"]
    hashes = {"history", "roster_source", "probe_hash", "catalogue"}
    numbers = {"previous", "families", "roster", "roster_with_links", "probes", "aliases",
               "doi_count", "excluded_journals", "training_journals", "additional_journals"}
    fields(history, hashes | numbers)
    for k in hashes:
        fingerprint(history[k])
    for k in numbers:
        nat(history[k])
    need(history["roster"] <= history["roster_with_links"], "prior roster")
    fields(screen["by_year"], YEARS)
    flows = []
    for period in PERIODS:
        acc = Counter()
        for y in period:
            year = screen["by_year"][y]
            annual = census["annual"][y]
            fields(year, ("flow", "hash", "candidates", "total"))
            counts = flow(year["flow"], EARLY | {"candidate"})
            n = nat(year["total"])
            keep = nat(year["candidates"])
            need(n == annual["size"] == sum(counts.values()) and keep == counts["candidate"]
                 and counts["multiple"] == annual["excluded_multiple_years"], "year screening")
            value = fingerprint(year["hash"])
            need((keep or value == digest([])) and (keep != n or value == annual["roster"])
                 and (keep == n or value != annual["roster"]), "candidate fingerprint")
            acc.update(counts)
        flows.append(acc)
    both = flows[0] + flows[1]
    for key, source in (("prior", "previous"), ("version", "families"),
                        ("lag", "roster_with_links"), ("probe", "probes")):
        need(both[key] <= history[source], "prior inventory bound")
    counts = [p["candidate"] for p in flows]
    need(type(screen["period_counts"]) is list
         and [nat(n) for n in screen["period_counts"]] == counts
         and nat(screen["minimum"]) == LARGE * BLOCK
         and screen["above_count"] is (min(counts) >= LARGE * BLOCK), "screening threshold")
    return flows


def root_groups(sizes, annual, multiple):
    """Test if whole 180-record groups + yearly tails can cover all first occurrences.

    With no cross-year repeats the sequence is determined. Otherwise infer all
    feasible year boundaries. A later repeat must have appeared earlier. Give
    priority to the identifiers still needing their second occurrence.
    """
    states = {(0, 0, 0)}
    for year in YEARS:
        a = annual[year]
        repeats = a["excluded_multiple_years"]
        earliest = a["size"] - repeats
        next_states = set()
        for start, seen, pending in states:
            index, n = start, 0
            while n <= a["size"]:
                new = n - earliest
                prior = repeats - new
                if 0 <= new <= multiple-seen and 0 <= prior <= seen:
                    next_states.add((index, seen + new, max(0, pending-prior)+new))
                if index == len(sizes) or (index > start and sizes[index-1] < LIMIT):
                    break
                n += sizes[index]
                index += 1
        states = next_states
        need(states, "year boundary or repeated group")
    need((len(sizes), multiple, 0) in states, "uncovered groups or unmatched repeats")


def metadata_check(census, screen, receipts, stamp):
    fields(receipts, ("protocol", "screen", "projection", "rows", "attempts"))
    need(screen["above_count"] is True and receipts["protocol"] == METADATA
         and receipts["screen"] == digest(screen), "metadata prerequisites or binding")
    fingerprint(receipts["projection"])
    log = Ledger(receipts["attempts"], stamp)
    sizes = []
    while log.pos < len(log.events):
        size = nat(log.peek().get("size"))
        need(1 <= size <= LIMIT, "metadata group size")
        sizes.append(size)
        log.metadata(size)
    need(log.rows == sum(sizes) == nat(receipts["rows"]) == census["unique"], "row coverage")
    root_groups(sizes, census["annual"], census["multiple"])
    return log.finish(len(sizes), metadata=True)


def inventory(record):
    fields(record, METRICS)
    journals, papers, large, blocks, small = (nat(record[k]) for k in METRICS)
    need(large <= journals and large <= blocks and (large > 0 or blocks == 0)
         and journals-large <= small <= (BLOCK-1)*(journals-large)
         and 0 <= papers-small-BLOCK*blocks <= (BLOCK-1)*large, "infeasible journal inventory")
    return record


def difference(a, b):
    # Removing whole journals preserves each remaining journal's size and block count.
    return inventory({k: a[k] - b[k] for k in METRICS})


def capacity_check(screen, flows, receipts, result):
    fields(result, ("receipts", "periods", "shared_journals", "sufficient"))
    need(result["receipts"] == digest(receipts), "receipt binding")
    shared = nat(result["shared_journals"])
    need(type(result["periods"]) is list and len(result["periods"]) == 2, "periods")
    removed, before, missing = [], [], []
    for i, p in enumerate(result["periods"]):
        fields(p, ("from_year", "flow", "before", "overlap_papers", "tiers"))
        need(nat(p["from_year"]) == int(PERIODS[i][0]), "period order")
        counts = flow(p["flow"], EARLY | LATE)
        need(all(counts[k] == flows[i][k] for k in EARLY)
             and sum(counts[k] for k in LATE) == flows[i]["candidate"], "screening carryover")
        for key in ("before", "tiers"):
            fields(p[key], LEVELS)
        a = [inventory(p["before"][k]) for k in LEVELS]
        b = [inventory(p["tiers"][k]) for k in LEVELS]
        overlap = [difference(x, y) for x, y in zip(a, b, strict=True)]
        need(a[0]["papers"] == counts["included"]
             and overlap[0]["papers"] == nat(p["overlap_papers"])
             and overlap[0]["total_journals"] == shared, "cross-period exclusion")
        # Each disjoint stratum (trained, survey only, unseen) must itself be feasible
        # among shared journals, retained journals and the original journal set.
        for collection in (a, b, overlap):
            for x, y in zip(collection, collection[1:]):
                difference(x, y)
        before.append([r["total_journals"] for r in a])
        removed.append([r["total_journals"] for r in overlap])
        missing.append(dict(journals=max(0, LARGE-b[-1]["large_journals"]),
                            papers=max(0, SMALL-b[-1]["small_papers"])))
    need(removed[0] == removed[1], "inconsistent shared journals by exposure")
    for j, k in enumerate(("training_journals", "additional_journals")):
        distinct = sum(v[j]-v[j+1] for v in before) - (removed[0][j]-removed[0][j+1])
        need(distinct <= screen["history"][k], "prior journal inventory")
    passed = not any(any(r.values()) for r in missing)
    need(result["sufficient"] is passed, "capacity threshold")
    return dict(shared_journals=shared, shared_by_tier=dict(zip(LEVELS, removed[0], strict=True)),
                shortfalls=missing, sufficient=passed)


def audit(census, screen, receipts, capacity):
    """Pure, synthetic-fixture-friendly consistency check. No file access."""
    first, stamp = census_check(census)
    flows = screening(census, screen)
    metadata = metadata_check(census, screen, receipts, stamp)
    verified = capacity_check(screen, flows, receipts, capacity)
    return dict(census=first, observations=census["observations"], unique=census["unique"],
                repeated=census["multiple"], candidates=screen["period_counts"],
                metadata=metadata, **verified)


def verify():
    """Run in learner-revision. Only these six fixed public files are read."""
    reports = []
    for name in (*LOCKS, "era_receipts.json", "era_capacity.json"):
        path = Path(name)
        need(not path.is_symlink() and path.is_file(), "missing regular public input")
        data = path.read_bytes().replace(b"\r\n", b"\n")
        if name in LOCKS:
            need(sha256(data).hexdigest() == LOCKS[name], "locked source changed")
        if name.endswith(".json"):
            obj = json.loads(data)
            need(encode(obj) == data, "noncanonical or duplicate JSON fields")
            reports.append(obj)
    return audit(*reports)


if __name__ == "__main__":
    print(json.dumps(verify(), sort_keys=True, indent=2))
