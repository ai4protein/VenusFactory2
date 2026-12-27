"""Synthetic-only checks. No publication records, collector modules or network."""

from copy import deepcopy
from datetime import datetime, timezone, timedelta
from hashlib import sha256
from unittest import TestCase, main, mock
from urllib.parse import urlencode
import era_verify as audit


def token(value):
    return sha256(str(value).encode()).hexdigest()


def clock(offset):
    return (datetime(2026, 1, 1, tzinfo=timezone.utc)+timedelta(minutes=offset)).isoformat()


def census_fixture():
    import calendar
    attempts, years, annual = [], {}, {}
    history = dict(history=token("prior"), previous=10, families=0, roster=0, roster_with_links=0,
                   roster_source=token("source"), probes=0, probe_hash=token("probes"),
                   catalogue=token("catalogue"), aliases=0, doi_count=0, excluded_journals=0,
                   training_journals=3, additional_journals=3)

    def request(period, n, limit):
        term = '("protein"[Title] OR "proteins"[Title]) AND english[la] AND '+period+'[dp] AND medline[sb]'
        url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?" + urlencode(dict(
            db="pubmed", tool="VenusFactory2Bibliometrics", retmode="json", term=term, retmax=limit))
        content = token(period) if limit else audit.digest(dict(ids=[], period=period, total=n))
        attempts.append(dict(request=token(url), count=n, limit=limit, period=period,
                             client="urllib", utc=clock(len(attempts)), content=content,
                             response=token("payload"+period), attempt=1))

    for y in range(1980, 1990):
        request(str(y), 1200, 0)
        for m in range(1, 13):
            last = calendar.monthrange(y, m)[1]
            request(f"{y}/{m:02}/01:{y}/{m:02}/{last:02}", 100, 9999)
        n = int(y in (1980, 1985))
        annual[str(y)] = dict(size=1200, excluded_multiple_years=n, duplicates_within_year=0,
                              roster=token("roster"+str(y)))
        flow = dict(prior=1, candidate=1199-n)
        if n:
            flow["multiple"] = n
        years[str(y)] = dict(total=1200, candidates=flow["candidate"], flow=flow,
                             hash=token("sample"+str(y)))
    census = dict(annual=annual, protocol=audit.CENSUS, requests=attempts, observations=12000,
                  multiple=1, unique=11999)
    screen = dict(census=audit.digest(census), history=history, by_year=years, above_count=True,
                  period_counts=[5994, 5994], minimum=2880)
    return census, screen


def events():
    records = []

    def send(name, n, error=None, split=False):
        key = token(name)
        for i in range(1, 5 if error else 2):
            event = dict(request=key, size=n, attempt=i, utc=clock(200+len(records)),
                         client="urllib" if i % 2 else "curl")
            if error == "ParseError":
                event.update(failure=error, status=7, response=token("invalid XML"))
            elif error:
                event.update(failure=error, status=503)
            else:
                event.update(response=token("response"+name), saved=token("projection"+name))
            if split and i == 4:
                event["split"] = True
            records.append(event)

    # Two levels of bisection, then a complete no-response run and a restart.
    send("root", 180, "ParseError", True)
    send("left", 90, "ParseError", True)
    send("ll", 45)
    send("lr", 45)
    send("right", 90, "HTTPError")
    send("right", 90)
    for y in range(1980, 1990):
        for n in range(int(y == 1980), 6):
            send(f"{y}/{n}", 180)
        send(f"{y}/tail", 119 if y == 1985 else 120)
    return records


def cohort(year, journals=120, small=2500):
    # One shared large journal per exposure stratum. 125 small journals.
    def stock(extra):
        large = journals + extra
        return dict(total_journals=125+large, large_journals=large, papers=24*large+small,
                    small_papers=small, blocks=large)

    before = dict(eligible=stock(5), untrained=stock(3), unseen=stock(1))
    after = dict(eligible=stock(2), untrained=stock(1), unseen=stock(0))
    included = before["eligible"]["papers"]
    return dict(from_year=year, before=before, tiers=after, overlap_papers=72,
                flow=dict(multiple=1, prior=5, included=included, title=5994-included))


def fixture():
    census, screen = census_fixture()
    receipts = dict(protocol=audit.METADATA, attempts=events(), screen=audit.digest(screen),
                    rows=11999, projection=token("all records"))
    result = dict(receipts=audit.digest(receipts), periods=[cohort(1980), cohort(1985)],
                  shared_journals=3, sufficient=True)
    return census, screen, receipts, result


def rebind(c, s, r, m):
    s["census"] = audit.digest(c)
    r["screen"] = audit.digest(s)
    m["receipts"] = audit.digest(r)


