"""Distinct-document inventory. The only retained join keys are decimal IDs and topic tokens."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import sys

from source import ROOT, META, LEDGER, save, check, dump, now
from structure import tables

sys.path.insert(0,str(ROOT.parent/"mgi-screening-validation"))
from historical_ids import audit_ids
import audit as mgi

REPORT = ROOT/"inventory.json"
EVENTS = ROOT/"checks.jsonl"


def fingerprint(blob):
    return sha256(blob).hexdigest()


def pmid_hash(seq):
    return fingerprint(("\n".join(sorted(seq,key=int))+"\n").encode())


def parse():
    topics = {}
    assignment_counts = Counter()
    token_counts = Counter()
    widths = Counter()
    partitions = Counter()
    files = rows = repeats = 0
    folds = set(("dev", "test", "train", "training", "validation", "development",
                 "fold", "testing", "holdout", "split"))
    for item,stream in tables():
        files += 1
        check(item.size==82345349 and item.name.endswith(".tsv"),"Different labels member")
        for line in stream:
            raw = line.rstrip(b"\r\n").split(b"\t")
            check(len(raw)==6,"Unexpected columns")
            pid = raw[1].decode("ascii")
            check(pid.isdecimal() and int(pid)>0 and pid==str(int(pid)), "Noncanonical identifier")
            tokens = raw[-1].split(b"||")
            check(all(t.strip() for t in tokens),"Missing label")
            normalized = frozenset(t.strip() for t in tokens)
            repeats += len(tokens)-len(normalized)
            token_counts.update(normalized)
            for token in normalized:
                if token.decode("utf8").lower() in folds:
                    partitions["explicit"] += 1
            assignment_counts[pid] += 1
            topics.setdefault(pid,set()).add(normalized)
            widths[len(normalized)] += 1
            rows += 1
    check(rows==483159 and files==1 and len(topics)==201358,"Different data inventory")
    print("Rows and IDs",rows,len(topics),"token count",len(token_counts),
          "top frequencies",sorted(token_counts.values(),reverse=True)[:17],
          "fold indicators",dict(partitions),"redundant labels",repeats,flush=True)
    check(1<len(token_counts)<100,"Last field is not a small controlled vocabulary")
    info = dict(tsv_members=files, rows=rows, columns=6, pmid_column=2, candidate_topic_column=6,
                distinct_topic_tokens=len(token_counts), redundant_tokens=repeats,
                explicit_partition_tags=sum(partitions.values()), row_label_width=dict(widths))
    return topics,assignment_counts,info


def describe(subset,topics,counts,order):
    merged = Counter()
    common = Counter()
    width = Counter()
    differing = multiple = edges = 0
    for p in subset:
        sets = topics[p]
        union = set().union(*sets)
        same = set.intersection(*(set(t) for t in sets))
        merged.update(union)
        common.update(same)
        width[len(union)] += 1
        differing += len(sets)>1
        multiple += counts[p]>1
        edges += counts[p]
    return dict(rows=edges, documents=len(subset), documents_sha256=pmid_hash(subset),
                multiple_rows=multiple, disagreeing_sets=differing, any_count=sum(merged.values()),
                unanimous_count=sum(common.values()),distinct_topics=len(merged),
                multi_topic=len(subset)-width[1],distribution=dict(width),
                counts_any=[merged[t] for t in order],counts_all=[common[t] for t in order])


def build():
    topics,counts,source = parse()
    candidates = set(topics)
    totals = Counter()
    for rows in topics.values():
        totals.update(set().union(*rows))
    order = sorted(totals,key=lambda t:(-totals[t],sha256(t).digest()))
    previous, history = audit_ids()
    check(len(previous)==1850983 and history["ids_sha256"]==mgi.PRIOR,"Prior mismatch")
    mgi.validate_receipts()
    mgi_ids = {split:mgi.roster(split)[0] for split in ("train","test")}
    union = set.union(*mgi_ids.values())
    check(len(union)==11880,"Incomplete MGI exclusion")
    extra = union - previous
    after_previous = candidates - previous
    final = after_previous - union
    overlap = dict(historical_ids=len(previous),historical_digest=mgi.PRIOR,
                   mgi_all=len(union),mgi_extra=len(extra),full_excluded_ids=len(previous|union),
                   initial_matches=len(candidates&previous),incremental_matches=len(extra&candidates),
                   match_mgi_all=len(candidates&union),match_mgi_by_year={k:len(v&candidates) for k,v in mgi_ids.items()},
                   remaining=len(final),union_sha256=pmid_hash(previous|union))
    print("Exclusions",overlap,flush=True)
    check(len(final)+overlap["initial_matches"]+overlap["incremental_matches"]==len(candidates),
          "Imbalanced document inventory")
    return dict(source=source, exclusion=overlap, ordering="Decreasing original PMID count, hashed ties",
                full=describe(candidates,topics,counts,order),
                after_earlier=describe(after_previous,topics,counts,order),
                retained=describe(final,topics,counts,order),
                receipt_sha256=fingerprint(LEDGER.read_bytes()),
                metadata_sha256=fingerprint(META.read_bytes()),
                code={name:fingerprint((ROOT/name).read_bytes()) for name in
                      ("source.py","structure.py","inventory.py")})


if __name__=="__main__":
    try:
        result = build()
        if sys.argv[1:]==["--record"]:
            save(REPORT,dump(result))
        check(REPORT.read_bytes()==dump(result),"Different aggregate counts")
        info = dict(success=True,sha256=fingerprint(REPORT.read_bytes()))
        print(json.dumps(result))
    except Exception as exc:
        info = dict(success=False,type=type(exc).__name__)
        raise
    finally:
        with EVENTS.open("ab") as fp:
            fp.write(dump(dict(at=now(),**info)))
