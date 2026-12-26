"""Check membership and publication provenance across a fixed set of years."""
from collections import Counter
from datetime import datetime
import json
from urllib.parse import urlencode

import enroll
import crosscheck

from enroll import YEARS, PRIVATE, source, require, records


def manifest_rows(directory, y):
    manifest = source.read(directory/f"{y}-pages.json")
    for name in sorted(manifest):
        raw = (directory/"receipts"/name).read_bytes()
        require(records.digest(raw)==manifest[name],"receipt")
        receipt = json.loads(raw)
        data = (directory/"inputs"/name).read_bytes()
        require(records.digest(data)==receipt["inputs"],"inputs")
        for i,row in enumerate(json.loads(data)):
            yield dict(row, index=[name,i])


def classify(r, year, prior, freq):
    ids,titles,doi,banned,_ = prior
    if r["id"] in ids:
        return "prior_id"
    if freq[0][r["id"]] > 1:
        return "shared_id"
    if not r["title"] or not r["protein"]:
        return "title"
    if bytes.fromhex(r["title"]) in titles:
        return "prior_title"
    if freq[1][r["title"]]>1:
        return "shared_title"
    if doi.intersection(r["doi"]):
        return "prior_doi"
    if any(freq[2][k]>1 for k in r["doi"]):
        return "shared_doi"
    if not r["manual"]:
        return "indexing"
    if not year<=r["year"]<=year+2:
        return "completion"
    if not r["journal"]:
        return "journal"
    if r["journal"] in banned:
        return "prior_venue"
    if len(r["topics"])<2 or not r["complete"]:
        return "headings"
    return "included"


def identity(endpoint, params):
    url = source.HOST+endpoint+".fcgi?"+urlencode(
        dict(db="pubmed",tool="VenusFactory2Bibliometrics",**params))
    return records.digest(url.encode())


def verify_receipts(directory):
    require(directory.resolve()==enroll.PRIVATE.resolve(), "unexpected census directory")
    log = (directory/"metadata.jsonl").read_bytes()
    completed,failed = {}, Counter()
    last = None
    unresolved = set()
    for line in log.splitlines():
        event = json.loads(line)
        start = datetime.fromisoformat(event["at"])
        require(last is None or last<=start,"nonchronological receipt")
        last = start
        stamp = event["request"]
        require(stamp not in completed,"repeated success")
        # A socket read can abort outside the original fetcher's caught errors.
        # Its finally block still appends the unchanged request-only receipt.
        if set(event)=={"at","attempt","endpoint","request"} and event["endpoint"]=="efetch":
            unresolved.add(stamp)
            failed[("efetch","interrupted")] += 1
        elif "error" in event:
            unresolved.add(stamp)
            failed[(event["endpoint"],event["error"])] += 1
        else:
            completed[stamp] = event["projected"]
            unresolved.discard(stamp)
    require(not unresolved, "unmatched failed requests")
    rejected = sum(failed.values())
    for y in YEARS:
        ids = enroll.annual(y,False)
        for month in range(13):
            file = directory/f"{y}-{month:02d}.json"
            term = source.QUERY.format(period=source.read(file)["period"])
            stamp = identity("esearch",dict(retmode="json",term=term,retmax=9999 if month else 0))
            require(completed.pop(stamp,None)==records.digest(file.read_bytes()), "search binding")
        require(source.read(directory/f"{y}-ids.json")==ids,"year IDs")
        for n in range(0,len(ids),records.SIZE):
            group = ids[n:n+records.SIZE]
            stamp = identity("efetch",dict(id=",".join(group),retmode="xml"))
            receipt = source.read(directory/"receipts"/f"{y}-{n//records.SIZE:04d}.json")
            require(completed.pop(stamp,None)==receipt["projected"],"batch binding")
    require(not completed,"unmatched requests")
    return dict(archive=records.digest(log), requests=len(log.splitlines()), failures=rejected,
                reasons={f"{k[0]}-{k[1]}":v for k,v in failed.items()})


def survey():
    previous,prior = enroll.prior()
    require(previous==source.read(PRIVATE/"previous.json"), "old inventory")
    verified = crosscheck.check(PRIVATE,prior)
    receipts = verify_receipts(PRIVATE)
    freq = Counter(),Counter(),Counter()
    for y in YEARS:
        for r in manifest_rows(PRIVATE,y):
            freq[0][r["id"]] += 1
            freq[1][r["title"]] += 1
            freq[2].update(r["doi"])
    samples = {}
    journals = Counter()
    for y in YEARS:
        flow = Counter()
        kept = []
        for r in manifest_rows(PRIVATE,y):
            step = classify(r,y,prior,freq)
            flow[step]+=1
            if step=="included":
                kept.append(r)
        require({r["id"] for r in kept}==verified[y] and len(kept)==len(verified[y]),
                "independent eligibility mismatch")
        raw = source.encoded(kept)
        source.save(PRIVATE/f"{y}-eligible.json",raw)
        journals.update(r["journal"] for r in kept)
        samples[y]=dict(flow=flow,eligible=records.digest(raw),
                        manifest=records.digest((PRIVATE/f"{y}-pages.json").read_bytes()))
    require(not set(journals).intersection(prior[3]),"reserved venue in roster")
    population = {}
    for n in (1,12,24,48,72,96,120):
        active = {j for j,v in journals.items() if v>=n}
        population[n]=dict(journals=len(active),fresh=len(active-prior[4]),
                           papers=sum(journals[j] for j in active),
                           blocks=sum(journals[j]//24 for j in active))
    total = population[24]["journals"]
    dev = max(0,min(420,60*((total-200)//60)))
    train = sum(v for v in journals.values() if v<24)
    return dict(protocol=enroll.PLAN,history=previous, receipts=receipts, distinct=len(freq[0]),
                input_rows=sum(freq[0].values()),yearly=samples, capacity=population,train=train,
                eligible=dev>=300 and train>=2500, development=dev)


if __name__=="__main__":
    report = survey()
    source.save(PRIVATE/"inventory.json",source.encoded(report))
    print(json.dumps(report,sort_keys=True,indent=2))
