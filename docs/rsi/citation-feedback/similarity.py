"""Title retrieval covariates. No target, author, venue or citation index is an input."""
from collections import Counter
from math import fsum, log, log1p, sqrt

from transport import need

SCALE = 1_000_000
FEATURES = ('left_bm25','wide_bm25','right_bm25','idf_cosine','title_coverage',
            'proximity','character','bigram','stem','background','residual','dice')


def stem(w):
    if len(w)>=6 and w.endswith('ies'):
        return w[:-3]+'y'
    if len(w)>=5 and w.endswith('s') and not w.endswith('ss'):
        return w[:-1]
    return w


def ngrams(words):
    return frozenset(token[i:i+4] for w in words for token in ('^'+w+'$',)
                     for i in range(len(token)-3))


def pairs(words):
    return frozenset(zip(words,words[1:]))


def dice(a,b):
    return 2*len(a.intersection(b))/max(1,len(a)+len(b))


def group(words):
    return (frozenset(words),ngrams(words),pairs(words),frozenset(map(stem,words)))


def relative(values):
    peak = max(values)
    need(min(values)>=0)
    if not peak:
        return (0,)*len(values)
    return tuple(round(SCALE*(v/peak)) for v in values)


class Library:
    """An article is the entire vocabulary and IDF collection for each request."""

    def __init__(self, documents, citing):
        need(12<=len(documents)<=200 and all(3<=len(t)<=60 for t in documents))
        self.size = len(documents)
        self.citing = frozenset(citing)
        self.freq = [Counter(t) for t in documents]
        df = Counter(w for m in self.freq for w in m)
        self.idf = {w:log1p((self.size-n+.5)/(n+.5)) for w,n in df.items()}
        dl = [len(t) for t in documents]
        avg = sum(dl)/self.size
        self.bm = []
        self.vectors = []
        self.groups = [group(t) for t in documents]
        for k,m in zip(dl,self.freq,strict=True):
            adjust = 1.2*(.25+.75*k/avg)
            self.bm.append({w:self.idf[w]*f*2.2/(f+adjust) for w,f in m.items()})
            self.vectors.append(self.unit(m))

    def unit(self,counts):
        v = {w:self.idf[w]*(1+log(f)) for w,f in counts.items() if w in self.idf}
        norm = sqrt(fsum(x*x for x in v.values()))
        return {w:x/norm for w,x in v.items()}

    def score(self, left, right):
        need(len(left)<=26 and len(right)<=12 and len(left)+len(right)>=6)
        context = tuple(left)+tuple(right)
        wide, grams, _, roots = group(context)
        near = frozenset(left[-10:])
        post = frozenset(right)
        residual = wide-self.citing
        bigrams = pairs(tuple(left)) | pairs(tuple(right))
        query = self.unit(Counter(context))
        distances = {}
        for k,w in enumerate(reversed(left)):
            distances.setdefault(w,1/(k+1))
        for k,w in enumerate(right):
            distances[w] = max(distances.get(w,0),.5/(k+1))
        rows = []
        for (words,g,b,s),bm,vector in zip(self.groups,self.bm,self.vectors,strict=True):
            def total(v):
                return fsum(weight for word,weight in bm.items() if word in v)
            cosine = fsum(x*query.get(w,0) for w,x in vector.items())
            distance = fsum(self.idf[w]*distances.get(w,0) for w in bm)
            rows.append((total(near),total(wide),total(post),cosine,len(wide&words)/len(words),
                         distance,dice(g,grams),dice(b,bigrams),dice(s,roots),
                         total(self.citing),total(residual),dice(wide,words)))
        columns = [relative(values) for values in zip(*rows,strict=True)]
        need(len(columns)==len(FEATURES))
        return tuple(zip(*columns,strict=True))
