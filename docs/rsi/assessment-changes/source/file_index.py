"""Index the immutable git path snapshot. No generation of work identifiers."""
from collections import defaultdict
from dataclasses import dataclass
import hashlib
import re

HEAD = "3047fb5c159447c04242a5675d74024d6fa4678a"
TREE = "1e9d78aca38585009fd1e65849b9586c767495e4f5a3e2f9d9892b2043e154c2"
NAME = re.compile(r"(?:(articles)/elife-|preprints/elife-preprint-)([0-9]+)-v([1-9][0-9]*)\.xml")


def sha(b):
    return hashlib.sha256(b).hexdigest()


@dataclass(frozen=True)
class Document:
    ms: int
    version: int
    path: str
    blob: str


def index(tree):
    seen = set()
    pre = defaultdict(dict)
    final = defaultdict(dict)
    xml = []
    for line in tree.decode("ascii").splitlines():
        if not line.endswith(".xml"):
            continue
        header, path = line.split("\t", 1)
        kind, tag, blob = header.split()
        assert kind == "100644" and tag == "blob" and re.fullmatch("[0-9a-f]{40}", blob)
        matched = NAME.fullmatch(path)
        assert matched and path not in seen
        seen.add(path)
        is_final, original, ver = matched.groups()
        n, v = int(original), int(ver)
        files = final if is_final else pre
        assert v not in files[n]
        files[n][v] = Document(n,v,path,blob)
        xml.append(path)
    assert sha("".join(p + "\n" for p in sorted(xml)).encode("ascii")) == TREE
    assert len(xml) == 41951 and len(pre) == 4982 and len(final) == 19811
    assert len(set(pre) & set(final)) == 3714
    assert all(set(group) == set(range(1, len(group)+1)) for group in pre.values())
    both = sorted(k for k, group in pre.items() if 1 in group and 2 in group)
    assert len(both) == 3898 and len(set(both).intersection(final)) == 3589
    return pre, both


def order(v):
    return sha(f"vf2-evidence-format-32a/{v}".encode("ascii")),v


def schema_keys(items):
    n = len(items)
    assert n >= 12 and items == sorted(set(items))
    out = [v for j in range(4) for v in sorted(items[j*n//4:(j+1)*n//4], key=order)[:3]]
    assert len(set(out)) == 12
    return out


def select(tree, group):
    pre, ids = index(tree)
    dev = frozenset(schema_keys(ids))
    if group == "development":
        use = sorted(dev)
    elif group == "first":
        return [pre[i][1] for i in ids if i not in dev]
    elif group == "second":
        return [pre[i][2] for i in ids if i not in dev]
    else:
        raise ValueError("unrecognized intake")
    return [pre[i][v] for i in use for v in (1,2)]
