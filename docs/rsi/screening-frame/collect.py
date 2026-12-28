"""Construct anonymized publication-year groups before reading any labels."""

from collections import Counter, defaultdict
from datetime import date
from email.utils import parsedate_to_datetime
import json
from pathlib import Path
import re
import sys
import time
import unicodedata
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, build_opener

from roster import PIN, STATED, inventory
from supplement import Direct, HERE, digest, log, need, pack, save


sys.path.insert(0, str(HERE.parent/"reading-edits"))
try:
    import inventory as previous
finally:
    sys.path.pop(0)

PARTS = ("fit", "development", "calibration", "evaluation")
ENDPOINT = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
LIMIT = 8*1024*1024
BATCH = 300
TEMPORARY = (408, 429, 500, 502, 503, 504)


def normalized(text):
    return " ".join(re.findall("[a-z0-9]+", text.lower()))


def hashed(text):
    return digest(text.encode("utf-8")) if text else ""


def paper(value):
    if isinstance(value, str):
        return hashed(normalized(value))
    return ""


def bibliographic(row):
    # Drop all fields except the minimum required for the overlap audit.
    title = paper(row.get("title"))
    key = row.get("journalTitle")
    venue = ""
    if isinstance(key, str):
        venue = "".join(c for c in unicodedata.normalize("NFKC", key).casefold()
                        if c.isalnum())
    group = hashed("vf-frame-01/"+venue) if venue else ""
    doi = row.get("doi")
    doi_key = ""
    if isinstance(doi, str):
        doi_key = hashed(re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "",
                                doi.strip().casefold()).strip())
    y = row.get("firstPublicationDate")
    if isinstance(y, str) and re.fullmatch("[0-9]{4}-[0-9]{2}-[0-9]{2}", y):
        try:
            yr = date.fromisoformat(y).year
            if 1800 <= yr <= 2026:
                return yr, group, title, doi_key
        except ValueError:
            pass
    return None, group, title, doi_key


def project(raw, batch):
    result = json.loads(raw)
    need(isinstance(result, dict) and not result.get("error") and not result.get("errorMessage"))
    count = result.get("hitCount")
    rows = result["resultList"].get("result", [])
    expected = set(batch)
    need(type(count) is int and isinstance(rows, list) and
         count == len(rows) <= len(expected) == len(batch))
    found = {}
    for item in rows:
        key = item["id"]
        need(item["source"] == "MED" and key in expected and key not in found
             and item.get("pmid", key) == key)
        found[key] = bibliographic(item)
    return found


def retry_after(headers):
    text = headers.get("Retry-After") if headers else None
    if not text:
        return 0
    if text.isdigit():
        return int(text)
    try:
        return max(0, int(parsedate_to_datetime(text).timestamp()-time.time())+1)
    except (TypeError, ValueError, OverflowError, OSError):
        return 0


def get(batch, number, audit, opener, wait=time.sleep):
    need(0 < len(batch) <= BATCH and len(set(batch)) == len(batch))
    need(all(re.fullmatch("[1-9][0-9]{0,8}", ident) for ident in batch))
    query = "SRC:MED AND EXT_ID:("+" OR ".join(batch)+")"
    url = ENDPOINT+"?"+urlencode(dict(query=query, pageSize=len(batch),
                                       resultType="lite", format="json"))
    for i in range(1, 5):
        info = dict(stage="metadata", batch=number, attempt=i, requested=len(batch),
                    state="failed")
        pause = None
        try:
            req = Request(url, headers={"User-Agent": "VenusFactory2-PublicationFrame/1.0",
                                       "Accept": "application/json", "Accept-Encoding":"identity"})
            try:
                response = opener.open(req, timeout=60)
            except HTTPError as exc:
                response = exc
            with response:
                info["http"] = response.code
                need(response.geturl() == url)
                if response.code in TEMPORARY:
                    pause = max(2**i, retry_after(response.headers))
                    raise ValueError("service")
                need(response.code == 200)
                raw = response.read(LIMIT+1)
                size = response.headers.get("Content-Length")
                need(len(raw) <= LIMIT)
                if size and len(raw) != int(size):
                    raise OSError("truncated")
                info["size"] = len(raw)
                info["response_pin"] = digest(raw)
            rows = project(raw, batch)
        except Exception as exc:
            if isinstance(exc, OSError):
                pause = 2**i
            if i == 4 or (pause is not None and pause > 120):
                pause = None
            audit(dict(info, kind=type(exc).__name__, retry=pause))
            if pause is None:
                raise RuntimeError("Metadata request stopped") from None
            wait(pause)
        else:
            audit(dict(info, state="ok", returned=len(rows)))
            return rows


def exclusion(audit):
    ids, titles = previous.prior(audit)
    older = previous.records(previous.get("training", previous.TRAIN, previous.SHA, audit))
    training = {a for a, _, _ in older}
    titles.update(previous.normalize(t) for _, t, _ in older if previous.normalize(t))
    return ids, training, {hashed(t) for t in titles}


