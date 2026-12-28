"""Rebuild anonymous classifier scores from published text collections."""
from collections import Counter, defaultdict
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
import re
from urllib.request import build_opener, HTTPRedirectHandler

HERE = Path(__file__).resolve().parent
EXPECTED = dict(a_train=2280, a_dev=4000, a_test=6000, i_pos=3536, i_neg=1959, i_test=677)
HELD = ("la_test", "li_test")


def need(condition):
    if not condition:
        raise ValueError("Curation study invariant failed")


def pack(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def value(path):
    return json.loads(path.read_bytes())


def save(path, obj):
    data = pack(obj)
    with path.open("xb") as stream:
        stream.write(data)
    return sha(data)


def log(path, obj):
    with path.open("ab") as stream:
        stream.write(pack(obj) + b"\n")


class Direct(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def acquire(folder, include_test=False):
    info = value(HERE / "sources.json")
    need(info["base"] == "https://raw.githubusercontent.com/dqshuai/text_classification-of-biomedicine/"
         "c2aee2fba42ad8b7e5fc491570cfd7bbc9dc1e9c/")
    items = {}
    for name, entry in info["files"].items():
        if not include_test and name in HELD:
            continue
        events = folder / "download.jsonl"
        log(events, dict(key=name, state="requested"))
        try:
            address = info["base"] + entry["path"]
            with build_opener(Direct).open(address, timeout=90) as response:
                need(response.status == 200 and response.url == address)
                data = response.read(12000001)
            digest = sha(data)
            log(events, dict(key=name, state="received", size=len(data), digest=digest))
            need(len(data) <= 12000000 and digest == entry["sha256"])
            items[name] = data.decode("utf8")
        except Exception as error:
            log(events, dict(key=name, state="error", kind=type(error).__name__,
                             status=getattr(error, "code", None)))
            raise
    return items


@dataclass(frozen=True)
class Record:
    pid: str
    journal: str
    title: str
    abstract: str


def field(entry, tag):
    matches = re.findall("<"+tag+">(.*?)</"+tag+">", entry, re.S)
    need(len(matches) == 1)
    return matches[0].strip()


def records(key, raw):
    if key.startswith("a_"):
        data = [row.split("\t") for row in raw.splitlines() if row.strip()]
        need(all(len(d) == 6 and d[2].strip() for d in data))
        result = [Record(d[0], d[2].strip(), d[4], d[5]) for d in data]
    else:
        entries = re.findall(r"<ENTRY>(.*?)</ENTRY>", raw, re.S)
        result = [Record(field(row,"PMID"), "", field(row,"TITLE"), field(row,"ABSTRACT"))
                  for row in entries]
    need(len(result) == len({r.pid for r in result}) == EXPECTED[key])
    need(all(re.fullmatch("[1-9][0-9]{0,8}",r.pid) for r in result))
    return result


def judgments(raw, pool, letters=False):
    pairs = [line.split() for line in raw.splitlines() if line.strip()]
    signs = {"P":1, "N":0} if letters else {"1":1, "0":0}
    need(len(pairs) == len(pool) and all(len(t)==2 and t[1] in signs for t in pairs))
    out = {i: signs[b] for i,b in pairs}
    need(len(out)==len(pairs) and set(out)=={r.pid for r in pool})
    return out


def normalize(text):
    return " ".join(re.findall("[a-z0-9]+",text.lower()))


def unique(pools):
    keys = {k:[(r.pid,normalize(r.title),normalize(r.abstract)) for r in v] for k,v in pools.items()}
    counts = [Counter(key[j] for rows in keys.values() for key in rows) for j in range(3)]
    clean, flow = {}, {}
    for k, source in pools.items():
        valid = []
        removed = Counter()
        for row, key in zip(source,keys[k],strict=True):
            if not all(key):
                removed["empty"] += 1
                continue
            for j,name in enumerate(("id","title","abstract")):
                if counts[j][key[j]] > 1:
                    removed[name] += 1
                    break
            else:
                valid.append(row)
        clean[k] = valid
        flow[k] = dict(total=len(source), kept=len(valid), excluded=removed)
    return clean, flow


def features(r):
    return sorted({(kind,word) for kind,text in enumerate((r.title,r.abstract))
                   for word in re.findall("[a-z]{3,}",text.lower())})


def fit(data):
    counts = [Counter(), Counter()]
    n = [0,0]
    for record, bit in data:
        counts[bit].update(features(record))
        n[bit] += 1
    need(min(n) > 0)
    return {word:max(-2.,min(2.,math.log(((counts[1][word]+1)*(n[0]+2)) /
                                          ((counts[0][word]+1)*(n[1]+2)))))
            for word, freq in (counts[0]+counts[1]).items() if freq >= 5}


def predict(weights, words):
    terms = [weights[word] for word in words if word in weights]
    score = math.log(1/3) + math.fsum(terms) / math.sqrt(max(1,len(terms)))
    return int(1000 / (1 + math.exp(-max(-500,min(500,score)))) + .5)

def order(kind, key):
    return sha((kind+"|"+key).encode())


def by_journal(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row.journal].append(row)
    return groups


def panels(rows, cap):
    ranked = sorted(rows, key=lambda r:order("paper",r.pid))
    return [ranked[12*i:12*(i+1)] for i in range(min(len(rows)//12,cap))]


def allocate(pools):
    candidates = by_journal(pools["a_dev"])
    ids = sorted((k for k in candidates if len(candidates[k])>=36),
                 key=lambda k:(-len(candidates[k]),order("break",k)))[:24]
    ids.sort(key=lambda k:order("wave",k))
    blocks = [panels(candidates[k],3) for k in ids]
    waves = [blocks[i:i+6] for i in range(0,len(ids),6)]
    rest = by_journal(pools["a_test"])
    act = [panels(rest[j],3) for j in sorted(rest,key=lambda k:order("wave",k))
           if j not in ids and len(rest[j])>=12]
    ias = [[p] for p in panels(pools["i_test"],EXPECTED["i_test"])]
    census = dict(development=len(ids), act=len(act), ias=len(ias),
                  act_episodes=sum(map(len,act)), ias_episodes=len(ias),
                  capacity=len(ids)==24 and len(act)>=40 and len(ias)>=40)
    return waves,dict(act=act,ias=ias),census


def project(sources):
    original = {k:records(k,sources[k]) for k in EXPECTED}
    training = judgments(sources["la_train"],original["a_train"])
    dev = judgments(sources["la_dev"],original["a_dev"])
    need(sum(training.values())==1140 and sum(dev.values())==682)
    pools, exclusions = unique(original)
    waves, test, census = allocate(pools)
    past = [(r,b) for b,k in enumerate(("i_neg","i_pos")) for r in pools[k]]
    update = [(r,training[r.pid]) for r in pools["a_train"]]
    versions = [fit(past+update), fit(update), fit(past)]

    def group_scores(groups, labels):
        def one(row):
            words = features(row)
            p = [predict(v,words) for v in versions]
            return p if labels is None else p+[labels[row.pid]]
        return [[[one(r) for r in episode] for episode in group] for group in groups]

    observed = [group_scores(w,dev) for w in waves]
    before = {task:sha(pack(group_scores(groups,None))) for task,groups in test.items()}
    flow = dict(exclusions=exclusions,census=census,forecasts=before,
                dimensions=list(map(len,versions)),source=sha((HERE/"sources.json").read_bytes()))
    held = {}
    if any(x in sources for x in HELD):
        need(all(x in sources for x in HELD))
        for task,key,positives in (("act","a_test",910),("ias","i_test",338)):
            labels = judgments(sources["l"+key],original[key],task=="ias")
            need(sum(labels.values())==positives)
            held[task] = group_scores(test[task],labels)
    return flow,observed,held
