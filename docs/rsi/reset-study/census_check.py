"""One-pass audit of publication membership using anonymous metadata only."""
from collections import Counter


def verify_population(rows, prior, expected):
    """Reconstruct the eligible sets without trusting the proposed roster.

    Each raw key points to its first article. A collision removes that article
    and prevents the new one from entering. Even an excluded record must
    register all its keys, as a later article may share a different key.
    """
    old_ids, old_titles, old_dois, banned, fitted = prior
    ids, titles, dois = {}, {}, {}
    retained = {}
    observed = set()
    for year, row in rows():
        if year not in range(1990, 2008) or year not in expected:
            raise ValueError("Unexpected publication year")
        observed.add(year)
        pid, journal = row["id"], row["journal"]
        title = bytes.fromhex(row["title"])
        aliases = set(row["doi"]) - {""}
        keys = [(ids, pid)]
        if title:
            keys.append((titles, title))
        keys.extend((dois, alias) for alias in aliases)
        collision = False
        for owners, key in keys:
            if key in owners:
                retained.pop(owners[key], None)
                collision = True
            else:
                owners[key] = pid
        if collision or pid in old_ids or title in old_titles or not aliases.isdisjoint(old_dois):
            continue
        if not title or not row["protein"] or not journal or journal in banned:
            continue
        if not row["manual"] or not row["complete"] or row["year"] - year not in (0, 1, 2):
            continue
        if len({topic[0] for topic in row["topics"] if topic[0]}) < 2:
            continue
        retained[pid] = year, journal

    if observed != set(expected):
        raise ValueError("Missing publication year")
    actual = {year: set() for year in expected}
    counts = Counter()
    for pid, (year, journal) in retained.items():
        actual[year].add(pid)
        counts[journal] += 1
    for year in sorted(expected):
        if actual[year] != expected[year]:
            raise ValueError(f"Publication membership differs in {year}")

    capable = {journal for journal, n in counts.items() if n >= 24}
    training = sum(n for n in counts.values() if n < 24)
    return dict(journals=len(counts), capable=len(capable), train=training,
                eligible=len(capable) >= 564 and training >= 2500,
                fresh_capable=len(capable - fitted),
                blocks=sum(n // 24 for n in counts.values()))
