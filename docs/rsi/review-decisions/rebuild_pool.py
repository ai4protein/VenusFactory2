"""Rebuild both pre-history screens from the original public ZIP, offline.

Only the licence holder's archive and the two public prior-topic flows are
needed. This verifier uses set intersections rather than disjoint sets.
It never exports an individual citation, label or title.
"""
from collections import Counter, defaultdict
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import unicodedata
import zipfile

HERE = Path(__file__).resolve().parent
ARCHIVE = "1eed13c9a18cbefd36a5ea4ad2d761f4c77a99980a09e007e02a88c7bc09e14d"
TOPICS = "fd7ac79b4b034c91e3d0b3f65a9c0b167e74c4b98cb73ddab7c929dd1c92fa75"
EXPECTED = (93333, 191364, 259460)


def require(ok, error):
    if not ok:
        raise ValueError(error)


def digest(s):
    return hashlib.sha256(s.encode("utf8")).hexdigest()


def load(name):
    return json.loads((HERE/name).read_bytes())


def prior():
    keys = set()
    for source, size in (("external/cohorts", 60), ("calibration/cohort", 31)):
        flow = load("../screening-study/"+source+".json")["flow"]
        codes = {item["topic"].lower() for item in flow}
        require(len(codes) == size, "prior source size")
        keys.update(codes)
    require(len(keys) == 90 and digest("\n".join(sorted(keys))+"\n") == TOPICS,
            "historical review keys")
    return keys


def clean(s):
    s = unicodedata.normalize("NFKC", s).casefold()
    return " ".join(re.sub(r"[\W_]", " ", s).split())


def projection(source):
    columns = load("columns.json")
    csv.field_size_limit(16*1024**2)
    with zipfile.ZipFile(source) as archive:
        require(len(archive.infolist()) == 5, "archive structure")
        for head, member in zip(columns, archive.infolist(), strict=True):
            with archive.open(member) as raw, io.TextIOWrapper(raw, "utf-8-sig", newline="") as fh:
                rows = csv.reader(fh)
                names = next(rows)
                require(names == head["columns"], "header")
                i, j, k, m = [names.index(x) for x in ("Review_URL", "Review_Title", "Title", "label")]
                for row in rows:
                    require(len(row) == len(names), "record width")
                    yield row[i], row[j], row[k], row[m]


def extra(counts):
    require(tuple(sorted(counts.values())) == EXPECTED, "source classification totals")
    visible = dict(included=93333, excluded=191364, additional=259460)
    for x, n in counts.items():
        v = x.casefold().strip()
        require(re.fullmatch(r"[-+]?[0-9]+(?:\.[0-9]+)?", v) or visible.get(v) == n,
                "ambiguous reference type")
    return max(counts, key=counts.get)


def connected(keys, reviews, papers):
    graph = {k:set() for k in keys}
    repeated = set()
    sharing = set()
    for i, a in enumerate(keys):
        for b in keys[:i]:
            overlap = papers[a] & papers[b]
            if overlap:
                sharing.update([a,b])
                repeated.update(overlap)
            if overlap or reviews[a] == reviews[b]:
                graph[a].add(b)
                graph[b].add(a)
    sizes = []
    shared = 0
    upper = 0
    todo = set(keys)
    while todo:
        component = set()
        queue = [todo.pop()]
        while queue:
            item = queue.pop()
            component.add(item)
            other = graph[item] & todo
            queue.extend(other)
            todo.difference_update(other)
        sizes.append(len(component))
        count = len(sharing & component)
        shared += count > 0
        upper += count//2
    return (dict(components=len(sizes), largest=max(sizes,default=0),
                 shared_families=len(sharing), shared_titles=len(repeated)),
            dict(with_shared_papers=shared, maximum_if_split=upper))


def summary(topics, words, selected, questions, papers):
    matching = {k for k in topics if words[k] & selected}
    keys = sorted(k for k in matching if len(papers[k]) >= 10)
    grouped, detail = connected(keys, questions, papers)
    literal = {k for k in matching if words[k] & {"protein","proteins"}}
    return dict(topics=len(matching), literal_topics=len(literal), eligible=len(keys),
                literal_eligible=len(literal.intersection(keys)),
                qualifying_pairs=sum(len(papers[k]) for k in keys),
                pilot_ceiling=len(keys) >= 70, shared_ceiling=grouped["shared_families"] >= 30,
                **grouped), detail

def check_archive(source):
    require(source.stat().st_size == 466689365, "public size")
    with source.open("rb") as f:
        require(hashlib.file_digest(f, "sha256").hexdigest() == ARCHIVE, "public source")
    excluded = extra(Counter(k for _,_,_,k in projection(source)))
    prior_ids = prior()
    vocab = set(next(x for x in (HERE/"CAPACITY.md").read_text().splitlines()
                     if x.startswith("    protein ")).split())
    require(len(vocab) == 28, "vocabulary")
    matched = set()
    reviews = defaultdict(set)
    words = {}
    all_references = defaultdict(set)
    listed = defaultdict(set)
    total = invalid = 0
    for url, q, paper, label in projection(source):
        total += 1
        codes = {s for s in re.split("[^0-9a-z]+", url.lower()) if re.fullmatch("cd[0-9]{6}", s)}
        if len(codes) != 1:
            invalid += 1
            continue
        family = codes.pop()
        if family in prior_ids:
            matched.add(family)
            continue
        name = clean(q)
        reviews[family].add(digest(name) if name else "")
        if family not in words:
            words[family] = set(name.split())
        if not words[family] & vocab:
            continue
        title = clean(paper)
        if len(title.split()) >= 5 and len(title) >= 30:
            h = digest(title)
            all_references[family].add(h)
            if label != excluded:
                listed[family].add(h)
    families = {k for k,v in reviews.items() if len(v)==1 and "" not in v}
    base = dict(rows=total, unknown_address_rows=invalid, matched_prior=len(matched),
                prior_families=len(prior_ids), prior_digest=TOPICS, other_families=len(reviews),
                consistent=len(families))
    for tag, data in (("blind",all_references), ("union",listed)):
        stats, detail = summary(families, words, vocab, reviews, data)
        expected = load(tag+"_counts.json")
        actual = dict(**base, **stats)
        require(all(expected[k] == v for k,v in actual.items()), "mismatched "+tag)
        print(tag, len(actual), "checks", stats["eligible"], "families", stats["components"],
              "components", detail)


if __name__ == "__main__":
    require(len(sys.argv)==2, "supply the original local archive")
    check_archive(Path(sys.argv[1]))
