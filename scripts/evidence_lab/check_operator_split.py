"""Independent split audit from the complete eligible PMID-to-source projection."""
from hashlib import sha256
import json
import re


SOURCES = ("MOUSE", "HUMAN", "YEAST", "ARATH", "DROME", "CAEEL")
CODES = ("EXP", "IDA", "IPI", "IMP", "IGI")
SIZE = 150
MIN_GROUPS = 300


def _check(ok, reason):
    if not ok:
        raise ValueError(reason)


def _hash(obj):
    try:
        text = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
        return sha256((text+"\n").encode("utf8")).hexdigest()
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("Invalid metadata encoding") from exc


def verify(metadata, training, groups, titles, labels, source_of):
    """Reconstruct the source-specific partition including unused trailing records.

    source_of must be derived from the original exclusive reference sets. The
    supplied inventory is the one immediately before attaching this audit.
    Hashes cover compact sorted UTF-8 JSON including a terminating LF.
    """
    _check(all(isinstance(x, dict) for x in (metadata, titles, labels, source_of))
           and titles.keys() == labels.keys() == source_of.keys(), "Different source projections")
    _check(type(training) is list and type(groups) is list and len(groups) >= MIN_GROUPS
           and all(type(g) is list and len(g) == SIZE for g in groups), "Incomplete split")
    by_source = {s: [] for s in SOURCES}
    seen = set()
    for pid, source in source_of.items():
        _check(type(pid) is str and re.fullmatch("[1-9][0-9]{0,8}", pid)
               and type(source) is str and source in SOURCES, "Invalid source or PMID")
        title = titles[pid]
        _check(type(title) is str and title == title.casefold()
               and re.fullmatch(r"[^\W_]+(?: [^\W_]+)*", title) and title not in seen,
               "Empty, noncanonical or duplicate normalized title")
        seen.add(title)
        _check(isinstance(labels[pid], (set, frozenset)) and labels[pid].issubset(CODES),
               "Invalid evidence-code set")
        order = sha256(("vf-biblio-v1|"+source+"|"+pid).encode("ascii")).hexdigest()
        by_source[source].append((order, pid))

    summary, omitted, group_sources = {}, {}, []
    train_cursor = group_cursor = 0
    for source, keyed in by_source.items():
        ids = [p for _, p in sorted(keyed)]
        count = len(ids)
        split = (3*count)//20
        end = count-(count-split) % SIZE
        n = (end-split)//SIZE
        _check(split > 0 and n > 0, "Insufficient publications in a source")
        _check(training[train_cursor:train_cursor+split] == ids[:split], "Training order changed")
        train_cursor += split
        # Inspect the submitted groups in sequence rather than constructing
        # their labels or order from the metadata being checked.
        for offset in range(n):
            first = split+offset*SIZE
            _check(group_cursor < len(groups) and groups[group_cursor] == ids[first:first+SIZE],
                   "Unexpected evaluation membership or order")
            group_sources.append(source)
            group_cursor += 1
        omitted[source] = ids[end:]
        summary[source] = dict(eligible=count, training=split, groups=n,
                               remainder=count-end, assignment_sha256=_hash(ids))
    _check(len(training) == train_cursor and len(groups) == group_cursor, "Extra submitted records")
    remainder = sum(len(row) for row in omitted.values())
    _check(len(titles) == train_cursor+group_cursor*SIZE+remainder, "Unaccounted records")
    expected = dict(eligible=len(source_of), training=train_cursor, groups=group_cursor,
                    codes=list(CODES), group_size=SIZE, pool_size=25, group_sources=group_sources,
                    sources=summary, train_sha256=_hash(training), groups_sha256=_hash(groups),
                    titles_sha256=_hash(titles),
                    labels_sha256=_hash({pid: sorted(tags) for pid, tags in labels.items()}))
    _check(set(metadata) == set(expected), "Missing or extra metadata")
    for field, value in expected.items():
        _check(metadata[field] == value and _hash(metadata[field]) == _hash(value),
               "Incorrect partition field "+field)
    return dict(eligible=len(source_of), training=train_cursor, groups=group_cursor,
                evaluated=group_cursor*SIZE, remainder=remainder, verified_sources=len(summary),
                verified_fields=len(expected), source_of_sha256=_hash(source_of),
                remainder_sha256=_hash(omitted), metadata_sha256=_hash(expected))
