"""Use only the historical alias inventories and the direction-blind public pair stream."""
import sys, json,re
from pathlib import Path
import union_roles as u
from capacity import key,need,normalize,digest
BASE=Path(__file__).resolve().parents[2]/"versions-study"/"docs"/"rsi"/"learner-revision"
sys.path.insert(0,str(BASE))
import era_metadata as meta
import era_screen as before

def aliases():
    args,report,extra=before.prior()
    ids,families,lag,probe=args
    need(report["previous"]==3342142 and len(probe)==62,"history")
    _,data,receipt=meta.collect(False)
    need(meta.f.read(BASE/"era_receipts.json")==meta.wire(receipt) and len(data)==66513,"era replay")
    titles=extra["titles"]
    dois=extra["dois"]
    papers=set()
    for r in data:
        if r["title"]:
            titles.add(bytes.fromhex(r["title"]))
        dois.update(r["doi"])
        papers.add(r["paper"])
    info=dict(before=report,era=receipt["projection"],era_papers=len(papers),titles=len(titles),dois=len(dois))
    need(len(papers)==66513,"era")
    return info,(ids,families,lag,papers),titles,dois,probe

def synergy():
    rows=list(Path("../../screening-validation/raw").glob("*/metadata.json"))
    def doi(p):
        item=json.loads(p.read_bytes())["publication"]["doi"]
        return re.sub(r"^(?:https?://(?:dx\.)?doi[.]org/|doi:\s*)","",item.strip().casefold())
    vals=sorted(doi(p) for p in rows)
    need(len(vals)==119 and len(set(vals))==115 and digest(("\n".join(vals)+"\n").encode())==
         "914d7f2722e312a29b68f4f72245432f401fddc5d033121e5d2e6bec67598042","publication DOI set")
    need(not any(u.CD.search(x) or "14651858" in x for x in vals),"overlap requires removal")
    return sorted(set(vals))

def filter_titles(records,titles,probes):
    for a,q,p in records:
        k=key(normalize(p))
        if k and (bytes.fromhex(k) in titles or k in probes):
            p=""
        yield a,q,p

def main():
    u.require_inputs()
    need(len(synergy())==115,"review DOI")
    info,_,titles,_,probe=aliases()
    print("earlier titles",info["titles"],flush=True)
    prior=json.loads(Path("union_counts.json").read_bytes())
    need(prior["union"]==u.LOCK and prior["eligible"]>=70,"stopped")
    counts=u.screen(filter_titles(u.pairs(),titles,probe),u.historical())
    need(counts["topics"]==prior["topics"] and counts["eligible"]<=prior["eligible"],"family")
    out=dict(union=u.LOCK,inventory=info,filtered=counts)
    with Path("title_counts.json").open("x",encoding="utf8") as f:
        f.write(json.dumps(out,sort_keys=True)+"\n")
    print(counts)

if __name__=="__main__":
    main()
