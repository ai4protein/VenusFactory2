"""Offline checks on shared counts and request metadata, with no source rows."""
from collections import Counter, defaultdict
from datetime import datetime
from hashlib import sha256
from pathlib import Path
import json
import re

from rebuild_pool import HERE, ARCHIVE, TOPICS, load, prior, require
from export_log import wire

LOCKS = {
    "SCOPE.md":"c80bcc7cbe9b3e98aff1cd2907a1b50e4c12a9b4884e2d7b316c48fea61d5250",
    "CAPACITY.md":"bb19d6f190e3aa70c292f10dd58f549a3a40d2c5671ab3b09fa1d30729707471",
    "UNION.md":"7146e08677f965320958e55d6ecb563054c113a1f8d5801c9f9dc0287574fe78",
    "PAST_REVIEWS.md":"598d6be647c8fd530e8a2d05c547ae9de82915bb60bb55c15a3bc5410bf4d252",
    "IDENTITY.md":"70d80410ff91af0e7817bbc6320b56ab8eb263411ea8c23096ca0be44baf0f26",
    "RECHECK.md":"87173f4b991c78aff6b5c109e8609c41e082d5510774ed76f7d7424275c3af52",
    "BOOK.md":"3fac83ebb1d847f20ce731240412b6e216def9da67e0697366fcc2c9c284b147",
}


def sha(b):
    return sha256(b).hexdigest()


def structure(counts):
    n = counts["eligible"]
    k = counts["components"]
    largest = counts["largest"]
    require(0 <= counts.get("literal_eligible",counts.get("literal",-1)) <= n, "vocabulary")
    require((not n and k==largest==0) or
            (1<=k<=n and k*largest>=n and k+largest-1<=n), "graph")
    h = counts["shared_families"]
    require(0<=h<=n and (h==0 or h>=2) and bool(h)==bool(counts["shared_titles"]), "links")
    if "flow" in counts:
        require(0<=counts["no_doi"]<=counts["distinct"]<=counts["flow"].get("retain",0), "DOI")
        require(counts["all_missing_doi"]>=counts["no_doi"], "distinct DOI")
        require(counts["pairs"]>=max(10*n,counts["distinct"]+counts["shared_titles"]), "pairs")
        require(all(type(x) is int and x>=0 for x in counts["flow"].values()) and
                sum(counts["flow"].values())==4659, "coverage")
    else:
        require(counts["qualifying_pairs"]>=10*n and counts["consistent"]>=counts["topics"]>=n,
                "minimum family size")
        require(counts["pilot_ceiling"]==(n>=70) and counts["shared_ceiling"]==(h>=30), "initial floor")
        require(counts["prior_digest"]==TOPICS and counts["matched_prior"]==87
                and counts["unknown_address_rows"]==3450 and counts["rows"]==544157, "raw cohort")


def attempts(run,plan):
    rows=run["events"]
    histories=defaultdict(list)
    last=None
    expected=sha(b"".join(map(wire,rows)))
    require(run["log_digest"]==expected, "receipts")
    for e in rows:
        t=datetime.fromisoformat(e["utc"])
        require(last is None or (t-last).total_seconds()>.5,"request spacing")
        last=t
        h=histories[e["query"]]
        require(len(h)+1==e["attempt"]<=4 and e["plan"]==plan,"attempt order")
        require(("saved" in e)!=("failure" in e) and e["kind"] in ("esearch","efetch"),"disposition")
        if h:
            delta=(t-datetime.fromisoformat(h[-1]["utc"])).total_seconds()
            require("failure" in h[-1] and delta>=[0,4.95,11.95,29.95][len(h)],"backoff")
        if "saved" in e:
            require(e["status"]==200 and all(re.fullmatch("[0-9a-f]{64}", e[k])
                    for k in ("response","query","saved")), "integrity")
            if e["kind"]=="efetch":
                require(1<=e["requested"]==e["returned"]<=180,"metadata coverage")
            else:
                require(1<=e["requested"]<=12 and e["returned"]>=0,"search coverage")
        h.append(e)
    require(all("saved" in h[-1] for h in histories.values()),"unresolved attempt")
    require(dict(Counter(e.get("failure","ok") for e in rows))==run["counts"],"attempt count")
    return histories


