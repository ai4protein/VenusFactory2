"""Rebuild all previously indexed IDs without importing repository code."""
from hashlib import sha256
import json
from pathlib import Path
import re
import tarfile
from datetime import datetime, timezone
from io import BytesIO
import os
import unicodedata
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener
from zipfile import ZipFile

from scripts.evidence_lab import operator_biblio_sources as old, operator_titles as titles

HOME = Path(__file__).resolve().parents[3]
ROOT = HOME/"lineage-corpus-validation"
DOCS = Path(__file__).resolve().parents[2]/"docs/rsi/lineage-study/acquisition"
OHAT = "https://pmc-oa-opendata.s3.amazonaws.com/PMC4877757.1/13643_2016_263_MOESM1_ESM.xlsx"
OHAT_SHA = "0d326731f82e41a665a036bcca3d72ce1ee2b3d4af9e783a3dea319c31556462"
GO_HISTORY = "b080334e2ce9a0143d8162be362485423be74aa1fdc2fb200f2f7b20f3c387a6"
BC_IDENTITIES = "2ad103fb78bb395972171908af2cff907c43349714fbe92dc64414db6047af53"
canonical = titles._dump
normal = titles._normal
title_hash = titles._title_hash
read = titles._read
directory = titles._directory


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def roster_hash(ids):
    return sha256(("\n".join(sorted(ids, key=int))+"\n").encode("ascii")).hexdigest()


def decimal(value):
    return type(value) is str and re.fullmatch("[1-9][0-9]{0,8}", value)


def historical(pilot=False):
    # Stop before the title array in the historical exclusion inventory.
    expert = HOME/"expert-validation"
    raw = (expert/"exclusions.json").read_bytes()
    require(raw.startswith(b'{"ids":['), "exclusion array")
    ids = set(json.loads(raw[7:raw.index(b"]")+1]))
    del raw
    require(len(ids) == 1675807, "pre-2008")
    ids.update(json.loads((expert/"identifiers.json").read_bytes()))
    require(len(ids) == 1696792, "2008")
    for name in ["data_2006_trec2006.raw.relevance.tsv.txt", "data_2007_trecgen2007.all.judgments.tsv.txt"]:
        with (HOME/"passage-validation"/name).open("rb") as f:
            for line in f:
                if line.startswith(b"#") or not line.strip():
                    continue
                start = line.index(b"\t")+1
                ids.add(line[start:line.index(b"\t", start)].decode("ascii"))
    require(len(ids) == 1721175, "passage")
    reviews = HOME/"review-inheritance-validation"
    with (reviews/"greekc_triage_training_v02.tsv").open("rb") as f:
        for line in f:
            ids.add(line[:line.index(b"\t")].decode("ascii"))
    require(len(ids) == 1732989, "Greek")
    ids.update(json.loads((reviews/"index09"/"identifiers.json").read_bytes()))
    require(len(ids) == 1751761, "2009")
    if pilot:
        return ids
    pattern = re.compile(rb'"id"\s*:\s*"\s*([0-9]+)\s*"\s*,\s*(?:"isOpenAccess"\s*:\s*"[^"]*"\s*,\s*)?"source"\s*:\s*"MED"')
    for year, part, n, total in [(2023, "review", 68544, 1802253), (2022, "replication", 70473, 1850983)]:
        base = HOME/("direct-"+part+"-validation")
        pages = [*base.glob("search-*.json"), *(base/"refs").rglob("*.json")]
        require(len(pages) == 602, "pages")
        more = {str(int(pid)) for path in pages for pid in pattern.findall(path.read_bytes()) if int(pid)}
        ids.update(more)
        require(len(more) == n and len(ids) == total, "year "+str(year))
    original = "ee9144c7904bbe6bbf289b2dfed754fde01e4139a13cab64cc299e3c3a4f8c5a"
    require(all(map(decimal, ids)), "noncanonical ID")
    value = json.dumps(sorted(ids), separators=(",", ":")).encode("ascii")
    require(original in {sha256(data).hexdigest() for data in (value,value+b"\n")}, "history hash")
    return ids


def crosswalks():
    ids = set()
    for part in ("train", "test"):
        with (HOME/"mgi-screening-validation"/(part+".crosswalk.txt")).open("rb") as f:
            for row in f:
                start = row.index(b"\t")+1
                ids.add(row[start:row.index(b"\t", start)].decode("ascii"))
    require(len(ids) == 11880 and all(map(decimal, ids)), "crosswalks")
    return ids


def upclass():
    archive = HOME/"upclass-feasibility-validation"/"upclass_labels.tar.gz"
    expected = "f78b174f6d99b8dae68cca9b20089efc2f605733beeb08d420b1472463b49e0e"
    require(sha256(archive.read_bytes()).hexdigest() == expected, "UPCLASS archive")
    ids = set()
    n = 0
    with tarfile.open(archive, "r|gz") as tf:
        for entry in tf:
            if entry.isdir():
                continue
            require(entry.isfile() and not entry.sparse and entry.size == 82345349, "UPCLASS shape")
            with tf.extractfile(entry) as f:
                for line in f:
                    start = line.index(b"\t")+1
                    ids.add(line[start:line.index(b"\t", start)].decode("ascii"))
                    n += 1
    expected = "ad25ee9bc6dbbc0391aff918fa5b31c37273df775971ee6713bba293642c6c14"
    require(n == 483159 and len(ids) == 201358 and all(map(decimal,ids))
            and roster_hash(ids) == expected, "UPCLASS IDs")
    return ids


