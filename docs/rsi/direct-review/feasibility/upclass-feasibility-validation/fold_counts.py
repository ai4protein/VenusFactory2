"""PMID-only diagnostics. The five new bins are synthetic partitions, never official splits."""
from collections import defaultdict,Counter
from itertools import combinations
import json
import re
import sys
from source import ROOT,check,sha256,save,dump,now
from structure import tables

sys.path.insert(0,str(ROOT.parent/"mgi-screening-validation"))
import audit as prior

TAXONOMY = ROOT/"taxonomy.json"
REPORT = ROOT/"fold_counts.json"
SALT = "vf-upclass-feasibility|"


def group(pid):
    return int.from_bytes(sha256((SALT+pid).encode()).digest(),"big")%5


def run():
    taxonomy = json.loads(TAXONOMY.read_bytes())
    vocabulary = set(taxonomy["classes"])
    check(len(vocabulary)==11,"Unexpected number of classes")
    records, unanimous, first, last, sizes = defaultdict(set), {}, {}, {}, Counter()
    raw_any,raw_all,raw_counts = defaultdict(set), {}, Counter()
    all_tokens = Counter()
    for _,f in tables():
        for row in f:
            fields = row.rstrip(b"\r\n").split(b"\t")
            check(len(fields)==6 and fields[1].isdigit(), "Changed tabular schema")
            p = fields[1].decode()
            tokens = set(t.decode() for t in fields[5].split(b"||"))
            raw_counts.update(tokens)
            raw_any[p].update(tokens)
            raw_all[p] = tokens if p not in raw_all else raw_all[p] & tokens
            labels = {t.lower() for t in tokens}
            check(all(re.fullmatch("[a-z0-9 &/-]{2,35}",t) for t in labels), "Unrecognized topic format")
            all_tokens.update(labels)
            sizes[p]+=1
            first.setdefault(p,labels)
            last[p]=labels
            records[p].update(labels)
            unanimous[p] = labels if p not in unanimous else (unanimous[p]&labels)
    added = all_tokens.keys()-vocabulary
    print("Topics outside the fitted vocabulary",[(s,all_tokens[s]) for s in sorted(added)],flush=True)
    old,history=prior.audit_ids()
    check(history["ids_sha256"]==prior.PRIOR,"Changed earlier inventory")
    for split in ("train","test"):
        old |= prior.roster(split)[0]
    keep = set(records)-old
    matched = {p:records[p]&vocabulary for p in keep}
    sets = [set() for _ in range(5)]
    for p in keep:
        sets[group(p)].add(p)
    check(sum(map(len,sets))==len(keep) and not any(a&b for a,b in combinations(sets,2)), "Document leak")
    seen = set().union(*sets)
    check(seen==keep,"Incomplete partition")
    output = []
    for fold in sets:
        counts = Counter(t for p in fold for t in matched[p])
        output.append(dict(n=len(fold), with_any_known=sum(bool(matched[p]) for p in fold),
                           frequencies=[counts[t] for t in sorted(vocabulary)]))
    original=json.loads((ROOT/"inventory.json").read_bytes())
    compare=original["retained"]
    check(len(keep)==compare["documents"] and sum(sizes[p] for p in keep)==compare["rows"],
          "Missing PMIDs")
    total = Counter(t for p in keep for t in records[p])
    check(sum(len(raw_any[p]) for p in keep)==compare["any_count"] and
          sum(len(raw_all[p]) for p in keep)==compare["unanimous_count"] and
          sum(len(raw_any[p])>1 for p in keep)==compare["multi_topic"],
          "Raw membership totals changed")
    check(set(all_tokens)==vocabulary and set(raw_counts)==set(s for s in raw_counts if s.lower() in vocabulary),
          "Unverified vocabulary")
    def normalized(ids):
        return dict(n=len(ids),merged_memberships=sum(len(records[p]) for p in ids),
                    unanimous_memberships=sum(len(unanimous[p]) for p in ids),
                    n_multiple_topics=sum(len(records[p])>1 for p in ids),
                    n_disagreeing=sum(records[p]!=unanimous[p] for p in ids),
                    with_both_spellings=sum(len(records[p])<len(raw_any[p]) for p in ids),
                    unclassified_only=sum(records[p]=={"unclassified"} for p in ids),
                    unclassified_and_specific=sum("unclassified" in records[p] and len(records[p])>1 for p in ids),
                    any_specific=sum(bool(records[p]-{"unclassified"}) for p in ids),
                    multiple_specific=sum(len(records[p]-{"unclassified"})>1 for p in ids),
                    specific_memberships=sum(len(records[p]-{"unclassified"}) for p in ids))
    changes={t:c for t,c in raw_counts.items() if sum(v.lower()==t.lower() for v in raw_counts)>1}
    return dict(original_split_observed=False, official_overlap="unidentifiable",
                hash_diagnostic_only=SALT,folds=output,overlap_in_new_folds=0,
                raw_spelling_rows=changes,normalized_full=normalized(records),
                normalized_retained=normalized(keep),
                topic_order=sorted(vocabulary),excess=sorted(added),absent=sorted(vocabulary-all_tokens.keys()),
                topics={t:dict(rows=all_tokens[t],all_ids=sum(t in r for r in records.values()),
                               retained=total[t],retained_unanimous=sum(t in unanimous[p] for p in keep),
                               retained_as_only=sum(records[p]=={t} for p in keep)) for t in sorted(all_tokens)},
                retained=len(keep), retained_with_any_of_11=sum(bool(matched[p]) for p in keep),
                retained_without_known=sum(not matched[p] for p in keep),
                retained_unknown_only=sum(not (matched[p]-{"unclassified"}) for p in keep),
                retained_multiple_known=sum(len(matched[p])>1 for p in keep),
                retained_without_uniform_topic=sum(not unanimous[p] for p in keep),
                retained_first_vs_last_disagree=sum(first[p]!=last[p] for p in keep),
                retained_last_different_from_union=sum(records[p]!=last[p] for p in keep),
                source_sha256=sha256((ROOT/"fold_counts.py").read_bytes()).hexdigest(),
                vocabulary_sha256=sha256(TAXONOMY.read_bytes()).hexdigest())


if __name__=="__main__":
    try:
        data=run()
        if sys.argv[1:]==["--record"]:
            save(REPORT,dump(data))
        check(REPORT.read_bytes()==dump(data),"Fold replay failed")
        status=dict(ok=True,sha256=sha256(REPORT.read_bytes()).hexdigest())
        print(json.dumps(data),flush=True)
    except BaseException as exc:
        status=dict(ok=False,error=type(exc).__name__)
        raise
    finally:
        with (ROOT/"fold_events.jsonl").open("ab") as out:
            out.write(dump(dict(at=now(),**status)))
