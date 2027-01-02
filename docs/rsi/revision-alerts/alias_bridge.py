"""Exchange only matching keys between independent reader processes.

This module deliberately has no imports from either archive reader. No
similarly named modules from the other reader enter its search path.
"""
import hashlib
import json
import re


def need(condition):
    if not condition:
        raise ValueError("inconsistent identity exchange")


def encode(item):
    return (json.dumps(item, ensure_ascii=True, sort_keys=True,
                       separators=(",", ":"), allow_nan=False)+"\n").encode("ascii")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def indexing(keys):
    need(type(keys) is dict and keys)
    for code, tags in keys.items():
        need(isinstance(code, str) and re.fullmatch("[0-9a-f]{64}", code))
        need(type(tags) is set and tags and all(re.fullmatch("[tdar][0-9a-f]{64}", v) for v in tags))
    return encode({k: sorted(tags) for k, tags in keys.items()})


def decode(raw, pin):
    need(type(raw) is bytes and digest(raw) == pin)
    data = json.loads(raw)
    need(type(data) is dict and all(type(xs) is list for xs in data.values()))
    keys = {k: set(xs) for k, xs in data.items()}
    need(indexing(keys) == raw)
    return keys


def project(keys, inventories):
    """Keep the intersection with each inventory, checking work-level counts independently."""
    current = digest(indexing(keys))
    need(len(inventories) == 23)
    words = set().union(*keys.values())
    selected = {}
    for name, older in inventories.items():
        need(type(name) is str and re.fullmatch("[A-Za-z0-9_. -]{1,80}", name))
        need(type(older) is set)
        selected[name] = sorted(words & older)
    before = set().union(*inventories.values())
    after = set().union(*(set(xs) for xs in selected.values()))
    a = {w for w, tags in keys.items() if not tags.isdisjoint(before)}
    b = {w for w, tags in keys.items() if not tags.isdisjoint(after)}
    need(a == b and after == words & before)
    return encode(dict(current=current, entries=selected, direct=len(a)))


def recover(keys, raw, pin):
    need(digest(raw) == pin)
    data = json.loads(raw)
    need(data["current"] == digest(indexing(keys)))
    tables = {k: set(values) for k, values in data["entries"].items()}
    need(project(keys, tables) == raw)
    return tables, data["direct"]