class PublicInventory(TestCase):
    def setUp(self):
        self.data = fixture()

    def reject(self, data):
        rebind(*data)
        with self.assertRaises(ValueError):
            audit.audit(*data)

    def test_complete(self):
        out = audit.audit(*self.data)
        self.assertEqual(out["census"]["saved"], 130)
        self.assertEqual(out["candidates"], [5994, 5994])
        self.assertIs(out["sufficient"], True)
        self.assertEqual(out["shared_by_tier"], dict(eligible=3, untrained=2, unseen=1))
        meta = out["metadata"]
        for key, value in dict(roots=70, splits=2, saved=72, unique_requests=74, attempts=84,
                               failures=12, retries=10, restarts=1, within_run_retries=9).items():
            self.assertEqual(meta[key], value)
        self.assertEqual(meta["codes"], {"ParseError/7": 8, "HTTPError/503": 4})

    def test_public_files_mocked_and_canonical(self):
        fake = {"ERA.md": b"one\n", "ERA_METADATA.md": b"two\n"}
        names = ("era_census.json", "era_screen.json", "era_receipts.json", "era_capacity.json")
        fake.update({name: audit.encode(obj) for name, obj in zip(names, self.data, strict=True)})
        locked = {k: sha256(fake[k]).hexdigest() for k in audit.LOCKS}
        with mock.patch.object(audit, "LOCKS", locked), \
                mock.patch.object(audit.Path, "is_symlink", return_value=False), \
                mock.patch.object(audit.Path, "is_file", return_value=True), \
                mock.patch.object(audit.Path, "read_bytes", lambda p: fake[p.name]):
            self.assertEqual(audit.verify(), audit.audit(*self.data))
            fake["era_capacity.json"] = fake["era_capacity.json"].replace(
                b'"sufficient":true', b'"sufficient":false,"sufficient":true')
            with self.assertRaisesRegex(ValueError, "noncanonical"):
                audit.verify()
            fake["ERA.md"] += b"x"
            with self.assertRaisesRegex(ValueError, "locked"):
                audit.verify()

    def test_source_chain(self):
        for i, key in ((0, "protocol"), (1, "census"), (2, "protocol"),
                       (2, "screen"), (3, "receipts")):
            data = deepcopy(self.data)
            data[i][key] = token("wrong")
            with self.subTest(i=i, key=key), self.assertRaises(ValueError):
                audit.audit(*data)

    def test_counts_and_coverage(self):
        for target, key, value in (
            ((0, "annual", "1981"), "size", 1199), ((0, "requests", 2), "count", 101),
            ((0, "requests", 0), "request", token("other")),
            ((0, "requests", 0), "content", token("wrong annual count")),
            ((0,), "multiple", False), ((0,), "observations", 12001),
            ((1, "by_year", "1980", "flow"), "multiple", 2),
            ((1, "by_year", "1980"), "hash", "bad"), ((1, "history"), "previous", 8),
            ((1,), "period_counts", [5993, 5994]), ((1,), "above_count", 1),
            ((2,), "projection", "wrong"), ((2,), "rows", 12000),
            ((3, "periods", 0, "flow"), "lag", 1), ((3, "periods", 0, "flow"), "title", 1),
            ((3, "periods", 0), "overlap_papers", 71), ((3,), "sufficient", 1),
            ((3,), "shared_journals", 2)):
            data = deepcopy(self.data)
            piece = data
            for k in target:
                piece = piece[k]
            piece[key] = value
            with self.subTest(path=target, key=key):
                self.reject(data)

    def test_retry_split_and_clock(self):
        for i, key, value in (
            (0, "attempt", True), (0, "request", "xxx"), (0, "client", "curl"),
            (1, "utc", clock(199)), (1, "utc", "2026-01-01T03:20:04+00:00"),
            (2, "status", 403), (3, "split", False), (1, "split", True),
            (4, "size", 91), (6, "response", "bad"), (8, "size", 46),
            (8, "saved", None), (9, "request", token("root")),
            (9, "saved", token("projectionll")), (9, "response", token("responsell")),
            (10, "status", 401), (13, "response", token("spurious")),
            (14, "attempt", 4), (14, "request", token("unexpected")),
            (16, "private", "unexpected"), (-1, "size", 181)):
            data = deepcopy(self.data)
            data[2]["attempts"][i][key] = value
            with self.subTest(index=i, key=key):
                self.reject(data)
        for index in (0, 3, 7, 8, 13, 14, -1):
            data = deepcopy(self.data)
            data[2]["attempts"].pop(index)
            self.reject(data)

    def test_yearly_tails_and_repeated_membership(self):
        # Same total and count of groups, wrong year partition.
        data = deepcopy(self.data)
        data[2]["attempts"][-2]["size"] -= 1
        data[2]["attempts"][-1]["size"] += 1
        self.reject(data)
        # A repeated identifier cannot first appear only in its last year.
        data = deepcopy(self.data)
        tails = [e for e in data[2]["attempts"] if e["size"] in (119, 120)]
        tails[0]["size"], tails[5]["size"] = 119, 120
        self.reject(data)
        # Exercise an odd split independently using the two exact child sizes.
        ledger = events()[:4]
        for row in ledger:
            row["size"] = 91
        leaves = events()[8:10]
        leaves[1]["size"] = 46
        log = audit.Ledger(ledger + leaves)
        log.metadata(91)
        self.assertEqual(log.finish(1, metadata=True)["saved"], 2)
        with self.assertRaises(ValueError):
            audit.Ledger(ledger + leaves[::-1]).metadata(91)

    def test_impossible_tier_differences(self):
        for k, field, change in (("eligible", "small_papers", 1), ("untrained", "blocks", 1),
                                 ("unseen", "total_journals", 1), ("unseen", "papers", -1),
                                 ("unseen", "large_journals", 1)):
            data = deepcopy(self.data)
            data[3]["periods"][0]["tiers"][k][field] += change
            self.reject(data)
        data = deepcopy(self.data)
        p = data[3]["periods"][0]
        p["before"]["untrained"] = deepcopy(p["before"]["eligible"])
        self.reject(data)
        data = deepcopy(self.data)
        data[1]["history"]["additional_journals"] = 2
        self.reject(data)

    def test_thresholds_are_joint_and_after_exclusion(self):
        for pos in (0, 1):
            for large, small in ((119, 2500), (120, 2499), (120, 2500), (121, 2501)):
                data = deepcopy(self.data)
                data[3]["periods"][pos] = cohort(1980+5*pos, large, small)
                enough = large >= 120 and small >= 2500
                data[3]["sufficient"] = enough
                out = audit.audit(*data)
                self.assertEqual(out["shortfalls"][pos],
                                 dict(journals=max(0, 120-large), papers=max(0, 2500-small)))
                data[3]["sufficient"] = not enough
                self.reject(data)


if __name__ == "__main__":
    main()
