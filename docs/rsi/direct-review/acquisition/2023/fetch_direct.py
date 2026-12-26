"""Offline planning and strictly bibliographic acquisition for the 2023 review sample."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import sys
from threading import Event

ROOT = Path(__file__).resolve().parent
W = ROOT.parent / "venus-research"
sys.dont_write_bytecode = True
sys.path.insert(0, str(W))
from scripts.evidence_lab import fetch_trial_titles as fetch, fetch_replication_titles as replica
from scripts.evidence_lab import attribution_corpus as text, review_archive, passage_panel, mesh_panel

QUERY = fetch.QUERY.replace("2025-", "2023-")
LIMIT = 600
SALT = "vf-direct-review|"
IDS = "0fcf56cfa8431d26f327df36a9091ddbd763aab2d74119e4147fe99b9de06d7c"
GREEKC_TITLES = "7ad4f55c3ed21e37227727b7aedfcdaced32d20023a422d97f1f2abce96b5078"
digest = replica.original._digest


def now():
    return datetime.now(timezone.utc).isoformat()


def note(action, **values):
    data = dict(at=now(), action=action, **values)
    with (ROOT / "events.jsonl").open("a", encoding="utf8", newline="\n") as log:
        log.write(json.dumps(data, sort_keys=True)+"\n")
    print(json.dumps(data, sort_keys=True), flush=True)


def verify(path, obj, create):
    if path.is_symlink():
        raise ValueError("Indirect file")
    if not path.exists() and create:
        fetch.save(path, obj)
    if fetch.read(path) != obj:
        raise ValueError("Unexpected change in "+path.name)


def history():
    root = ROOT.parent / "review-inheritance-validation"
    prior, names = review_archive.historical(root)
    # Read the identifier prefix only. No expert scores enter the inventory.
    data = (root / review_archive.FILENAME).read_bytes()
    if sha256(data).hexdigest() != review_archive.SHA256:
        raise ValueError("Archive checksum")
    archive_ids = {line.partition(b"\t")[0].decode("ascii") for line in data.splitlines()}
    if len(archive_ids) != 12604:
        raise ValueError("Archive count")
    titles, pages = passage_panel._titles(root, archive_ids)
    for pid in archive_ids:
        titles.setdefault(pid, "")
    if digest(titles) != GREEKC_TITLES:
        raise ValueError("Title projection mismatch")
    prior.update(archive_ids)
    names.update(t for t in titles.values() if t)
    index = root / "index09"
    manifest = passage_panel._json(index / "records.json")
    seen = set()
    for record in mesh_panel._records(index, manifest):
        if record["id"] in seen:
            raise ValueError("Duplicate index identifier")
        seen.add(record["id"])
        value = text._normal(record["title"])
        if value:
            names.add(value)
    if (len(seen) != manifest["total"] or len(seen) != 25103
            or sorted(seen, key=int) != passage_panel._json(index / "identifiers.json")):
        raise ValueError("Index coverage")
    prior.update(seen)
    if len(prior) != 1751761 or digest(sorted(prior)) != IDS:
        raise ValueError("Prior identifier mismatch")
    info = dict(ids=len(prior), titles=len(names), ids_sha256=IDS, titles_sha256=digest(sorted(names)),
                archive_titles_sha256=GREEKC_TITLES, archive_pages_sha256=pages,
                index09_manifest_sha256=digest(manifest))
    return set(map(int, prior)), names, info


def rules(info):
    modules = [fetch, replica, replica.original, text, mesh_panel, passage_panel, review_archive]
    scripts = {Path(m.__file__).name:sha256(Path(m.__file__).read_bytes()).hexdigest() for m in modules}
    scripts[Path(__file__).name] = sha256(Path(__file__).read_bytes()).hexdigest()
    return dict(history=info, scripts_sha256=scripts, api=fetch.BASE, query=QUERY,
                limit=LIMIT, review_filters=["positive canonical MED PMID", "not prior PMID",
                "normalized title not historical", "whole word protein or proteins in normalized title",
                "hasReferences=Y", "isOpenAccess=Y", "firstPublicationDate prefix 2023-"],
                order="SHA256 ASCII ascending, first occurrence per normalized title",
                order_prefix=SALT, source_fields=["source","id","title","firstPublicationDate",
                                                  "isOpenAccess","hasReferences"],
                reference_fields=["id","source","title"], history_sources=[
                    "full historical inventory including indexing 2008", "all passage 2006-07 identifiers",
                    "all available cached passage titles", "all GREEKC IDs and normalized titles",
                    "all 2009 index IDs and normalized titles before filtering"],
                assignment="fetch_replication_titles._prepare", minimum=replica.original.MINIMUM,
                group=replica.original.GROUP, pools=replica.original.POOLS, delay=fetch.DELAY,
                workers=4, page_size=1000, on_shortfall="stop", on_unavailable="stop",
                score=False)


def lock(info, create=False):
    path = ROOT / "rules.json"
    seal = ROOT / "rules.sha256"
    plan = rules(info)
    if create and (path.exists() or seal.exists() or (ROOT/"cohort.json").exists()
                   or any(ROOT.glob("search-*.json")) or (ROOT/"retrieval.jsonl").exists()):
        raise ValueError("Already initialized")
    verify(path, plan, create)
    signature = sha256(path.read_bytes()).hexdigest()
    if create:
        with seal.open("x", encoding="ascii", newline="\n") as out:
            out.write(signature+"\n")
    if seal.read_text(encoding="ascii").strip() != signature:
        raise ValueError("Rule seal mismatch")
    return signature


def select(pages, prior, names):
    docs = [item for page in pages for item in page["items"]]
    if any(page["hits"] != len(docs) for page in pages) or len({r["id"] for r in docs}) != len(docs):
        raise ValueError("Unstable search inventory")
    available = {}
    for r in docs:
        pid, title = r["id"], text._normal(r["title"])
        if (r["source"] == "MED" and pid.isascii() and pid.isdecimal() and not pid.startswith("0")
                and int(pid) not in prior and title not in names and r["hasReferences"] == "Y"
                and r["isOpenAccess"] == "Y" and r["firstPublicationDate"].startswith("2023-")
                and {"protein","proteins"}.intersection(title.split())):
            available[pid] = title
    unique = {}
    for pid in sorted(available, key=lambda x:fetch.sha(SALT+x)):
        unique.setdefault(available[pid], pid)
    plan = dict(hits=len(docs), eligible=len(available), unique=len(unique), query=QUERY,
                selected=list(unique.values())[:LIMIT])
    return plan, docs


class Inventory(fetch.Bibliography):
    def __init__(self, online):
        super().__init__(ROOT, online=online)
        self.halted = Event()

    def log(self, event):
        super().log(event)
        if event.get("status") in (401, 403, 404):
            self.halted.set()
            raise PermissionError("Archive unavailable")

    def page(self, endpoint, params, path):
        if self.halted.is_set():
            raise RuntimeError("Acquisition halted")
        if endpoint == "search":
            params = dict(params, query=QUERY)
        try:
            return super().page(endpoint, params, path)
        except Exception:
            self.halted.set()
            raise

    def restricted(self, pid):
        try:
            return self.references(pid)
        except Exception:
            self.halted.set()
            raise


def collect(prior, names, info, signature, online):
    cache = Inventory(online)
    cohort, docs = select(cache.reviews(), prior, names)
    selected = cohort["selected"]
    note("selection", hits=len(docs), eligible=cohort["eligible"], unique=cohort["unique"],
         selected=len(selected), cutoff=LIMIT)
    if len(selected) != LIMIT:
        raise ValueError("Insufficient eligible reviews")
    verify(ROOT/"cohort.json", cohort, online)
    if online:
        (ROOT / "refs").mkdir(exist_ok=True)
    refs = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        for pid, records in zip(selected, pool.map(cache.restricted, selected), strict=True):
            refs[pid] = records
            if len(refs) % 50 == 0:
                note("bibliographies", count=len(refs))
    # Only cohort accounting. Never build ranks, judgments or outcome tables.
    meta, _, _, _, _ = replica._prepare(docs, selected, refs, prior, names)
    for key in ("prior_source_sha256", "prior_cohort_sha256"):
        meta["legacy_2025_"+key] = meta.pop(key)
    meta.update(source_sha256=digest([docs, refs]), cohort_sha256=digest(cohort),
                rules_sha256=signature, history=info)
    verify(ROOT/"inventory.json", meta, online)
    note("inventory", groups=meta["topics"], queries=meta["reviews"], candidates=meta["candidates"],
         references=meta["references"], below_minimum=meta["below_minimum"],
         remainder=meta["remainder"], inventory_sha256=digest(meta))


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--lock", action="store_true")
    action.add_argument("--fetch", action="store_true")
    action.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    prior, names, info = history()
    signature = lock(info, create=args.lock)
    if args.lock:
        note("locked", **info, rules_sha256=signature)
        return
    note("start", online=args.fetch, rules_sha256=signature)
    collect(prior, names, info, signature, args.fetch)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        tb = exc.__traceback__
        while tb.tb_next:
            tb = tb.tb_next
        note("halt", error=type(exc).__name__, status=getattr(exc,"code",None),
             location=Path(tb.tb_frame.f_code.co_filename).name, line=tb.tb_lineno)
        raise SystemExit(1)
