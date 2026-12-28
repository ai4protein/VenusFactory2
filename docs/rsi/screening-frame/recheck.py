"""Reconstruct four historical overlaps and verify the frozen metadata batches.

Network access is confined to the pinned study workbook and eight earlier
public document releases. The reader never requests classification files.
The per-batch intermediate digests are local and not part of the release.
"""

from collections import defaultdict
from io import BytesIO
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile

from collect import previous
from roster import PIN
from supplement import HERE, digest, log, need, pack, retrieve, save, workbook
from check_assignment import verify_assignment


def title_key(title):
    return digest(" ".join(re.findall("[a-z0-9]+",title.lower())).encode("ascii"))


def historic(fetch):
    manifest = (HERE.parent/"curation-choice/sources.json").read_bytes()
    need(digest(manifest) == previous.LIST)
    catalog = json.loads(manifest)
    ids, titles = defaultdict(set), defaultdict(set)

    def add(label, key, title):
        number = str(int(key))
        need(number == key and 1 <= int(number) < 10**9)
        ids[label].add(number)
        title_hash = title_key(title)
        if title_hash != digest(b""):
            titles[label].add(title_hash)

    for k in ("a_train", "a_dev", "a_test", "i_pos", "i_neg", "i_test"):
        ref = catalog["files"][k]
        content = fetch(k, catalog["base"]+ref["path"], ref["sha256"]).decode("utf8")
        if k.startswith("a_"):
            for line in content.splitlines():
                if line.strip():
                    cells = line.split("\t", 5)
                    add("ACT", cells[0], cells[4])
        else:
            for fragment in content.split("<ENTRY>")[1:]:
                body = fragment.partition("</ENTRY>")[0]
                key = body.split("<PMID>")[1].partition("</PMID>")[0].strip()
                title = body.split("<TITLE>")[1].partition("</TITLE>")[0].strip()
                add("IAS", key, title)
    raw = fetch("bc6", previous.PRIOR, previous.PIN)
    with ZipFile(BytesIO(raw)) as z:
        for name in ["PMtask_Triage_TrainingSet.json", "PMtask_Triage_TestSet.json"]:
            docs = json.loads(z.read(name))
            for doc in (docs["documents"] if isinstance(docs,dict) else docs):
                title, = (r["text"] for r in doc["passages"]
                          if r["infons"]["type"].lower() == "title")
                add("BCVI", doc["id"], title)
    raw = fetch("training", previous.TRAIN, previous.SHA)
    with ZipFile(BytesIO(raw)) as z:
        for line in z.read(previous.INDEX).decode("utf8").splitlines():
            if line.strip():
                key, title, _ = line.split("\t", 2)
                add("DrugProt", key, title)
    return dict(ids), dict(titles)


def article_numbers(wheel, events):
    raw = retrieve(events, PIN)
    with workbook(wheel,raw) as book:
        sheet = book.sheet_by_index(0)
        need(book.nsheets == 1 and sheet.nrows == 65536 and sheet.ncols == 2)
        values = sheet.col_values(0)
        need("pmid" in str(values[0]).casefold() or "pubmed" in str(values[0]).casefold())
        numbers = [str(int(x)) for x in values[1:]]
        need(all(int(k) > 0 and int(k) == float(x) for k,x in zip(numbers,values[1:],strict=True)))
    need(len(set(numbers)) == 65535)
    return sorted(numbers, key=lambda v: digest(("vf-frame-order-01/"+v).encode("ascii")))


def check_chunks(cache, requested, records):
    rows = {}
    consumed = 0
    for i in range(len(records)):
        path = cache/f"chunk{i:04d}.json"
        need(not path.is_symlink())
        raw = json.loads(path.read_bytes())
        count, pin = records[i]
        chunk = requested[consumed:consumed+count]
        need(len(chunk) == count and digest(pack(chunk)) == raw["request"])
        need(raw["response"] == pin == digest(pack(raw["values"])))
        for ident, row in zip(chunk, raw["values"], strict=True):
            if row is not None:
                rows[ident] = tuple(row)
        consumed += count
    need(consumed == len(requested))
    return rows


def read(name):
    return json.loads((HERE/name).read_bytes())


def audit(wheel, cache, events):
    flow, groups = read("flow.json"), read("groups.json")
    numbers = article_numbers(wheel, events)
    need(digest(pack(numbers)) == read("roster.json")["unique_pin"])
    ids, titles = historic(lambda k,u,h: previous.get(k,u,h,lambda x: log(events,x)))
    all_ids = set.union(*ids.values())
    all_titles = set.union(*titles.values())
    need(len(all_ids) == flow["prior_ids"] and len(all_titles) == flow["prior_titles"])
    overlap = {k:len(set(numbers) & v) for k,v in ids.items()}
    need(len(set.union(*(v for k,v in ids.items() if k!="DrugProt")).intersection(numbers))
         == flow["biocreative_match"])
    need(overlap["DrugProt"] == flow["training_match"])
    filtered = [n for n in numbers if n not in all_ids]
    need(len(numbers) - len(filtered) == flow["prior_match"])
    ledger = list(map(json.loads, (HERE/"retrieval.jsonl").read_bytes().splitlines()))
    query = {r["batch"]:r["requested"] for r in ledger
             if r.get("stage") == "metadata" and r["state"] == "ok"}
    receipts = {r["batch"]:r["response"] for r in ledger if r.get("stage") == "progress"}
    need(query.keys() == receipts.keys())
    rows = check_chunks(cache, filtered, {k:(query[k], receipts[k]) for k in query})
    verify_assignment(filtered, all_titles, rows, flow, groups)
    match = {k:sum(t in v and year is not None and bool(j) for year,j,t,_ in rows.values())
             for k,v in titles.items()}
    # Source-specific overlaps may contain repeated matches.
    return dict(verified=True, sources={k:len(v) for k,v in ids.items()}, by_id=overlap,
                by_title_after_id=match, prior_ids=len(all_ids), compared=len(filtered),
                returned=len(rows), count=len(query), groups_pin=digest(pack(groups)))


def main(wheel, cache):
    events = HERE/"independent.jsonl"
    try:
        result = audit(wheel, cache, events)
        print(result)
        print(save(HERE/"verified.json", result))
        log(events, dict(stage="assignment", state="ok"))
    except Exception as exc:
        log(events, dict(stage="assignment", state="failed", kind=type(exc).__name__))
        raise RuntimeError("Assignment audit failed") from None


if __name__ == "__main__":
    need(len(sys.argv)==3)
    main(Path(sys.argv[1]),Path(sys.argv[2]))
