"""One-way training-split projection. Never emit texts, predictions or examples."""
from collections import Counter
from itertools import combinations, permutations
from fractions import Fraction

from urllib.request import HTTPRedirectHandler, Request, build_opener
from zipfile import ZipFile
import hashlib
import io
import json
import math
import re

from agent.scientist.evidence_lab.review_adaptation import Packet, Window

URL = "https://raw.githubusercontent.com/ncbi-nlp/BC6PM/master/PMtask_json.zip"
ZIP = "a5e23a65882c44dc422cb62ac6afd0bba0f9fa1144ea6f828233d72c5f0d31bc"
TRAIN = "PMtask_Triage_TrainingSet.json"
PAIRS = tuple(combinations(range(4), 2))


def require(ok):
    if not ok:
        raise ValueError("Check failed")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError("Unexpected redirect")


def fetch():
    with build_opener(NoRedirect()).open(Request(URL), timeout=45) as r:
        require(r.status == 200 and r.url == URL)
        payload = r.read(3718184)
    require(digest(payload) == ZIP)
    with ZipFile(io.BytesIO(payload)) as z:
        require(z.namelist().count(TRAIN) == 1)
        require(z.getinfo(TRAIN).file_size == 8270211)
        docs = json.loads(z.read(TRAIN))["documents"]
    require(len(docs) == 4082)
    return docs


def prepare(docs):
    # Removing any vertex with a repeated key removes all vertices in any
    # component with more than one member, even through incomplete records.
    keys, entries = Counter(), []
    for row in docs:
        label_key = row["id"]
        require(type(label_key) is str and label_key.isdigit())
        words = {"title": [], "abstract": []}
        for p in row["passages"]:
            section = p["infons"]["type"].casefold()
            require(section in words and isinstance(p["text"], str))
            words[section].extend(re.findall(r"[^\W_]+", p["text"].casefold()))
        t, a = tuple(words["title"]), tuple(words["abstract"])
        sig = [(0, label_key)] + [(j, s) for j, s in enumerate([t, a], 1) if s]
        keys.update(sig)
        rank = digest(("vf/triage/v1/" + label_key).encode())
        entries.append((rank, sig, t, a, row))
    clean = [(rank, set(t), set(a), row) for rank, sig, t, a, row in entries
             if t and a and all(keys[s] == 1 for s in sig)]
    clean.sort(key=lambda x: x[0])
    require(len({x[0] for x in clean}) == len(clean))
    return clean


def selected(entry):
    _, title, abstract, row = entry
    value = row["infons"]["relevant"].casefold()
    require(value in {"yes", "no"})
    return (title, abstract, title | abstract), int(value == "yes")


def nb(examples):
    count = [Counter(), Counter()]
    n = [0, 0]
    for tokens, y in examples:
        count[y].update(tokens)
        n[y] += 1
    require(min(n) > 0)
    vocab = set(count[0]) | set(count[1])
    normal = [sum(c.values()) + len(vocab) for c in count]
    bias = math.log(n[1] / n[0])
    weights = {k: math.log((count[1][k] + 1) * normal[0] /
                           ((count[0][k] + 1) * normal[1])) for k in vocab}

    def classify(tokens):
        return int(bias + math.fsum(weights.get(w, 0) for w in sorted(tokens)) > 0)

    return classify


def centroid(examples):
    count = [Counter(), Counter()]
    for tokens, y in examples:
        weight = 1 / math.sqrt(len(tokens))
        for w in tokens:
            count[y][w] += weight
    norm = [math.sqrt(math.fsum(x*x for x in c.values())) for c in count]
    require(min(norm) > 0)

    def classify(tokens):
        # Norm of the query is common to both classes and need not be divided.
        score = [math.fsum(c[w] for w in sorted(tokens)) / n for c, n in zip(count, norm)]
        return int(score[1] > score[0])

    return classify


ORDERED = tuple(permutations(range(4), 2))
LAYOUTS = ("hash", "key", "discordance")


