"""Replace words in each article by local equality classes. This step makes no comparisons."""
import re
import sys

import reading
from catalogue import need, pack

saved=sys.path[:]
try:
    sys.path.insert(0,str(reading.frame.OLD))
    import similarity as fields
finally:
    sys.path[:]=saved


def enumeration(words):
    return {word:i for i,word in enumerate(dict.fromkeys(words))}


def numbers(values):
    return sorted(set(n.lstrip("0") for n in values if re.fullmatch("[0-9]{1,12}",n) and n.strip("0")))


def project(document):
    titles=[r["words"] for r in document["references"]]
    contexts=[[item["pre"],item["post"]] for item in document["anchors"]]
    sequences=[document["citing"],*titles,*(words for pair in contexts for words in pair)]
    dictionary=enumeration(w for sentence in sequences for w in sentence)
    stems=enumeration(fields.stem(w) for w in dictionary)
    grams=enumeration(g for w in dictionary for g in sorted(fields.ngrams([w])))
    groups=[[stems[fields.stem(w)],sorted(grams[g] for g in fields.ngrams([w]))] for w in dictionary]

    def code(sentence):
        return [dictionary[w] for w in sentence]

    symbols=dict(background=code(document["citing"]),titles=list(map(code,titles)),
                 contexts=[[code(l),code(r)] for l,r in contexts],groups=groups)
    refs=[dict(keys=r["keys"],numbers=numbers(r["numbers"])) for r in document["references"]]
    links=[[a["paragraph"],a["target"]] for a in document["anchors"]]
    meta=dict(state="parsed",source=document["meta"],refs=refs,links=links)
    validate(meta,symbols)
    return meta,symbols


def summary(raw,row):
    try:
        parsed=reading.read_article(raw,row)
    except reading.Exclude as exc:
        need(str(exc) in reading.REASONS)
        return dict(state=str(exc)),None
    return project(parsed)


def vector(items):
    return type(items) is list and all(type(v) is int and v>=0 for v in items)


def dense(items):
    need(items and min(items)==0 and max(items)==len(items)-1)


def tags(items):
    return (type(items) is list and items and items==sorted(set(items)) and
            all(re.fullmatch("[artdp][0-9a-f]{64}",x) for x in items))


def validate_meta(record):
    if record["state"]!="parsed":
        need(set(record)=={"state"} and record["state"] in
             reading.REASONS|{"missing","unavailable","oversize"})
        return
    need(set(record)=={"source","links","refs","state"})
    source,refs,links=record["source"],record["refs"],record["links"]
    need(set(source)=={"license","authors","serials","keys"} and source["license"]==reading.PUBLIC)
    need(source["authors"] and source["authors"]==sorted(set(source["authors"])))
    need(all(re.fullmatch("[a-f0-9]{64}",a) for a in source["authors"]))
    need(source["serials"] and source["serials"]==reading.serials(";".join(source["serials"])))
    need(tags(source["keys"]) and 12<=len(refs)<=200 and len(links)<=len(refs))
    seen=set(source["keys"])
    for r in refs:
        need(set(r)=={"numbers","keys"} and tags(r["keys"]) and seen.isdisjoint(r["keys"]))
        need(r["numbers"]==numbers(r["numbers"]))
        need(all("r"+reading.key("med/"+v) in r["keys"] for v in r["numbers"]))
        seen.update(r["keys"])
    need(all(vector(x) and len(x)==2 and x[1]<len(refs) for x in links))
    need([p for p,_ in links]==sorted({p for p,_ in links}))
    need(len({t for _,t in links})==len(links))


def validate(record,data):
    validate_meta(record)
    need(record["state"]=="parsed" and set(data)=={"groups","background","titles","contexts"})
    heads,contexts,groups=data["titles"],data["contexts"],data["groups"]
    need(len(heads)==len(record["refs"]) and len(contexts)==len(record["links"]))
    need(len(data["background"])>=2 and all(3<=len(x)<=60 for x in heads))
    need(all(len(l)<=26 and len(r)<=12 and len(l)+len(r)>=6 for l,r in contexts))
    seq=[data["background"],*heads,*(t for pair in contexts for t in pair)]
    need(all(vector(v) for v in seq))
    words={w for words in seq for w in words}
    dense(words)
    need(len(groups)==len(words))
    roots=set()
    chars=set()
    for k,items in groups:
        need(type(k) is int and k>=0 and vector(items) and items==sorted(set(items)) and items)
        roots.add(k)
        chars.update(items)
    dense(roots)
    dense(chars)
    need(len(pack(data))<8*1024**2)
