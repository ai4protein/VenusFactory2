"""Reconstruct ordered panels and scaled term comparisons without the first feature code."""
from math import fsum, log, log1p, sqrt

from catalogue import need, pack, sha
from placement import GROUPS, ROLES


def replay(schedule,stage,seed,source):
    # Recompute all randomized positions by sorting pairs of hash and index.
    def arrange(values,*args):
        keyed=[(sha(pack(["citation-panel-v1",seed.hex(),*args,x])),x) for x in values]
        need(len({key for key,_ in keyed})==len(keyed))
        return [v for k,v in sorted(keyed)]

    need(stage in ("support","endpoint"))
    selections={}
    seen=set()
    for g in GROUPS:
        rows=[]
        blocks=schedule[g]["histories"]
        if stage=="endpoint":
            blocks=[dict(held=[p]) for p in schedule[g]["held"]]
        for b,rec in enumerate(blocks):
            item={}
            for name,parts in rec.items():
                need(name in ROLES and (name=="held")==(stage=="endpoint"))
                chosen={}
                for j,count in parts:
                    need(j not in seen)
                    seen.add(j)
                    row,links=source[j]
                    need(row["group"]==g and 1<=count<=len(row["contexts"]))
                    indices=arrange(row["contexts"],"context",j)[:count]
                    targets=[links[i][1] for i in indices]
                    need(len(set(targets))==count)
                    other=[v for v in row["titles"] if v not in targets]
                    panel=targets+arrange(other,"background",j)[:12-count]
                    need(len(panel)==12 and set(panel)<=set(row["titles"]))
                    for i in indices:
                        options=arrange(panel,"candidate",j,i)
                        matches=[k for k,v in enumerate(options) if v==links[i][1]]
                        need(len(matches)==1)
                        chosen[j,i]=(j,i,options,matches[0])
                order=arrange(chosen,"order",g,b,name)
                item[name]=[chosen[x] for x in order]
            rows.append(item)
        selections[g]=rows
    need(seen==set(source))
    return selections


def overlap(a,b):
    return 2*len(a.intersection(b))/max(1,len(a)+len(b))


def independent(symbols,options,index):
    """Count terms directly in each list and use the stored equivalence relations."""
    docs=[symbols["titles"][k] for k in options]
    length=sum(map(len,docs))/len(docs)
    left,right=symbols["contexts"][index]
    text=left+right
    pre=set(left[-10:])
    all_words=set(text)
    bg=set(symbols["background"])
    rest=all_words-bg
    vocab=set().union(*docs)
    idf={}
    for w in vocab:
        n=sum(w in t for t in docs)
        idf[w]=log1p((len(docs)-n+.5)/(n+.5))

    def grams(x):
        return set().union(*(symbols["groups"][i][1] for i in x))

    def roots(x):
        return {symbols["groups"][i][0] for i in x}

    def pairs(x):
        return set(zip(x,x[1:]))

    def unit(tokens):
        weights={w:idf[w]*(1+log(tokens.count(w))) for w in vocab.intersection(tokens)}
        norm=sqrt(fsum(v*v for v in weights.values()))
        return {w:v/norm for w,v in weights.items()}

    x=unit(text)
    around=pairs(left).union(pairs(right))
    before=list(reversed(left))

    def proximity(w):
        a=1/(before.index(w)+1) if w in before else 0
        b=.5/(right.index(w)+1) if w in right else 0
        return idf[w]*max(a,b)

    cols=[]
    for doc in docs:
        distinct=set(doc)
        y=unit(doc)
        scale=1.2*(.25+.75*len(doc)/length)

        def match(tokens):
            return fsum(idf[w]*doc.count(w)*2.2/(doc.count(w)+scale)
                        for w in distinct.intersection(tokens))

        cols.append([match(pre),match(all_words),match(set(right)),
                     fsum(x[w]*y[w] for w in x.keys() & y.keys()),
                     len(distinct.intersection(all_words))/len(distinct),
                     fsum(map(proximity,distinct)),overlap(grams(doc),grams(text)),
                     overlap(around,pairs(doc)),overlap(roots(doc),roots(text)),
                     match(bg),match(rest),overlap(distinct,all_words)])
    peaks=list(map(max,zip(*cols,strict=True)))
    return tuple(tuple(round(1000000*(val/top)) if top else 0
                       for val,top in zip(row,peaks,strict=True)) for row in cols)