def first():
    for name,expected in LOCKS.items():
        require(sha((HERE/name).read_bytes().replace(b"\r\n",b"\n"))==expected,"locked plan "+name)
    require(len(prior())==90,"number of prior reviews")
    pre=load("before_requests.json")
    titles=load("title_counts.json")
    start=[load("blind_counts.json"),load("union_counts.json"),titles["filtered"]]
    for d in start:
        structure(d)
        require(d["plan"]==LOCKS["CAPACITY.md"],"plan")
    require(start[1]["archive"]==pre["source"]==ARCHIVE and
            start[1]["union"]==titles["union"]==LOCKS["UNION.md"],"archive")
    require(pre["before"]==sha(wire(titles)) and pre["screen"]["eligible"]==start[-1]["eligible"] and
            pre["screen"]["pairs"]==start[-1]["qualifying_pairs"],"title reconciliation")
    require(start[-1]["shared_families"]//2<30,"secondary stop")
    inv=load("id_inventory.json")
    ledger=load("retrieval.json")
    cover=load("optimistic.json")
    require(ledger["archive"]["events"][-1]["received"]==ARCHIVE,"archive receipt")
    reviews=ledger["previous_reviews"]["events"]
    require(len({e["publication_key"] for e in reviews if "saved" in e})==115,"prior reviews")
    require(all(e["lock"]==LOCKS["PAST_REVIEWS.md"] for e in reviews),"review plan")
    run=ledger["first_pass"]
    histories=attempts(run,LOCKS["IDENTITY.md"])
    require(inv["audit"]==run["log_digest"] and inv["identity"]==pre["plan"]==LOCKS["IDENTITY.md"]
            and inv["plan"]==pre["requests"],"first receipts")
    c=cover["coverage"]
    require(len(histories)==inv["responses"]==c["success"] and
            len(run["events"])==inv["attempts"]==c["attempts"],"first attempts")
    failed,=[h for h in histories.values() if len(h)>1]
    require(len(failed)==2 and failed[0]["mismatch"]=="not journal articles" and
            failed[0]["response"]==failed[1]["response"]=="25f04e7231d0b3ed74deb4247fa86a1b9590c5c0f86767ada995f1c84286d798",
            "failed response")
    require(c["total_ids"]==c["partial"]+c["terminal"] and
            c["terminal"]==inv["identifiers"]==sum(h[-1]["returned"] for h in histories.values()
                                                 if h[-1]["kind"]=="efetch"),"identifier bound")
    require(c["requests"]==sha(wire(inv)) and cover["plan"]==LOCKS["RECHECK.md"],"counts source")
    require(cover["restricted"]["flow"]["quarantined"]==c["terminal_missing"],"quarantine")
    require(cover["permitted"]==(cover["restricted"]["eligible"]>=70),"repeat bound")
    for step in ("primary","aliases","restricted"):
        structure(cover[step])
    return cover,ledger

def second(cover,ledger):
    check=load("identity_recheck.json")
    require(check["plan"]==LOCKS["RECHECK.md"] and check["bound"]==sha(wire(cover)), "bound")
    run=ledger["second_pass"]
    histories=attempts(run,LOCKS["RECHECK.md"])
    require(check["audited"]==run["log_digest"] and check["attempts"]==len(run["events"])
            and check["requests"]==len(histories),"second receipts")
    all_ids=cover["coverage"]["total_ids"]
    require(sum(h[-1]["returned"] for h in histories.values() if h[-1]["kind"]=="efetch")==all_ids
            and check["exposure"]>=all_ids, "expanded retrieval")
    earlier={r["query"] for r in ledger["first_pass"]["events"] if r["kind"]=="esearch"}
    repeat={token for token,h in histories.items() if h[-1]["kind"]=="esearch"}
    require(repeat<=earlier, "new search query")
    final=check["results"]
    structure(final)
    for k in ("eligible","pairs","literal","distinct","shared_titles","shared_families"):
        require(final[k]<=cover["restricted"][k],"unexpected addition")
    require(check["capacity"]==(final["components"]>=70),"capacity decision")
    return final["components"], check["capacity"]


if __name__=="__main__":
    data,log=first()
    print("First strict screen",data["restricted"]["components"])
    print("Final groups and capacity",*second(data,log))