def excluded():
    original = historical()
    mgi = crosswalks() - original
    require(len(mgi) == 8126 and roster_hash(original|mgi)
            == "3fb95023fd00698dd72ccc827a06ed6d86574f8cb66afe6c5fbdf5b7fbe8cfdc", "MGI hash")
    up = upclass() - original - mgi
    require(len(up) == 158114 and roster_hash(up)
            == "a075dd6dd0057d047254a7263fbcde21a02be9d89938a6ad1aff6141df5ea726", "UPCLASS increment")
    return {"previous":original, "mgi_increment":mgi, "upclass_increment":up}


def summary(parts):
    pooled = set().union(*parts.values())
    return dict(increments={k:len(v) for k,v in parts.items()}, distinct=len(pooled),
                sha256=roster_hash(pooled))


def digest(raw):
    return sha256(raw).hexdigest()


def now():
    return datetime.now(timezone.utc).isoformat()


def save(path, obj):
    directory(path.parent)
    with path.open("xb") as f:
        f.write(canonical(obj))
        f.flush()
        os.fsync(f.fileno())


def record(path, event):
    directory(path.parent)
    require(not path.is_symlink(), "indirect ledger")
    with path.open("ab") as f:
        f.write(canonical(event))
        f.flush()
        os.fsync(f.fileno())


def labels_free(raw):
    # Select only the first three fields. Do not decode judgment values.
    pattern = rb'\[\s*"(Training|Test)"\s*,\s*"([1-9][0-9]{0,8})"\s*,\s*"([^"\\]*)"\s*,'
    ids, keys, entries = set(), set(), []
    for m in re.finditer(pattern, raw):
        pid, text = m[2].decode("ascii"), m[3].decode("utf8")
        require(normal(text)==text and text, "unclean BC identity")
        k = title_hash(text)
        ids.add(pid)
        keys.add(k)
        entries.append([m[1].decode("ascii"),pid,k.hex()])
    require(len(ids)==len(keys)==len(entries)==5509 and digest(canonical(entries))==BC_IDENTITIES,
            "BC bibliographic projection")
    return ids, keys


def project(raw):
    """Project only numeric first-column cells, without expanding the package on disk."""
    require(digest(raw)==OHAT_SHA, "supplement changed")
    tables = []
    with ZipFile(BytesIO(raw)) as z:
        for i,size in enumerate((7700,6331,48638),1):
            name = f"xl/worksheets/sheet{i}.xml"
            require(z.getinfo(name).file_size <= 120_000_000, "worksheet size")
            data = z.read(name)
            ids = []
            # Worksheet order is irrelevant. Ignore row 1 (the header).
            for m in re.finditer(rb'<c\b[^>]*\br="A([0-9]+)"[^>]*(?<!/)>.*?</c>',data,re.S):
                if int(m[1]) < 2:
                    continue
                first = re.search(rb'<v>([0-9]+)</v>',m[0])
                if first:
                    pid = first[1].decode("ascii")
                    require(decimal(pid), "invalid PMID")
                    ids.append(pid)
            require(len(ids)==len(set(ids))==size, "supplement roster")
            tables.append(sorted(ids,key=int))
    return tables


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def supplement():
    """Single logged public request for a pinned identifier projection."""
    ROOT.mkdir(exist_ok=True)
    directory(ROOT)
    public = ROOT/"public"
    public.mkdir(exist_ok=True)
    private = ROOT/"history-private"
    private.mkdir(exist_ok=True)
    directory(private)
    path = public/"source.jsonl"
    require(not path.exists() and not (private/"ohat.json").exists(), "earlier supplement attempt")
    lock = dict(url=OHAT, source_sha256=OHAT_SHA, method=digest(read(Path(__file__))),
                protocol=digest(read(DOCS/"PROTOCOL.md")), at=now(), phase="request")
    record(path,lock)
    req = Request(OHAT,headers={"User-Agent":"VenusFactory2-bibliographic-inventory/1.0"})
    try:
        with build_opener(NoRedirect()).open(req,timeout=75) as r:
            require(r.url==OHAT and r.status==200, "wrong endpoint")
            body = r.read(4_120_000)
        tables = project(body)
        save(private/"ohat.json",tables)
    except BaseException as exc:
        record(path,dict(phase="failure",error=type(exc).__name__,status=getattr(exc,"code",None),at=now()))
        if isinstance(exc,HTTPError):
            exc.close()
        raise
    rec = dict(phase="success",at=now(),status=200,counts=list(map(len,tables)),
               projection=digest(canonical(tables)),bytes=len(body))
    record(path,rec)
    print(rec,flush=True)


