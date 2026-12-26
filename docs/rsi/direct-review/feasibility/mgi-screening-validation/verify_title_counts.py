"""Independent aggregate replay of the cached title-roster joins."""
from collections import Counter
from pathlib import Path
from hashlib import sha256
import re
import json
import csv
import unicodedata


ROOT = Path(__file__).resolve().parent


def check(value):
    if not value:
        raise ValueError("Different bibliographic counts")


def rows(name):
    return json.loads((ROOT/name).read_bytes())


def h(data):
    return sha256(data).hexdigest()


def norm(s):
    val = " ".join(re.findall(r"[^\W_]+",unicodedata.normalize("NFKC",s).casefold()))
    return sha256(val.encode()).digest() if val else None


def counts(values, positive):
    yes = len(values & positive)
    return {"positive":yes,"negative":len(values)-yes,"n":len(values)}


def run():
    result = rows("title_feasibility.json")
    history = rows("title_history.json")
    pool = rows("roster-private.json")
    check(h((ROOT/"title_history.json").read_bytes())==result["history_sha256"])
    check(h((ROOT/"roster-private.json").read_bytes())==rows("title_plan.json")["roster_sha256"])
    titles = {}
    for name,expected in result["cached_page_sha256"].items():
        raw = (ROOT/"title_pages"/name).read_bytes()
        check(h(raw)==expected)
        obj = json.loads(raw)
        check(titles.keys().isdisjoint(obj))
        titles.update({pid:norm(t) for pid,t in obj.items()})
    frequency = Counter(titles.values())
    matched = set()
    for name,source in history["layers"].items():
        raw = (ROOT/"historical-private"/(name+".bin")).read_bytes()
        check(h(raw)==source["sha256"])
        # Each block is ordered by the digest of the normalized title.
        from bisect import bisect_left
        class SortedHashes:
            def __len__(self):
                return len(raw)//32
            def __getitem__(self,k):
                return raw[k*32:k*32+32]
        bank = SortedHashes()
        for token in frequency:
            if token and bank[bisect_left(bank,token)]==token:
                matched.add(token)
    keep = {p for p,n in titles.items() if n and frequency[n]==1 and n not in matched}
    check(set(titles)<=set(pool["train"]+pool["test"]))
    positives = set()
    for split,ids in pool.items():
        gold = set((ROOT/("G"+split+".txt")).read_text().splitlines())
        positives.update(gold)
        with (ROOT/(split+".crosswalk.txt")).open(newline="") as fp:
            codes = {p:j for _,p,j,_ in csv.reader(fp,delimiter="\t")}
        body = result["cohort"][split]
        check(counts(keep.intersection(ids),gold)==body["retained"])
        for code,item in body["journals"].items():
            subset = {p for p in ids if codes[p]==code}
            check(counts(subset,gold)==item["before"] and counts(keep & subset,gold)==item["retained"])
    check(counts(keep,positives)==result["total"])
    print(json.dumps({"verified":True,"retained":result["total"],"histories":len(history["layers"]),
                      "year_journal_cells":6},sort_keys=True))


if __name__=="__main__":
    run()
