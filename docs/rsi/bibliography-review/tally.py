"""Check annual counts and unions only, without retrieving identifiers."""
from datetime import datetime, timezone, date, timedelta
from hashlib import sha256
from http.client import IncompleteRead
from pathlib import Path
import json, sys, time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
PLAN = "5aa23792c66450dd504dc607f664f1e9ec08b5a12f76e2ad5c787c50a21cf64a"
YEARS = tuple(range(2008, 2025))
NAMES = ("proteins",)
FLOOR = 1
BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
LEDGER = ROOT/"tally.jsonl"
REPORT = ROOT/"counts.json"


def wire(x):
    return (json.dumps(x, sort_keys=True, separators=(",", ":"))+"\n").encode()


def digest(raw):
    return sha256(raw).hexdigest()


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def protect(path, data):
    need(not path.is_symlink(), "output link")
    if not path.exists():
        with path.open("xb") as f:
            f.write(data)
    need(path.read_bytes() == data, "changed output")


def period(years, first=None, last=None):
    need(years == YEARS or (len(years) == 1 and years[0] in YEARS), "year")
    if first is None and last is None:
        return " OR ".join(f"{y}[dp]" for y in years)
    need(len(years) == 1 and first <= last and first.year == last.year == years[0], "date")
    return f"{first:%Y/%m/%d}:{last:%Y/%m/%d}[dp]"


def expression(topic, years, first=None, last=None):
    need(topic in NAMES, "major topic")
    return (f"{topic}[majr] AND english[la] AND review[pt] AND "
            f"({period(years, first, last)})")


def translation(topic, years, first=None, last=None):
    q = (f'"{topic}"[MeSH Major Topic] AND "english"[Language] AND '
         '"review"[Publication Type] AND ')
    if first is not None:
        return q + f"{first:%Y/%m/%d}:{last:%Y/%m/%d}[Date - Publication]"
    spans = " OR ".join(f"{y}/01/01:{y}/12/31[Date - Publication]" for y in years)
    return q + (f"({spans})" if len(years) > 1 else spans)


def address(q, limit):
    return BASE + "?" + urlencode(dict(db="pubmed", tool="VenusFactory2Bibliometrics",
                                        term=q, retmode="json", retmax=limit))


def summary(text):
    response = json.loads(text)
    search = response["esearchresult"]
    need(search["idlist"] == [] and int(search["retmax"]) == 0, "count only")
    warnings = {k:sum(bool(v) for v in search.get(k, {}).values()) for k in ("warninglist", "errorlist")}
    warnings["error"] = int("error" in response or "error" in search or "ERROR" in search)
    return dict(total=int(search["count"]), translation=search.get("querytranslation"), warnings=warnings)


def audit(item, topic, years):
    need(not any(item["warnings"].values()) and item["status"] == 200 and item["total"] >= 0,
         "response warning")
    need(item["translation"] == translation(topic, years), "literal fields")
    return item["total"]


def fetch(topic, years, log, live):
    q = expression(topic, years)
    url = address(q, 0)
    token = digest(url.encode())
    prior = [v for v in log if v["request"] == token]
    for i, entry in enumerate(prior, 1):
        need((entry["plan"], entry["attempt"], entry["query"]) == (PLAN, i, q) and i <= 4, "receipt")
        if "total" in entry:
            need(i == len(prior), "repeat")
            return audit(entry, topic, years)
        need("response" not in entry and "failure" in entry, "unresolved")
    need(live, "not available")
    for i in range(len(prior), 4):
        time.sleep((1, 6, 15, 30)[i])
        row = dict(plan=PLAN, query=q, request=token, attempt=i+1,
                   utc=datetime.now(timezone.utc).isoformat())
        try:
            req = Request(url, headers={"User-Agent":"VenusFactory2Bibliometrics/1"})
            with urlopen(req, timeout=60) as r:
                need(r.status == 200 and r.url == url, "unexpected origin")
                data = r.read(200001)
            row.update(status=200, response=digest(data), size=len(data))
            need(len(data) <= 200000, "size")
            row.update(summary(data))
            return audit(row, topic, years)
        except (OSError, IncompleteRead, ValueError, TypeError, KeyError) as error:
            row.update(failure=type(error).__name__, code=getattr(error, "code", None))
            if "response" in row or row["code"] in (400, 401, 403, 404, 429) or type(error) is ValueError:
                raise
        finally:
            with LEDGER.open("ab") as f:
                f.write(wire(row))
            log.append(row)
    raise RuntimeError("transfer limit")


def run(live):
    need(digest((ROOT/"FRAME.md").read_bytes()) == PLAN and not LEDGER.is_symlink(), "plan")

    log = list(map(json.loads, LEDGER.read_bytes().splitlines())) if LEDGER.exists() else []
    by_topic = {}
    order = []
    for topic in NAMES:
        group = {}
        for y in YEARS:
            group[str(y)] = fetch(topic, (y,), log, live)
            order.append(expression(topic, (y,)))
        union = fetch(topic, YEARS, log, live)
        need(max(group.values()) <= union <= sum(group.values()), "annual reconciliation")
        order.append(expression(topic, YEARS))
        by_topic[topic] = dict(years=group, union=union)
        if live:
            print(topic, union, flush=True)
    stamps = [datetime.fromisoformat(x["utc"]) for x in log]
    need(all(b-a >= timedelta(seconds=1) for a,b in zip(stamps, stamps[1:])), "request order")
    need([x["query"] for x in log if "total" in x] == order and len(order)==18 and
         {x["query"] for x in log} == set(order), "query roster")
    out = dict(plan=PLAN, inventory=by_topic, ledger=digest(LEDGER.read_bytes()), attempts=len(log),
               minimum=FLOOR, sufficient=all(min(x["years"].values()) >= FLOOR for x in by_topic.values()))
    if live:
        protect(REPORT, wire(out))
    need(REPORT.read_bytes() == wire(out), "report")
    return out


if __name__ == "__main__":
    need(sys.argv[1:] in (["--count"], ["--verify"]), "mode")
    x = run(sys.argv[1] == "--count")
    print(x["attempts"], x["sufficient"])
