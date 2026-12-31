"""Build anonymous word measurements. Label construction is restricted by role."""
from collections import Counter
import sys

import abstract_metadata as m
from journal_groups import HOLD, ROLES, TRAIN
from literature_http import HERE, document, home, need, pack, put, read, sha
import prior_articles as old
import sample_articles as sample

SIDES = ("support", "target")
PARTS = ("teaching", *SIDES)
METHODS = ("EDITS.md", "projection.py", "test_projection.py", "read_positions.py", "test_read_positions.py")
LOCK = HERE / "positions.lock"
STATUS = HERE / "positions.json"


def omitted():
    plan = read(HERE / "EDITS.md").decode("utf-8")
    need(plan.count("```text\n") == 1)
    line = plan.split("```text\n")[1].split("\n```")[0]
    words = line.split()
    need(line == " ".join(words) and len(set(words)) == len(words) > 100)
    need(all(w.islower() and w.isascii() and w.isalpha() for w in words))
    return frozenset(words)


def positions(row, entry):
    number = row["number"]
    need(row["key"] == m.order("article", number) and row["reason"] == "eligible")
    citation = entry.find("MedlineCitation")
    need(m.content(citation.find("PMID")) == number)
    words = old.pairing.occurrences(m.abstract(citation.find("Article")))
    need(sha(pack(words)) == row["words"])
    selected = m.pick(number, words)
    need(len(selected) == 80 and len(set(selected)) == 80)
    return words, selected


def outcomes(role, entry, words, selected, skip):
    need(role in ROLES)
    citation = entry.find("MedlineCitation")
    if role == "title":
        lines = [m.content(citation.find("Article/ArticleTitle"))]
    else:
        lines = list(m.keywords(citation))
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
        need(row["order"] == m.order("pair", left, right))
        order = (ROLES.index(role), row["order"])
        need(previous is None or previous < order)
        previous = order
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
    for number, year, entry in articles:
        key = m.order("article", number)
        if key not in uses:
            continue
        part, role, n, side = uses[key]
        if part not in out:
            continue
        row = rows[key]
        need(key not in done and row["year"] == year and row["number"] == number)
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


def spec(key):
    from decision_trace import p
    need(document(sample.TABLE, key)["sample"]["capacity"] is True)
    earlier = ("pairing.py", "word_shape.py", "decision_trace.py", "shortlists.py", "wave_summary.py")
    return pack(dict(sample=key, code={k: sha(read(HERE / k)) for k in METHODS},
                     earlier={k: sha(read(old.PREVIOUS / k)) for k in earlier},
                     policy=[sha(read(HERE.parents[2] / "src" / "agent" / "scientist" / "evidence_lab" / name))
                             for name in ("audit_policy.py", "review_authority.py")],
                     features=p.FEATURE, original=p.INITIAL.export(), excluded=sorted(omitted())))


def private(part):
    need(part in (*PARTS, "groups"))
    return home() / ("vectors_" + part + ".json")


def run(args):
    need(len(args) == 2 and args[0] in ("--plan", "--record", "--check"))
    op, key = args
    paths = [private(k) for k in (*PARTS, "groups")] + [STATUS]
    if op != "--check":
        need(not any(k.exists() for k in paths))
    if op == "--plan":
        print("positions lock", put(LOCK, spec(key)))
        return
    sample_key = document(LOCK, key)["sample"]
    need(read(LOCK) == spec(sample_key))
    case, archive = allocation(sample_key)
    data = build(case, sample.verified_articles(archive))
    new = op == "--record"
    pins = {k: put(private(k), pack(v), new) for k, v in data.items()}
    count = {k: sum(len(u) for u in data[k].values()) for k in PARTS}
    need(count["support"] == count["target"] == len(data["groups"]) - sum(TRAIN.values()))
    need(count["teaching"] == 2 * sum(TRAIN.values()))
    status = dict(lock=key, data=pins, rows=count, pairs=len(data["groups"]))
    print("anonymous input", count, put(STATUS, pack(status), new))


if __name__ == "__main__":
    run(sys.argv[1:])