def supplement_history(ids):
    source = read(ROOT/"public"/"source.jsonl").splitlines(keepends=True)
    require(len(source)==2,"supplement log")
    request,receipt = map(titles._load,source)
    require(request["phase"]=="request" and request["url"]==OHAT and request["source_sha256"]==OHAT_SHA
            and request["protocol"]==digest(read(DOCS/"PROTOCOL.md")) and receipt["phase"]=="success"
            and receipt["counts"]==[7700,6331,48638], "supplement receipt")
    sheets = titles._load(read(ROOT/"history-private"/"ohat.json",receipt["projection"]))
    require([len(set(s)) for s in sheets]==receipt["counts"] and all(
        all(map(decimal,s)) and s==sorted(set(s),key=int) for s in sheets), "OHAT ids")
    a,b,c = map(set,sheets)
    ohat = HOME/"ohat-title-audit"
    plan = json.loads(read(ohat/"plan.json"))
    earlier = sorted(b-a-c-ids,key=int)
    require(len(earlier)==6045 and roster_hash(earlier)==plan["roster"] and plan["source"]==OHAT_SHA,
            "prior OHAT roster")
    ledger = [json.loads(line) for line in read(ohat/"audit.jsonl").splitlines()]
    events = {r["page"]:r for r in ledger if r["event"]=="success"}
    require(set(events)==set(range(7)),"missing OHAT pages")
    keys,seen = set(),set()
    for i in range(7):
        group=earlier[1000*i:1000*(i+1)]
        page=json.loads(read(ohat/"pages-private"/f"{i}.json"))
        items=page["titles"]
        require(page["request"]==plan["requests"][i]==titles._request_hash(group)
                and items.keys()<=set(group) and len(items)==events[i]["n"]
                and digest(json.dumps(items,sort_keys=True,separators=(",",":")).encode())==events[i]["projection"],
                "OHAT title identity")
        seen.update(items)
        keys.update(title_hash(t) for t in items.values() if t)
    require(len(seen)==6041 and len(keys)==6021,"OHAT title count")
    return a|b|c,keys


def history(pilot=False):
    """Full cumulative exclusions, or an explicitly retrospective sensitivity inventory."""
    previous,mgi,up = old.historical(HOME)
    names = previous | mgi | up
    del previous,mgi,up
    roots=HOME/"go-titles-validation"
    roster=titles._load(read(roots/"ids-private"/"roster.json"))
    returned,_=old.returned(roots,roster)
    names.update(title_hash(t) for t in returned.values() if t)
    require(len(names)==1821332, "pre-BC title history")
    ids = set().union(*excluded().values())
    go = HOME/"go-bibliography-validation"
    added=set()
    for event in read(go/"requests.jsonl",old.LEDGER).splitlines(keepends=True)[1::2]:
        row=titles._load(event)
        require(row["source"] in old.ORDER,"archive name")
        raw=read(go/"pairs-private"/(row["source"]+".json"),row["projection"])
        pids={pid.decode("ascii") for pid in re.findall(rb'"([1-9][0-9]{0,8})":\[',raw)}
        require(len(pids)==row["pmids"],"GO key count")
        added.update(pids)
    ids.update(added)
    require(len(added)==130440 and len(ids)==2076451 and roster_hash(ids)==GO_HISTORY,"GO IDs")
    bc,aliases = labels_free(read(HOME/"expert-document-audit"/"triage-private.json"))
    ids.update(bc)
    names.update(aliases)
    require(len(ids)==2078270 and len(names)==1823448,"BC coverage")
    ohat,keys = supplement_history(ids)
    if pilot:
        # Exclude the two pilot years' own retrievals from the pilot history.
        # Other populations are kept in full, even if they overlap the pilot.
        del ids,names
        ids=historical(True)|crosswalks()|upclass()|added|bc
        names=set(aliases)
        root=HOME/"mgi-screening-validation"
        prior=json.loads(read(root/"title_history.json"))
        for layer,meta in prior["layers"].items():
            if layer in ("reviews_2022","reviews_2023"):
                continue
            require(re.fullmatch("[a-z_0-9]+",layer),"history layer")
            raw=read(root/"historical-private"/(layer+".bin"),meta["sha256"])
            names.update(raw[j:j+32] for j in range(0,len(raw),32))
        _,mgi,up=old.historical(HOME)
        names.update(mgi)
        names.update(up)
        names.update(title_hash(t) for t in returned.values() if t)
    ids.update(ohat)
    names.update(keys)
    meta=dict(ids=len(ids),titles=len(names),ids_sha256=roster_hash(ids),
              titles_sha256=digest(b"".join(sorted(names))),ohat_ids=len(ohat),
              unicode=unicodedata.unidata_version,pilot=pilot)
    return ids,names,meta


if __name__ == "__main__":
    import sys
    if sys.argv[1:]==["--project"]:
        supplement()
    elif sys.argv[1:]==["--verify"]:
        print(history()[2])
    else:
        raise SystemExit("Use --project once for public IDs or --verify for offline checks")