def classify(docs):
    clean = prepare(docs)
    require(len(clean) == 4080)
    train = [selected(x) for x in clean[:1200]]
    pilot = [selected(x) for x in clean[1200:2480]]
    require(sum(y for _, y in train) == 501 and sum(y for _, y in pilot) == 525)
    models = [(j, nb([(x[j], y) for x, y in train])) for j in range(3)]
    models.append((2, centroid([(x[2], y) for x, y in train])))
    records = [(int(raw["id"]), tuple(m(t[j]) for j, m in models), label)
               for (_, _, _, raw), (t, label) in zip(clean[1200:2480], pilot, strict=True)]
    require(len({r[0] for r in records}) == 1280)
    return records


def contrast(rows, a, b):
    require(len(rows) == 5)
    gain = sum((v[b] == y) - (v[a] == y) for _, v, y in rows)
    return Window(gain, sum(v[a] != v[b] for _, v, _ in rows), sum(v[b]-v[a] for _, v, _ in rows))


def layout(records, mode, reverse):
    require(len(records) == 1280 and mode in LAYOUTS and type(reverse) is bool)
    seen = set()
    packets = []
    for pid in range(8):
        subset = records[160*pid:160*(pid+1)]
        keys = {k for k, _, _ in subset}
        require(len(keys) == 160 and not keys.intersection(seen))
        seen.update(keys)
        if mode == "key":
            subset = sorted(subset, key=lambda r: r[0])
        if mode == "discordance":
            subset = sorted(subset, key=lambda r: sum(r[1][a] != r[1][b] for a,b in PAIRS))
        bank = {p: [] for p in ORDERED}
        for start in range(0, 160, 20):
            for j, (a,b) in enumerate(PAIRS):
                if (start//20+j+int(reverse)) % 2:
                    a,b = b,a
                bank[a,b].append(tuple(contrast(subset[pos:pos+5], a,b)
                                       for pos in range(start,start+20,5)))
        packets.append(Packet(pid, tuple(tuple(bank[p]) for p in ORDERED), 5))
    return tuple(packets)


def previous(packets):
    """Replay the original SHA order, as an integration check only."""
    strict = permissive = identity = corrected = disagreements = 0
    sham = Fraction()
    for cols in zip(*(p.strata for p in packets), strict=True):
        train, test = (tuple(tuple(w.gain for w in row) for panel in subset for row in panel)
                       for subset in (cols[:4], cols[4:]))
        require(len(train) == len(test) == 16)
        disagreements += sum(w.disagreements for panel in cols[4:] for row in panel for w in row)
        fixed = max(range(4), key=lambda k: sum(sum(h[1:1+k]) for h in train))
        votes = Counter()
        for h in train:
            for j in range(3):
                s = sum(h[:j+1])
                value = h[j+1]
                for pos in range(j+1,3):
                    if sum(h[:pos+1]) <= 0:
                        break
                    value += h[pos+1]
                votes[j,(s>0)-(s<0)] += value
        stops = []
        for h in test:
            used = next((j for j in range(3) if sum(h[:j+1]) <= 0),3)
            stops.append(used)
            strict += sum(h[1:1+used])
            other = next((j for j in range(3) if sum(h[:j+1]) < 0),3)
            permissive += sum(h[1:1+other])
            identity += sum(h[1:1+fixed])
            changed = False
            for j in range(3):
                s = sum(h[:j+1])
                adv = s > 0
                v = votes[j,(s>0)-(s<0)]
                if not changed and v and (v>0) != adv:
                    adv = not adv
                    changed = True
                if not adv:
                    break
                corrected += h[j+1]
        sham += Fraction(sum(sum(row[1:1+k]) for k in stops for row in test),16)
    return disagreements, strict, permissive, identity, corrected, sham


def verified(docs):
    records = classify(docs)
    require(previous(layout(records,"hash",False)) == (871,1,4,20,2,Fraction(-31,16)))
    return records
