"""Project 80 numerical positions and unlock references only for the requested role."""
from collections import Counter
import sys

from archive_client import HERE, document, home, need, order, pack, put, read, sha
import study_sample as sample
from split_journals import HOLD, ROLES, TRAIN
from prior_pool import previous, EARLIER
import fetch_metadata as source
import metadata_fields as fields
import text_fields as text
import projection as precedent

old = previous.prior
SIDES = ("support", "target")
PARTS = ("teaching", *SIDES)
METHODS = ("MEASUREMENT.md", "position_view.py", "matrix_review.py", "test_position_view.py")
LOCK = HERE / "positions.lock"
STATUS = HERE / "positions.json"


def omitted():
    return precedent.omitted() | frozenset(("protein", "proteins"))


def positions(row, entry):
    number = row["number"]
    need(row["key"] == order("article", number) and row["reason"] == "eligible")
    need(entry["id"] == entry["pmid"] == number and entry["source"] == "MED")
    words = old.pairing.occurrences(text.abstract(entry))
    need(sha(pack(words)) == row["words"])
    unique = old.pairing.distinct(words)
    selected = sorted(unique, key=lambda j: order("positions", number, j))[:80]
    need(len(selected) == 80 and len(set(selected)) == 80 and row["distinct"] == len(unique))
    return words, selected


def outcomes(role, entry, words, selected, skip):
    need(role in ROLES)
    lines = [text.clean(entry.get("title"))] if role == "title" else fields.keywords(entry)
    need(lines and all(lines))
    normalize = old.pairing.spelling
    ref = {normalize(z[3]) for z in old.pairing.occurrences(lines)} - skip
    return [int(normalize(words[j][3]) in ref) for j in selected]


def assign(roster):
    """A distinct entry for every side. No source or author identifiers in meta."""
    groups, uses, meta, seen = {}, {}, [], {}
    counts = Counter()
    previous = None
    for n, row in enumerate(roster):
        group, role = row["group"], row["role"]
        need(role in ROLES and seen.setdefault(group, role) == role)
        need(type(row["omit"]) is bool and (not row["omit"] or role in HOLD))
        left, right = (row[k] for k in SIDES)
        need(row["order"] == order("pair", left, right))
        address = (ROLES.index(role), row["order"])
        need(previous is None or previous < address)
        previous = address
        counts[role] += 1
        meta.append([role, groups.setdefault(group, len(groups)), row["omit"]])
        for side in SIDES:
            code = row[side]
            need(code not in uses)
            uses[code] = ("teaching" if role in TRAIN else side, role, str(n), side)
    need(all(counts[role] == k for role, k in TRAIN.items()))
    need(all(counts[role] >= 48 for role in HOLD))
    need(len(uses) == 2 * len(roster))
    return uses, meta


def allocation(key):
    status = document(sample.TABLE, key)
    need(status["sample"]["capacity"] is True and status["sample"]["unmet"] == [])
    task = document(sample.LOCK, status["plan"])
    need(read(sample.LOCK) == sample.specification(task["complete"]))
    case = document(home() / "allocation.json", status["private"])
    roster, batch = sample.groups.allocate(case["records"], sample.old())
    need(pack(roster) == pack(case["roster"]) and pack(batch) == pack(status["sample"]))
    return case, task["complete"]


def build(case, articles, labels=None):
    """For a label projection avoid computing even a reference set outside the requested role."""
    need(labels is None or labels in PARTS)
    uses, meta = assign(case["roster"])
    rows = {r["key"]: r for r in case["records"] if r["key"] in uses}
    need(rows.keys() == uses.keys())
    skip = omitted() if labels is not None else None
    out = {part: {} for part in PARTS} if labels is None else {labels: {}}
    done = set()
    for number, day, entry in articles:
        key = order("article", number)
        if key not in uses:
            continue
        part, role, n, side = uses[key]
        if part not in out:
            continue
        row = rows[key]
        need(key not in done and row["day"] == day and row["number"] == number)
        words, selected = positions(row, entry)
        if labels is None:
            values = old.word_shape.project(words, selected)
        else:
            values = outcomes(role, entry, words, selected, skip)
        dst = out[part].setdefault(n, {})
        need(side not in dst and len(values) == 80)
        dst[side] = values
        done.add(key)
    need(done == {k for k, v in uses.items() if v[0] in out})
    if labels is None:
        out["groups"] = meta
        return out
    return out[labels]


def spec(key, audit):
    from decision_trace import p
    need(document(sample.TABLE, key)["sample"]["capacity"] is True)
    earlier = ("pairing.py", "word_shape.py", "decision_trace.py", "shortlists.py", "wave_summary.py")
    verified = document(HERE / "allocation.lock", audit)
    need(verified["sample"] == key and not verified["unmatched"])
    shared = ("EDITS.md", "read_positions.py", "projection.py")
    return pack(dict(sample=key, audit=audit, reference={k: sha(read(EARLIER / k)) for k in shared},
                     code={k: sha(read(HERE / k)) for k in METHODS},
                     earlier={k: sha(read(old.PREVIOUS / k)) for k in earlier},
                     policy=[sha(read(HERE.parents[2] / "src" / "agent" / "scientist" / "evidence_lab" / name))
                             for name in ("audit_policy.py", "review_authority.py")],
                     features=p.FEATURE, original=p.INITIAL.export(), excluded=sorted(omitted())))


def private(part):
    need(part in (*PARTS, "groups"))
    return home() / ("vectors_" + part + ".json")


def run(args):
    need(args and args[0] in ("--plan", "--record", "--check"))
    need(len(args) == (3 if args[0] == "--plan" else 2))
    op, key = args[:2]
    paths = [private(k) for k in (*PARTS, "groups")] + [STATUS]
    if op != "--check":
        need(not any(k.exists() for k in paths))
    if op == "--plan":
        print("positions lock", put(LOCK, spec(key, args[2])))
        return
    context = document(LOCK, key)
    sample_key = context["sample"]
    need(read(LOCK) == spec(sample_key, context["audit"]))
    case, archive = allocation(sample_key)
    data = build(case, source.verified(archive))
    new = op == "--record"
    pins = {k: put(private(k), pack(v), new) for k, v in data.items()}
    count = {k: sum(len(u) for u in data[k].values()) for k in PARTS}
    need(count["support"] == count["target"] == len(data["groups"]) - sum(TRAIN.values()))
    need(count["teaching"] == 2 * sum(TRAIN.values()))
    status = dict(lock=key, data=pins, rows=count, pairs=len(data["groups"]))
    print("anonymous input", count, put(STATUS, pack(status), new))


if __name__ == "__main__":
    run(sys.argv[1:])
