"""Pre-outcome capacity calculation. Emit counts and checksums only."""
import re,csv,io,zipfile,unicodedata,json
from collections import defaultdict,Counter
from pathlib import Path
from catalogue_source import verify,need,digest,NAME,CAPACITY
WORDS=frozenset(next(line for line in Path("CAPACITY.md").read_text().splitlines() if line.startswith("    protein ")).split())
CD=re.compile(r"(?<![a-z0-9])cd[0-9]{6}(?![a-z0-9])",re.I|re.ASCII)
COLS=["","Review_URL","Review_Title","Background","Objective","Selection_criteria","Title","Abstract_clean","label"]

def old():
    base=Path("../../screening-validation/clef-external")
    files=sorted([*base.glob("full.test.*.qrels"),*base.glob("qrel_*_test.txt")])
    keys=set()
    for p in files:
        with p.open("rb") as f:
            keys.update(x.split(None,1)[0].decode("ascii").lower() for x in f if x.strip())
    need(len(files)==12 and len(keys)==90 and all(map(CD.fullmatch,keys)),"prior")
    return keys

def normalize(s):
    return " ".join(re.findall(r"[^\W_]+",unicodedata.normalize("NFKC",s).casefold()))

def projections():
    verify()
    csv.field_size_limit(2**24)
    with zipfile.ZipFile(NAME) as z:
        for member in z.infolist():
            with z.open(member) as raw, io.TextIOWrapper(raw, encoding="utf-8-sig", newline="") as f:
                rows=csv.reader(f)
                need(next(rows)==COLS,"schema")
                for row in rows:
                    need(len(row)==len(COLS),"column count")
                    yield row[1],row[2],row[6]

def key(x):
    return digest(x.encode()) if x else None

def components(entries):
    graph=defaultdict(set)
    for fam,(q,pubs,_) in entries.items():
        graph[("review",q)].add(fam)
        for p in pubs:
            graph[("candidate",p)].add(fam)
    parent={f:f for f in entries}
    def root(x):
        while parent[x]!=x:
            parent[x]=parent[parent[x]]
            x=parent[x]
        return x
    shared=set()
    repeated=0
    for (typ,_),fs in graph.items():
        if len(fs)<2:
            continue
        if typ=="candidate":
            shared.update(fs)
            repeated+=1
        a,*b=sorted(fs)
        for x in b:
            parent[root(x)]=root(a)
    sizes=Counter(root(f) for f in entries)
    return dict(components=len(sizes),largest=max(sizes.values(),default=0),
                shared_families=len(shared),shared_titles=repeated)

def screen(data,blocked):
    questions=defaultdict(set)
    mentions=set()
    title_flags={}
    pool=defaultdict(set)
    rows=invalid=0
    for address,review,candidate in data:
        rows+=1
        families=set(CD.findall(address.lower()))
        if len(families)!=1:
            invalid+=1
            continue
        family,=families
        if family in blocked:
            mentions.add(family)
            continue
        n=normalize(review)
        k=key(n)
        questions[family].add(k)
        if k not in title_flags:
            words=set(n.split())
            title_flags[k]=(bool(words&WORDS),bool(words&{"protein","proteins"}))
        if title_flags[k][0]:
            name=normalize(candidate)
            if len(name)>=30 and len(name.split())>=5:
                pool[family].add(key(name))
    clean={f:next(iter(q)) for f,q in questions.items() if len(q)==1 and None not in q}
    topics={f:k for f,k in clean.items() if title_flags[k][0]}
    selected={f:(k,pool[f],title_flags[k][1]) for f,k in topics.items() if len(pool[f])>=10}
    parts=components(selected)
    return dict(plan=CAPACITY,rows=rows,unknown_address_rows=invalid,prior_families=len(blocked),
                prior_digest=digest(("\n".join(sorted(blocked))+"\n").encode()),matched_prior=len(mentions),
                other_families=len(questions),consistent=len(clean),topics=len(topics),
                literal_topics=sum(title_flags[k][1] for k in topics.values()),
                eligible=len(selected),literal_eligible=sum(s for _,_,s in selected.values()),
                qualifying_pairs=sum(len(p) for _,p,_ in selected.values()),
                pilot_ceiling=len(selected)>=70,shared_ceiling=parts["shared_families"]>=30,**parts)

def main():
    r=screen(projections(),old())
    print(r)
    need(r['rows']>0 and r['unknown_address_rows']<r['rows'],"identifier coverage")
    with Path("blind_counts.json").open("x",encoding="utf8") as f:
        f.write(json.dumps(r,sort_keys=True)+"\n")

if __name__=="__main__":
    try:
        main()
    except Exception as e:
        print(type(e).__name__,str(e) if type(e) is ValueError else getattr(e,"code",None))
        raise SystemExit(1)