def partition(venue):
    need(re.fullmatch("[0-9a-f]{64}", venue))
    return PARTS[min((int(venue, 16) % 10)//2, 3)]


def allocate(rows, batch, prior_titles):
    need(set(rows) <= set(batch) and len(set(batch)) == len(batch))
    titles = Counter(t for _, _, t, _ in rows.values() if t)
    dois = Counter(d for _, _, _, d in rows.values() if d)
    counts = Counter()
    cells = defaultdict(Counter)
    keys = {p:[set() for _ in range(4)] for p in PARTS}
    items = {p:[] for p in PARTS}
    for ident in batch:
        if ident not in rows:
            counts["absent"] += 1
            continue
        year, venue, title, doi = rows[ident]
        if year is None:
            counts["date"] += 1
        elif not venue:
            counts["venue"] += 1
        elif not title:
            counts["title"] += 1
        elif title in prior_titles:
            counts["prior_title"] += 1
        elif titles[title] > 1:
            counts["repeated_title"] += 1
        elif doi and dois[doi] > 1:
            counts["repeated_doi"] += 1
        else:
            part = partition(venue)
            cells[venue][year] += 1
            for bucket, x in zip(keys[part], (ident, venue, title, doi), strict=True):
                if x:
                    bucket.add(x)
            items[part].append((ident, year, venue, title, doi))
    groups = {p:[] for p in PARTS}
    for venue, dates in sorted(cells.items()):
        groups[partition(venue)].append(sorted(dates.items()))
    for parts in zip(*keys.values(), strict=True):
        need(sum(map(len, parts)) == len(set().union(*parts)))
    n = sum(map(len, items.values()))
    need(n + sum(counts.values()) == len(batch))
    return dict(queried=len(batch), returned=len(rows), kept=n, excluded=dict(counts),
                missing_doi=n-sum(len(q[3]) for q in keys.values()),
                repeated_title_rows=sum(v for v in titles.values() if v > 1),
                repeated_doi_rows=sum(v for v in dois.values() if v > 1),
                fingerprints={p:digest(pack(sorted(r))) for p,r in items.items()}), groups

def collect(batch, audit, scratch):
    """Resume verified chunks. A chunk has no identifiers and no texts."""
    conn = build_opener(Direct())
    output = {}
    for i, start in enumerate(range(0, len(batch), BATCH)):
        block = batch[start:start+BATCH]
        local = scratch/f"chunk{i:04}.json"
        key = digest(pack(block))
        if local.exists():
            saved = json.loads(local.read_bytes())
            need(saved["request"] == key and digest(pack(saved["values"])) == saved["response"])
            pairs = list(zip(block, saved["values"], strict=True))
            output.update({j:tuple(row) for j, row in pairs if row is not None})
            audit(dict(stage="resume", batch=i, state="ok", count=len(pairs),
                       response=saved["response"]))
            continue
        time.sleep(1)
        found = get(block, i, audit, conn)
        values = [found.get(j) for j in block]
        response = digest(pack(values))
        save(local, dict(request=key, values=values, response=response))
        audit(dict(stage="progress", batch=i, state="ok", response=response))
        output.update(found)
        if i % 20 == 0:
            print(i+1, "batches", len(output), "returned", flush=True)
    return output


def main(wheel, scratch):
    events = HERE/"retrieval.jsonl"

    def audit(info):
        log(events, info)

    scratch.mkdir(exist_ok=True)
    need(not (HERE/"groups.json").exists() and not (HERE/"flow.json").exists())
    try:
        roster = json.loads((HERE/"roster.json").read_bytes())
        need(roster["layout_pin"] == PIN and roster["stated"] == STATED)
        ids, info = inventory(wheel, events)
        need(all(roster[k] == v for k, v in info.items()))
        bc, drug, old_titles = exclusion(audit)
        prior = bc | drug
        incoming = set(ids)
        summary = dict(screened=len(ids), prior_ids=len(prior),
                       prior_titles=len(old_titles), prior_match=len(incoming & prior),
                       biocreative_match=len(incoming & bc), training_match=len(incoming & drug))
        unmatched = [v for v in ids if v not in prior]
        need(len(unmatched)+summary["prior_match"] == len(ids))
        audit(dict(stage="exclusion", state="ok", **summary))
        print(summary, flush=True)
        found = collect(unmatched, audit, scratch)
        totals, groups = allocate(found, unmatched, old_titles)
        pin = save(HERE/"groups.json", groups)
        record = dict(**totals, **summary, groups_pin=pin)
        print(save(HERE/"flow.json", record), totals["excluded"], totals["kept"])
        audit(dict(stage="complete", state="ok", groups_pin=pin))
    except Exception as exc:
        audit(dict(stage="exit", state="failed", kind=type(exc).__name__))
        raise RuntimeError("Intake stopped. Check retrieval log.") from None


if __name__ == "__main__":
    need(len(sys.argv) == 3)
    main(Path(sys.argv[1]), Path(sys.argv[2]))
