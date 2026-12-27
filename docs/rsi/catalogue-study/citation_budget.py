"""Fixed review quotas and bidirectional opportunity, using bibliography only."""
from collections import Counter, defaultdict
from fractions import Fraction as Q
from itertools import combinations
import json

import citation_frame as frame
from citation_frame import check, encode, fingerprint


def partition(rows):
    groups = defaultdict(list)
    for row in rows:
        check(set(row)=={"paper","journal","date"}, "masked inputs")
        groups[row["journal"]].append(row)
    check(len({r["paper"] for r in rows})==len(rows), "unique membership")
    panels = [[] for _ in range(8)]
    for key in sorted(groups,key=lambda k:(-len(groups[k]),k)):
        index = min(range(8),key=lambda i: (len(panels[i]),i))
        panels[index].extend(groups[key])
    result = []
    for panel in panels:
        check(len(panel)>=5,"empty batch")
        panel.sort(key=lambda r:(r["date"],int(r["paper"])))
        size, extra = divmod(len(panel),5)
        cuts = [size*i+min(i,extra) for i in range(6)]
        result.append([panel[l:r] for l,r in zip(cuts,cuts[1:])])
    return result


def opportunity(n, m):
    check(type(n) is int and type(m) is int and n>0 and 0<=m<=n, "counts")
    k = n//5
    random = Q(k*m,n)
    minimum, maximum = max(0,k+m-n), min(k,m)
    return dict(n=n, m=m, quota=k, expectation=str(random), best=maximum, worst=minimum,
                up=str(maximum-random), down=str(random-minimum),
                enough=min(m,n-m)>=2 and min(maximum-random,random-minimum)>=1)


def summarize(panels, projection):
    eligible = {r["paper"] for panel in panels for batch in panel for r in batch}
    matches = defaultdict(set)
    for paper, entry in projection:
        check(paper in eligible and entry not in matches[paper], "invalid association")
        matches[paper].add(entry)
    owners = defaultdict(set)
    journal_counts, positive_counts = Counter(), Counter()
    records = []
    for idx,panel in enumerate(panels):
        previous = None
        for j,batch in enumerate(panel):
            positives = 0
            for row in batch:
                journal_counts[row["journal"]] += 1
                if row["paper"] in matches:
                    positives += 1
                    positive_counts[row["journal"]] += 1
                    for entry in matches[row["paper"]]:
                        owners[entry].add(idx)
            first = batch[0]["date"]
            check(previous is None or first>=previous, "time reversal")
            records.append(dict(panel=idx, batch=j, same_date=previous==first,
                                **opportunity(len(batch),positives)))
            previous = batch[-1]["date"]
    cross = {k:v for k,v in owners.items() if len(v)>1}
    pairs = {pair for v in cross.values() for pair in combinations(sorted(v),2)}
    passed = sum(r["enough"] for r in records)
    return dict(batches=records, papers=len(eligible), hits=len(matches),
                links=len(projection), entries=len(owners), shared_entries=len(cross),
                connected_panels=len({j for pair in pairs for j in pair}), panel_pairs=len(pairs),
                tied_dates=sum(x["same_date"] for x in records),
                journals=len(journal_counts), positive_journals=len(positive_counts),
                repeated_journals=sum(n>1 for n in journal_counts.values()),
                repeated_hits=sum(n-1 for n in positive_counts.values()),
                max_hits_in_journal=max(positive_counts.values(),default=0),
                above=passed, proceed=passed==len(records)==40 and not cross)


def verify(report):
    rows = report["batches"]
    check([(x["panel"],x["batch"]) for x in rows]==
          [(p,b) for p in range(8) for b in range(5)],"batch order")
    for r in rows:
        check(all(r[k]==v for k,v in opportunity(r["n"],r["m"]).items()), "review quota")
    check(sum(r["m"] for r in rows)==report["hits"] and
          sum(r["n"] for r in rows)==report["papers"]==2071,"count")
    check(report["above"]==sum(r["enough"] for r in rows)
          and report["proceed"]==(report["above"]==40 and report["shared_entries"]==0),
          "feasibility decision")
    check(report["hits"]-report["positive_journals"]==report["repeated_hits"]
          and report["links"]>=report["entries"]>=report["shared_entries"]
          and report["links"]>=report["hits"], "overlap accounting")
    check(report["protocol"]==fingerprint((frame.HERE/"FEASIBILITY.md").read_bytes().replace(
          b"\r\n",b"\n")), "protocol")
    check(report["cohort"]==json.loads((frame.HERE.parent/"live-revision"/
          "lag_population.json").read_bytes())["eligible"], "cohort")
    for k in ("release","projection","pairs","counts"):
        check(len({encode(r[k]) for r in report["receipts"] if r["event"]=="complete"})==1,
              "catalogue disagreement")
    check([r["kind"] for r in report["receipts"] if r["event"]=="complete"].count("csv")==1 and
          [r["kind"] for r in report["receipts"] if r["event"]=="complete"].count("tsv")==1,
          "two sources")
    check(all(r["pairs"]==report["links"] for r in report["receipts"] if r["event"]=="complete"),
          "pair count")


def run():
    rows = frame.inputs()
    panels = partition(rows)
    events = [json.loads(r) for r in (frame.PRIVATE/"attempts.jsonl").read_bytes().splitlines()]
    projections = []
    for kind in frame.KINDS:
        raw = (frame.PRIVATE/(kind+".json")).read_bytes()
        ok, = [r for r in events if r["kind"]==kind and r["event"]=="complete"]
        check(fingerprint(raw)==ok["projection"], "data changed")
        projections.append(json.loads(raw))
    check(projections[0]==projections[1],"different associations")
    data = summarize(panels,projections[0])
    data.update(protocol=fingerprint((frame.HERE/"FEASIBILITY.md").read_bytes().replace(
                b"\r\n",b"\n")), receipts=events,
                cohort=fingerprint((frame.ROOT/"lag-validation"/"eligible.json").read_bytes()))
    verify(data)
    return data


if __name__=="__main__":
    out = run()
    frame.save(frame.HERE/"coverage.json",out)
    print({k:v for k,v in out.items() if k not in ("batches","receipts","cohort","protocol")})
    print(Counter(row["m"] for row in out["batches"]))
