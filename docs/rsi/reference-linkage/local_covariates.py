"""Literature-linkage covariates computed from article-local word equivalence classes."""
from collections import Counter
from math import fsum, log, log1p, sqrt

from catalogue import need


def scale(scores):
    largest=max(scores)
    need(min(scores)>=0)
    if largest==0:
        return [0]*len(scores)
    return [round(1_000_000*(v/largest)) for v in scores]


def score(symbols,indices,question):
    """One context and twelve titles. No target position or article identity is an argument."""
    need(len(indices)==12 and len(set(indices))==12)
    need(all(type(i) is int and 0<=i<len(symbols["titles"]) for i in indices))
    need(type(question) is int and 0<=question<len(symbols["contexts"]))
    left,right=symbols["contexts"][question]
    need(len(left)<=26 and len(right)<=12 and len(left)+len(right)>=6)
    titles=[symbols["titles"][i] for i in indices]
    lexicon=symbols["groups"]
    queries=left+right
    counts=list(map(Counter,titles))
    df=Counter(token for row in counts for token in row)
    avg=sum(map(len,titles))/12
    weights={w:log1p((12.5-n)/(n+.5)) for w,n in df.items()}

    def vector(row):
        raw={k:weights[k]*(1+log(v)) for k,v in row.items() if k in weights}
        length=sqrt(fsum(v*v for v in raw.values()))
        return {w:v/length for w,v in raw.items()}

    def chars(words):
        return {g for i in words for g in lexicon[i][1]}

    def adjacent(words):
        return set(zip(words,words[1:]))

    def roots(words):
        return {lexicon[i][0] for i in words}

    def dice(a,b):
        return 2*len(a&b)/max(1,len(a)+len(b))

    query=vector(Counter(queries))
    near=set(left[-10:])
    full=set(queries)
    after=set(right)
    common=set(symbols["background"])
    rest=full-common
    query_chars=chars(queries)
    query_pairs=adjacent(left)|adjacent(right)
    query_stems=roots(queries)
    d={}
    for i,t in enumerate(left):
        d[t]=1/(len(left)-i)
    for i,t in enumerate(right):
        d[t]=max(d.get(t,0.),.5/(1+i))

    rows=[]
    for terms,row in zip(titles,counts,strict=True):
        size=1.2*(.25+.75*len(terms)/avg)
        coeff={w:weights[w]*n*2.2/(n+size) for w,n in row.items()}

        def match(pool):
            return fsum(val for w,val in coeff.items() if w in pool)

        cosine=fsum(v*query.get(w,0) for w,v in vector(row).items())
        position=fsum(weights[w]*d.get(w,0) for w in row)
        distinct=set(row)
        rows.append([match(near),match(full),match(after),cosine,len(full&distinct)/len(distinct),
                     position,dice(query_chars,chars(terms)),dice(query_pairs,adjacent(terms)),
                     dice(query_stems,roots(terms)),match(common),match(rest),dice(full,distinct)])
    normalized=list(map(scale,zip(*rows,strict=True)))
    return tuple(zip(*normalized,strict=True))
