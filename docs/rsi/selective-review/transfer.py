"""Prepare anonymous paired reading panels after the external evaluation lock.

Only the two triage members are used. No screening policy is loaded here.
The target panel belongs to the scorer, never to a policy or its support.
"""

from collections import Counter
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile


sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "reading-edits"))
try:
    from inventory import PRIOR, PIN, article_id, audit, digest, get, normalize, save
    from projection import fit, rank, views
finally:
    sys.path.pop(0)


_FILES = {"training": ("PMtask_Triage_TrainingSet.json", 4082),
          "test": ("PMtask_Triage_TestSet.json", 1427)}
_FIT = 1024
_EPISODES = 32
_WIDTH = {"support": 10, "target": 4}
_PREFIX = "vf-transfer-2/"


def _text(doc):
    try:
        number = article_id(doc.get("id"))
    except ValueError:
        number = ""
    fields = {"title": [], "abstract": []}
    passages = doc.get("passages")
    if type(passages) is list:
        for part in passages:
            info = part.get("infons") if type(part) is dict else None
            kind = info.get("type") if type(info) is dict else None
            if type(kind) is str and kind.casefold() in fields:
                text = part.get("text")
                if type(text) is str:
                    fields[kind.casefold()].append(text)
    return number, " ".join(fields["title"]), " ".join(fields["abstract"])


def _read(archive):
    if type(archive) is not bytes or digest(archive) != PIN:
        raise ValueError("Unknown source version")
    groups, members = {}, {}
    with ZipFile(BytesIO(archive)) as source:
        for split, (name, size) in _FILES.items():
            raw = source.read(name)
            parsed = json.loads(raw)
            docs = parsed.get("documents") if type(parsed) is dict else parsed
            if type(docs) is not list or len(docs) != size or any(type(d) is not dict for d in docs):
                raise ValueError("Unexpected triage partition")
            members[split] = dict(member=name, sha256=digest(raw))
            groups[split] = docs
    return groups, members


def _partition(groups):
    # Count every nonempty key even if another field prevents inclusion.
    counts = [Counter() for _ in range(3)]
    entries = {}
    for split, docs in groups.items():
        entries[split] = []
        for pos, doc in enumerate(docs):
            number, title, body = _text(doc)
            keys = number, normalize(title), normalize(body)
            for counter, key in zip(counts, keys, strict=True):
                if key:
                    counter[key] += 1
            entries[split].append((keys, pos, title, body))

    clean, removed = {}, {}
    for split, rows in entries.items():
        keep = []
        drop = dict(missing=0, duplicate_id=0, duplicate_title=0, duplicate_body=0,
                    missing_label=0)
        for keys, pos, title, body in rows:
            if not all(keys):
                drop["missing"] += 1
            elif counts[0][keys[0]] > 1:
                drop["duplicate_id"] += 1
            elif counts[1][keys[1]] > 1:
                drop["duplicate_title"] += 1
            elif counts[2][keys[2]] > 1:
                drop["duplicate_body"] += 1
            else:
                info = groups[split][pos].get("infons")
                flag = info.get("relevant") if type(info) is dict else None
                if flag is None or (type(flag) is str and not flag.strip()):
                    drop["missing_label"] += 1
                    continue
                if type(flag) is not str or flag.casefold() not in ("yes", "no"):
                    raise ValueError("Unexpected triage label")
                order = digest((_PREFIX + keys[0]).encode("ascii"))
                keep.append((order, pos, title, body, int(flag.casefold() == "yes")))
        if len({row[0] for row in keep}) != len(keep):
            raise ValueError("Nonunique assignment order")
        clean[split] = sorted(keep, key=lambda row: row[0])
        removed[split] = drop
    return clean, removed


def build(archive):
    """Return the rank-only panel with audit flags and an anonymous flow report."""
    groups, members = _read(archive)
    clean, removed = _partition(groups)
    training, test = clean["training"], clean["test"]
    base = training[:_FIT]
    source = {"support": training[_FIT:], "target": test}
    capacity = {key: len(rows) // (8 * _WIDTH[key]) for key, rows in source.items()}
    if min(capacity.values()) < _EPISODES:
        raise ValueError("Insufficient complete transfer episodes")
    score = fit([(views(title, body), bit) for _, _, title, body, bit in base])

    def project(pool):
        matrix = rank([score(views(row[2], row[3])) for row in pool])
        return [r + [item[4]] for r, item in zip(matrix, pool, strict=True)]

    panel, unused = {}, {}
    positives = dict(fit=sum(row[4] for row in base))
    layout = dict(fit=[row[1] for row in base])
    for key, rows in source.items():
        length = 8 * _WIDTH[key]
        used = length * _EPISODES
        unused[key] = len(rows) - used
        positives[key] = sum(row[4] for row in rows[:used])
        layout[key] = [[row[1] for row in rows[start:start + length]]
                       for start in range(0, used, length)]
        panel[key] = [[project(rows[j:j + 8]) for j in range(start, start + length, 8)]
                      for start in range(0, used, length)]
    flow = dict(archive=PIN, files=members, order=_PREFIX,
                documents={k: len(v) for k, v in groups.items()}, removed=removed,
                retained={k: len(v) for k, v in clean.items()}, unused=unused,
                capacity=capacity, episodes=_EPISODES, pools_per_episode=dict(_WIDTH),
                allocated=dict(fit=len(base), **{k: _EPISODES * v * 8 for k, v in _WIDTH.items()}),
                positives=positives,
                grouping=digest(json.dumps(layout, sort_keys=True, separators=(",", ":")).encode("ascii")))
    return panel, flow


def prepare(root):
    """Write a new, single-attempt transfer directory with a final digest lock."""
    root = Path(root)
    root.mkdir()
    events = root / "transfer.jsonl"
    record = audit(events)
    step = "fetch"
    try:
        archive = get("bc6", PRIOR, PIN, record)
        step = "projection"
        panel, flow = build(archive)
        step = "export"
        lock = dict(archive=PIN, panel=save(root / "transfer.json", panel),
                    flow=save(root / "flow.json", flow), events=digest(events.read_bytes()))
        print(save(root / "transfer.lock", lock))
    except Exception as exc:
        record(dict(state="incomplete", step=step, kind=type(exc).__name__))
        raise RuntimeError("Transfer failed at " + step) from None


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: transfer.py NEW_DIRECTORY")
    prepare(sys.argv[1])
