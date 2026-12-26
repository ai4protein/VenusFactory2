"""PMID keys and normalized title digests only. No evidence labels."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import unicodedata

import history

ROOT = Path(__file__).resolve().parent
GO = ROOT.parent/"go-bibliography-validation"
MGI = ROOT.parent/"mgi-screening-validation"
UP = ROOT.parent/"upclass-titles-validation"
EXPECTED = "cd7f72f197888c5a7cdbb7fec1150a0e9ff7b415ebc05ff8be2ca167a911044d"
HISTORY = "abaeb4e1d623b48ff2154d86b27eb18845c8c9e92bd5ade653a13aa33faf64f6"
TITLE_UNION = 1765835
SOURCES = {
    "go_counts":(GO/"counts.json","b250d3f8caf6cc8422a407a7cb018f73b11591dee8e00218bed66332768bd676"),
    "go_plan":(GO/"plan.json","2415eede8ed15d4ed8bf4bce8df539e95aaf6c5cc9da8efa79e3f18bba0b7a79"),
    "go_receipts":(GO/"requests.jsonl","c523b390ef3cab91e0677c42df471b85058fc46f7189267ef94e2b685a347d0f"),
    "up_summary":(UP/"post"/"summary.json","11ce9c65400373d27a5807571617c84f1eb05ec5a20ec23afdfac216b7086447"),
    "up_plan":(UP/"post"/"plan.json","8d3df89d3bd986ea4b1ac1bba9519d5eb042f15f9dd5e9f08f62eb8339a7b84e"),
    "up_receipts":(UP/"post"/"requests.jsonl","0ecb3f329ff9b9202904fbcfdf9d2f766e53fa372ca3aaa5d76987200d56498d"),
    "historical_titles":(MGI/"title_history.json","72d1744f4b9cec9e796785d7c1cdc2c29dd481d2d2eb20563e6364fc293a374a"),
    "mgi_receipts":(MGI/"title_requests.jsonl","0c67515d3e9b3481633cc1a693c4c05a0fb15b1c3b97628458dc44ad1a393569"),
    "mgi_plan":(MGI/"title_plan.json","66941cd68076c9ac384e1837d741a9ee3531b0eed5606bdf605d396a10e86196"),
    "mgi_roster":(MGI/"roster-private.json","64bd4d3006b536cdc1a7a17a2e415d2ecfedb74bc16fba214f11a4718c223452"),
}
REASONS = ("not_returned","empty_title","historical_title","mgi_title","upclass_title","duplicate_title")
check = history.require
roster_hash = history.roster_hash
canonical = history.decimal


def digest(data):
    return sha256(data).hexdigest()


def pack(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                       allow_nan=False)+"\n").encode("utf8")


def checked(path, expected=None):
    check(not path.is_symlink() and path.is_file(),"Indirect or missing input")
    raw = path.read_bytes()
    if expected is not None:
        check(digest(raw)==expected,"Source hash")
    return raw


def load(name):
    return json.loads(checked(*SOURCES[name]))


def receipts(name):
    events = [json.loads(row) for row in checked(*SOURCES[name]).splitlines()]
    check(len(events)%2==0 and all(e["phase"]=="success" for e in events[1::2]),"Prior sequence")
    return events[1::2]


def verify_roster(ids):
    check(len(ids)==len(set(ids))==55543 and all(map(canonical,ids)) and ids==sorted(ids,key=int)
          and roster_hash(ids)==EXPECTED,"Changed GO roster")


def roster():
    report, plan = load("go_counts"), load("go_plan")
    check(plan["order"]==["MOUSE","HUMAN","YEAST","ARATH","DROME","CAEEL"],"Species")
    old = set().union(*history.excluded().values())
    check(roster_hash(old)==report["history"]["sha256"]==HISTORY,"Prior roster")
    sources, seen = {}, Counter()
    for s,event in zip(plan["order"],receipts("go_receipts"),strict=True):
        check(event["source"]==s and event["plan"]==SOURCES["go_plan"][1],"Source order")
        raw = checked(GO/"pairs-private"/(s+".json"),event["projection"])
        # Only extract the already verified PMID keys, never the code lists.
        found = re.findall(rb'"([1-9][0-9]{0,8})":\[',raw)
        keys = {p.decode("ascii") for p in found}
        check(len(found)==len(keys)==event["pmids"],"Source key count")
        fresh = keys-old
        check(roster_hash(fresh)==report["sources"][s]["fresh"]["roster_sha256"],"Fresh hash")
        sources[s] = fresh
        seen.update(fresh)
    shared = {p for p,n in seen.items() if n>1}
    check(len(seen)==59228 and len(shared)==3685,"Cross-source count")
    for s,keys in sources.items():
        keys.difference_update(shared)
        check(roster_hash(keys)==report["sources"][s]["exclusive"]["roster_sha256"],"Exclusive hash")
    ids = sorted(seen.keys()-shared,key=int)
    verify_roster(ids)
    return ids, sources


def title_key(value):
    check(type(value) is str,"Title type")
    normal = " ".join(re.findall(r"[^\W_]+",unicodedata.normalize("NFKC",value).casefold()))
    return sha256(normal.encode("utf8")).digest() if normal else None


def historical_titles():
    info = load("historical_titles")
    earlier = set()
    for name in info["order"]:
        check(re.fullmatch("[a-z_0-9]+",name),"Invalid history layer")
        layer = info["layers"][name]
        raw = checked(MGI/"historical-private"/(name+".bin"),layer["sha256"])
        check(len(raw)==layer["distinct"]*32,"Title block")
        count = len(earlier)
        earlier.update(raw[i:i+32] for i in range(0,len(raw),32))
        check(len(earlier)-count==layer["new"],"Historical increment")
    check(len(earlier)==1599658 and digest(b"".join(sorted(earlier)))==info["digest_sha256"],
          "Historical title bank")
    names = load("mgi_roster")
    ids = sorted(names["train"]+names["test"],key=int)
    mgi = set()
    check(len(ids)==len(set(ids))==8126 and load("mgi_plan")["pages"]==55,"MGI roster")
    for i,rec in enumerate(receipts("mgi_receipts")):
        check(rec["page"]==i and rec["plan"]==SOURCES["mgi_plan"][1],"MGI receipt")
        page = json.loads(checked(MGI/"title_pages"/f"{i:04d}.json",rec["projection"]))
        check(set(page)==set(ids[i*150:(i+1)*150]),"MGI page")
        mgi.update(map(title_key,page.values()))
    check(None not in mgi and len(mgi)==8126 and len(mgi & earlier)==3,"MGI count")
    plan, result = load("up_plan"),load("up_summary")
    ids = json.loads(checked(UP/"roster-private.json"))
    check(len(ids)==len(set(ids))==158114 and ids==sorted(ids,key=int)
          and roster_hash(ids)==plan["roster_sha256"] and plan["unicode"]==unicodedata.unidata_version,
          "UPCLASS roster")
    up = set()
    count = 0
    for i,rec in enumerate(receipts("up_receipts")):
        check(rec["page"]==i and rec["plan"]==SOURCES["up_plan"][1],"UPCLASS receipt")
        page = json.loads(checked(UP/"post"/"pages-private"/f"{i:04d}.json"))
        titles = page["titles"]
        check(page["receipt"]==rec and digest(pack(titles))==rec["projection"]
              and set(titles)<=set(ids[i*1000:(i+1)*1000])
              and len(titles)==rec["returned"],"UPCLASS page")
        up.update(map(title_key,titles.values()))
        count += len(titles)
    check(count==result["returned"]==158111 and None not in up and len(up)==158103
          and len(up&earlier)==49 and not up&mgi and len(earlier|mgi|up)==TITLE_UNION,"UPCLASS count")
    return earlier,mgi,up


def classify(ids, returned, earlier, mgi, up, sources):
    check(set(returned)<=set(ids) and set().union(*sources.values())==set(ids)
          and sum(map(len,sources.values()))==len(ids)==len(set(ids)), "Cohort")
    keys = {pid:title_key(value) for pid,value in returned.items()}
    multiplicity = Counter(k for k in keys.values() if k)
    keep, omitted = [], {}
    for pid in ids:
        key = keys.get(pid)
        flags = (pid not in returned, pid in returned and not key, key in earlier, key in mgi,
                 key in up, multiplicity[key]>1)
        reasons = [r for r,flag in zip(REASONS,flags,strict=True) if flag]
        if reasons:
            omitted[pid] = reasons
        else:
            keep.append(pid)
    accepted = set(keep)
    def stats(group):
        all_counts = Counter(dict.fromkeys(REASONS,0))
        first = all_counts.copy()
        for pid in group:
            if pid in omitted:
                all_counts.update(omitted[pid])
                first[omitted[pid][0]] += 1
        retained = group&accepted
        check(len(retained)+first.total()==len(group),"Exclusion accounting")
        return dict(requested=len(group),returned=len(group&keys.keys()),
                    nonempty=sum(bool(keys.get(pid)) for pid in group),retained=len(retained),
                    retained_sha256=roster_hash(retained),all_reasons=dict(all_counts),first_reason=dict(first))
    out = stats(set(ids))
    out.update(distinct_nonempty=len(multiplicity),duplicate_sets=sum(n>1 for n in multiplicity.values()),
               sources={s:stats(group) for s,group in sources.items()})
    return out,dict(kept=keep,omitted=omitted)
