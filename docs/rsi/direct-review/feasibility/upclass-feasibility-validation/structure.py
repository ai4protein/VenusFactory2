"""Sanitized shape summary of non-executable label tables. No file extraction."""
from collections import Counter
from io import BytesIO
from pathlib import PurePosixPath
import re
import tarfile
from source import load,check

MAX_RAW = 600_000_000
KNOWN = set("upclass train training test testing dev valid validation labels label pmid pmids fold split gold classes class categories category topic topics csv tsv txt json jsonl table records all corpus papers annotations data references .".split())


def general(name):
    if name.lower() in KNOWN:
        return name.lower()
    if name.isascii() and name.isdecimal() and len(name)<3:
        return name
    return "x"


def tables():
    data = load()
    seen = set()
    total = 0
    with tarfile.open(mode="r|gz",fileobj=BytesIO(data)) as container:
        for obj in container:
            path = PurePosixPath(obj.name)
            check(not path.is_absolute() and ".." not in path.parts and not obj.issym() and not obj.islnk()
                  and not any(c in obj.name for c in "\\:\x00"), "Invalid member path")
            if obj.isdir():
                continue
            check(obj.isfile() and obj.name not in seen and not obj.sparse and obj.size>=0, "Unexpected member")
            total += obj.size
            seen.add(obj.name)
            check(total<=MAX_RAW and len(seen)<=500000,"Uncompressed limit")
            handle = container.extractfile(obj)
            check(handle is not None,"No label stream")
            with handle:
                yield obj,handle


def fields(raw):
    if not raw.isascii():
        return "non-ASCII"
    tokens = re.findall(rb"[a-zA-Z]+|[0-9]+|[^a-zA-Z0-9]",raw[:150])
    return "".join((str(len(t))+"d" if t.isdigit() else general(t.decode()) if t.isalpha()
                   else t.decode() if t in b";=/:|_ -,\t[]{}." else "?") for t in tokens)[:130]


def describe():
    groups = Counter()
    reports = {}
    for obj,handle in tables():
        shape = "/".join("-".join(general(k) for k in re.findall(r"[A-Za-z]+|\d+",part))
                         for part in PurePosixPath(obj.name).parts)
        groups[shape] += 1
        if shape in reports or len(reports)>=16:
            continue
        sample = handle.read(10000)
        if not sample.isascii() or b"\0" in sample:
            reports[shape] = dict(size=obj.size,binary_or_non_ascii=True)
            continue
        rows = sample.splitlines()
        reports[shape] = dict(size=obj.size,fields=[fields(line) for line in rows[:2]],
                              lengths=dict(Counter(map(len,rows)).most_common(3)))
    print("Member classes",len(groups),"files",sum(groups.values()))
    print(groups.most_common(15))
    print(reports)


if __name__=="__main__":
    describe()
