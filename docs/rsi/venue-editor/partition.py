"""Blind journal split and mechanical routing for the seven-year frame."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

import enroll
from enroll import PRIVATE, YEARS, HERE, PILOT, source, records, require, split

SIZE = 24
TEST = ("one", "two")
FOLDS = ("train", "dev", *TEST)


def capacity(sizes):
    total = sum(n >= SIZE for n in sizes)
    dev = min(420, 60*((total-200)//60))
    require(dev >= 300, "insufficient independent journals")
    require(sum(n for n in sizes if n < SIZE) >= 2500, "insufficient training count")
    return dev


def order(domain, item):
    return records.key(f"vf-venue-v1|{domain}|{item}")


def allocate(rows, previous):
    bank = split.group(rows)
    dev = capacity(list(map(len,bank.values())))
    capable = {j for j,v in bank.items() if len(v)>=SIZE}
    chosen = sorted(capable, key=lambda j:(j not in previous,order("development",j)))[:dev]
    rest = sorted(capable-set(chosen),key=lambda j:(j in previous,-(len(bank[j])//SIZE),order("pair",j)))
    # Alternate sides within each pair, using a hash to choose the initial side.
    left,right = [],[]
    for i in range(0,len(rest),2):
        a,b = (left,right) if int(order("side",rest[i]),16)%2 else (right,left)
        a.append(rest[i])
        if i+1 < len(rest):
            b.append(rest[i+1])
    require(min(len(left),len(right))>=100, "unbalanced assessments")
    groups = {"train":set(bank)-capable,"dev":chosen,"one":left,"two":right}
    out = {}
    for name in FOLDS:
        fold = []
        for j in sorted(groups[name],key=lambda t:order("journal",t)):
            papers = sorted(bank[j],key=lambda r:order("publication",r["id"]))
            size = len(papers) if name=="train" else len(papers)//SIZE*SIZE
            fold.extend(papers[:size])
        out[name] = fold
    return out


def signature(folds, previous):
    journals, ids, titles, dois, train, known = (set() for i in range(6))
    result = {}
    for fold in FOLDS:
        rows = folds[fold]
        by_j = split.group(rows)
        topics = {h[0] for r in rows for h in r["topics"]}
        special = {h[0] for r in rows for h in r["topics"] if h[-1]}
        require(not journals.intersection(by_j), "journal overlap")
        journals.update(by_j)
        for r in rows:
            require(r["id"] not in ids and r["title"] not in titles and
                    not dois.intersection(r["doi"]), "publication overlap")
            ids.add(r["id"])
            titles.add(r["title"])
            dois.update(r["doi"])
        sizes = [len(v) for v in by_j.values()]
        if fold=="train":
            train.update(topics)
            require(max(sizes)<SIZE and len(rows)>=2500,"training")
        else:
            require(all(s%SIZE==0 for s in sizes),"incomplete block")
        stats = dict(n=len(rows), journals=len(by_j), largest=max(sizes),
                     prior_training=len(previous.intersection(by_j)),
                     fresh=len(set(by_j)-previous),
                     multiyear=sum(len({v["index"][0][:4] for v in bank})>1 for bank in by_j.values()),
                     years=dict(Counter(r["index"][0][:4] for r in rows)),
                     positions=sum(len(r["topics"]) for r in rows),
                     headings=len(topics), protein=len(special), records=records.digest(source.encoded(rows)))
        if fold!="train":
            stats.update(blocks=len(rows)//SIZE, outside_train=len(topics-train),
                         outside_train_dev=len(topics-known),
                         new_positions=sum(h[0] not in known for r in rows for h in r["topics"]),
                         new_protein_papers=sum(any(h[-1] and h[0] not in known for h in r["topics"])
                                                for r in rows))
        if fold not in TEST:
            known.update(topics)
        result[fold] = stats
    return result


def load_folds():
    enroll.protocol()
    inv = source.read(PRIVATE/"inventory.json")
    require(inv["protocol"]==enroll.PLAN and inv["eligible"]
            and inv["history"]==source.read(PRIVATE/"previous.json"), "sampling failure")
    previous = {r["journal"] for r in split.allocation(split.load_inputs())["train"]}
    require(enroll.hashes(previous)==inv["history"]["pilot_training_hash"],"earlier venues")
    pool = []
    for y in YEARS:
        raw = (PRIVATE/f"{y}-eligible.json").read_bytes()
        require(records.digest(raw)==inv["yearly"][str(y)]["eligible"],"eligibility")
        pool.extend(json.loads(raw))
    folds = allocate(pool,previous)
    report = signature(folds,previous)
    require(report["dev"]["journals"]==inv["development"] and report["train"]["n"]==inv["train"]
            and sum(report[k]["blocks"] for k in FOLDS[1:])==inv["capacity"]["24"]["blocks"]
            and sum(r["journals"] for r in report.values())==inv["capacity"]["1"]["journals"],
            "coverage")
    return folds,report


def route(folds, inv, directory=PRIVATE):
    """Move all corresponding rows by bound page and index, without scoring."""
    routes = defaultdict(list)
    targets = {}
    for name in FOLDS:
        targets[name] = [None]*len(folds[name])
        for i,row in enumerate(folds[name]):
            page,offset = row["index"]
            routes[page].append((name,i,offset))
    for y in YEARS:
        raw = (directory/f"{y}-pages.json").read_bytes()
        require(records.digest(raw)==inv["yearly"][str(y)]["manifest"],"manifest changed")
        for page,digest in json.loads(raw).items():
            rc = (directory/"receipts"/page).read_bytes()
            require(records.digest(rc)==digest,"broken receipt")
            receipt = json.loads(rc)
            pair = []
            for label in ("inputs","sealed"):
                data = (directory/label/page).read_bytes()
                require(records.digest(data)==receipt[label], "mismatched page")
                pair.append(json.loads(data))
            x,z = pair
            require(len(x)==len(z) and records.digest(source.encoded(pair))==receipt["projected"],
                    "page binding")
            for name,i,offset in routes.pop(page,[]):
                row = folds[name][i]
                require(dict(x[offset],index=[page,offset])==row and len(z[offset])==len(row["topics"]),
                        "row binding")
                targets[name][i] = z[offset]
    require(not routes and all(None not in rows for rows in targets.values()), "incomplete route")
    checks = {}
    for label,rows in targets.items():
        data = source.encoded(rows)
        source.save(directory/f"{label}-outcomes.json",data)
        checks[label] = records.digest(data)
    return checks


def bindings():
    files = [HERE/p for p in ("SAMPLING.md","enroll.py","screen_venues.py","crosscheck.py",
                              "partition.py","fit_venues.py","check_panel.py","DESIGN.md")]
    files += [PILOT/p for p in ("records.py","parents.py","support.py","check_support.py","split.py",
                                "census.py","history.py","independent.py")]
    # Historical overlap keys and cohort membership depend on these earlier
    # repository sources as well as the current census and split.
    files += [HERE.parents[2]/p for p in (
        "docs/rsi/decision-signal/availability/aliases.py",
        "docs/rsi/decision-signal/availability/audit.py",
        "docs/rsi/decision-signal/availability/inventory.py",
        "docs/rsi/decision-signal/availability/title_keys.py",
        "docs/rsi/editor-support/availability/projection.py",
        "scripts/evidence_lab/attribution_corpus.py",
        "scripts/evidence_lab/check_operator_split.py",
        "scripts/evidence_lab/fetch_mesh_records.py",
        "scripts/evidence_lab/fetch_relish.py",
        "scripts/evidence_lab/fetch_replication_titles.py",
        "scripts/evidence_lab/fetch_trial_titles.py",
        "scripts/evidence_lab/lineage_corpus.py",
        "scripts/evidence_lab/lineage_corpus_fetch.py",
        "scripts/evidence_lab/lineage_corpus_history.py",
        "scripts/evidence_lab/memory_panel.py",
        "scripts/evidence_lab/operator_biblio_ranking.py",
        "scripts/evidence_lab/operator_biblio_sources.py",
        "scripts/evidence_lab/operator_panel.py",
        "scripts/evidence_lab/operator_titles.py",
        "scripts/evidence_lab/relish_corpus.py",
        "scripts/evidence_lab/relish_exclusions.py",
        "scripts/evidence_lab/trec_inventory.py",
        "scripts/evidence_lab/trial_citations.py",
        "src/agent/scientist/evidence_lab/salience.py",
    )]
    return {p.relative_to(HERE.parents[2]).as_posix():records.digest(p.read_bytes().replace(b"\r\n",b"\n"))
            for p in files}


def frozen():
    require(source.read(HERE/"split-lock.json")==bindings(), "changed allocation or estimators")
    for file in ("inventory.json","roster.json"):
        require((PRIVATE/file).read_bytes()==(HERE/file).read_bytes().replace(b"\r\n",b"\n"),
                "allocation commitment changed")


def run(routing):
    folds,report = load_folds()
    if routing:
        frozen()
        require(source.read(PRIVATE/"roster.json")==report, "allocation changed")
        hashes = route(folds,source.read(PRIVATE/"inventory.json"))
        source.save(PRIVATE/"routing.json",source.encoded(hashes))
        print("routed",list(hashes))
    else:
        source.save(PRIVATE/"roster.json",source.encoded(report))
        source.save(PRIVATE/"split-lock.json",source.encoded(bindings()))
        print(json.dumps(report,sort_keys=True,indent=2))


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--route",action="store_true")
    run(p.parse_args().route)
