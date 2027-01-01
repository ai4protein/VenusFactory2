"""Second projection. Stream selected XML elements using ElementTree; never return labels."""
from collections import Counter, defaultdict, deque
from datetime import date
from hashlib import sha256
import io
from itertools import groupby
import re
import unicodedata
from xml.etree import ElementTree as ET

from paired_fields import Projection


def word_set(text):
    text = unicodedata.normalize("NFKC", text).casefold()
    return ["".join(part) for yes, part in groupby(text, key=str.isalnum) if yes]


def aliases(title, dois):
    def d(x):
        return sha256(x.encode()).hexdigest()
    normal = " ".join(word_set(title))
    ascii_title = " ".join(filter(None, re.split("[^a-z0-9]+",title.lower())))
    title_tags = {"t" + d(normal), "r" + d("title/" + normal)} if normal else set()
    if ascii_title:
        title_tags.add("a" + d(ascii_title))
    id_tags = {prefix + d(base + ident) for ident in dois
               for prefix,base in (("d",""),("r","doi/"))}
    return frozenset(title_tags), frozenset(id_tags)


def once(values):
    return values[0] if len(values) == 1 else None


def day(values):
    s = once(values)
    if s and re.fullmatch("[0-9]{4}-[0-9]{2}-[0-9]{2}",s):
        try:
            return date(*map(int,s.split("-")))
        except ValueError:
            pass
    return None


def strength(editors, groups):
    if editors == 0:
        return "no_editor"
    if editors > 1:
        return "many_editors"
    if len(groups) > 1:
        return "many_groups"
    if not groups or not groups[0]:
        return "absent"
    if len(groups[0]) > 1:
        return "many_terms"
    allowed = "exceptional compelling convincing solid incomplete inadequate".split()
    return "unique" if groups[0][0].strip().lower() in allowed else "outside_vocabulary"


def text(node, separation=False):
    output = [node.text or ""]
    for child in node:
        sep = " " if separation and child.tag in (
            "title","label","caption","break","br","sec","p","li","list-item"
        ) else ""
        output.extend([sep,text(child,separation),sep,child.tail or ""])
    return "".join(output)


def read(blob, doc):
    if len(blob) > 16777216 or b"<!ENTITY" in blob or b"\x00" in blob:
        raise ValueError("unsupported source")
    path = []
    meta = ["article","front","article-meta"]
    sub = ["article","sub-article"]
    ids = defaultdict(list)
    dates = defaultdict(list)
    titles, abstracts, permissions, groups = [], [], [], []
    report = False
    n = 0
    article = False
    # Retain a subtree only until its relevant metadata is processed.
    with io.BytesIO(blob) as stream:
        for state, el in ET.iterparse(stream, events=("start","end")):
            if state == "start":
                if len(path) > 160:
                    raise ValueError("XML too deeply nested")
                path.append(el.tag)
                if path == ["article"]:
                    article = el.get("article-type") == "research-article"
                elif path == sub:
                    report = el.get("article-type") == "editor-report"
                    n += int(report)
                continue
            keep = False
            if path[:3] == meta:
                rest = "/".join(path[3:])
                if rest == "article-id":
                    key = el.get("pub-id-type")
                    if key == "doi" and el.get("specific-use") == "version":
                        key = "version"
                    ids[key].append(text(el).strip().lower())
                elif rest == "title-group/article-title":
                    titles.append(text(el,True).strip())
                elif rest == "abstract" and not el.get("abstract-type"):
                    abstracts.append(text(el,True).strip())
                elif rest == "permissions/license":
                    permissions.append(el.get("{http://www.w3.org/1999/xlink}href", ""))
                elif rest == "pub-date":
                    dates[el.get("date-type")].append(el.get("iso-8601-date"))
                elif rest == "pub-history/event/date" and el.get("date-type") == "reviewed-preprint":
                    dates["previous"].append(el.get("iso-8601-date"))
                keep = (rest.startswith(("article-id/","abstract/","title-group/article-title/")))
            elif report and path[:4] == sub + ["front-stub","kwd-group"]:
                if len(path) == 4 and el.get("kwd-group-type") == "evidence-strength":
                    groups.append([text(v) for v in el.findall("kwd")])
                keep = len(path)>4
            if path == sub:
                report = False
            path.pop()
            if not keep:
                el.clear()
    title = once(titles) or ""
    abstract = once(abstracts) or ""
    base = "10.7554/elife." + str(doc.ms)
    full = ".".join([base,str(doc.version)])
    valid = (once(ids["publisher-id"]) == str(doc.ms) and
             once(ids["doi"]) == base and once(ids["version"]) == full)
    permit = once(permissions) or ""
    eligible = bool(re.fullmatch(r"https?://creativecommons[.]org/(licenses/by/\d+[.]\d+|publicdomain/zero/1[.]0)/?",permit))
    t0 = day(dates["original-publication"])
    t1 = day(dates["update"])
    ref = day(dates["previous"])
    good_dates = bool(t0 and ((not dates["update"]) if doc.version==1 else ref==t0 and t1 and t0<t1))
    kind = strength(n,groups)
    checks = article,valid,eligible,bool(title and abstract),good_dates,n==1,kind=="unique"
    index, identifiers = aliases(title, [base,full] if valid else [])
    def match(seq):
        return any(x in ("protein","proteins") for s in seq for x in word_set(s))
    return Projection(checks,kind,match(titles),match(abstracts),index,identifiers,t0,t1,ref)


def populations(keys):
    """Group items on a shared alias by a traversal of the alias incidence graph."""
    links = defaultdict(set)
    for ms, tags in keys.items():
        for alias in tags:
            links[alias].add(ms)
    unknown = set(keys)
    groups = []
    while unknown:
        start = unknown.pop()
        pending = deque([start])
        ids = {start}
        while pending:
            for alias in keys[pending.popleft()]:
                for other in links.pop(alias, ()):
                    if other in unknown:
                        unknown.remove(other)
                        ids.add(other)
                        pending.append(other)
        groups.append(tuple(sorted(ids)))
    return sorted(groups)


def certify(one, two, selection, report, passed):
    """Recount ordered filters directly from the second reading."""
    data = sorted(set(selection) & set(two))
    assert len(data) == report["both"]
    assert report["initial"] - len(data) == report["missing"]
    previous = set(data)
    for j, item in enumerate(report["checks"]):
        def good(i):
            f,s = one[i],two[i]
            ok = f.checks[j] and s.checks[j]
            return ok and (j!=4 or f.first==s.first)
        ok = set(filter(good,data))
        current = previous.intersection(ok)
        assert len(data)-len(ok) == item["any"]
        assert len(previous)-len(current) == item["lost"]
        assert len(current)==item["left"]
        previous = current
    assert previous==passed and len(previous)==report["eligible"]
    for records, bucket in ((one,report["first"]),(two,report["second"])):
        assert len(data) == bucket["n"]
        assert sum(records[i].title_topic for i in data) == bucket["title"]
        assert sum(records[i].title_topic or records[i].abstract_topic for i in data) == bucket["broad"]
        assert dict(Counter(records[i].category for i in data)) == bucket["strength"]
        assert sum(all(records[i].checks) for i in data)==bucket["usable"]
        names = "article identity license text date editor strength".split()
        assert bucket["failures"] == {name:sum(not records[i].checks[j] for i in data) for j,name in enumerate(names)}
