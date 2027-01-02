"""Diagnose a stopped intake on development dates alone. Never read a test paper."""
from collections import Counter, defaultdict
from datetime import date, timedelta
import csv
from io import StringIO
import os
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import source as s
from source import require, read, sha, encoded
import alias_bridge
import calendar_roles


PAGES = "aedb3e6e199e3f09e821d99acaeb3f094b435abb45afb35a57ffc20cf0ba4de0"
CONTACTS = "606b4e4c6167b297d8880268cc267fdc70e1c4744db2ce44a2f97b83191da41a"
MATCHES = "320bce8a764e2b601195937e7fc0158d2c36bb77e066517adef6d978fadcd771"
PARTITIONS = "caaa6773128fb3ae7976d999c922db8a3472e721327293cc2591feeeb840c04f"
GATE = "bb0d2cc8241afccf63b37123a612e012eff2a9e281432e9d7269da3036e7de5d"
SUBJECT = "molecular_biology"
CUTOFF = "2022-06-30"


class EarlyOnly:
    """Allow development materials and mark individual API pages before opening them."""
    def __init__(self, root):
        s.check_directory(root)
        self.root = root
        self.allowed = {root/k for k in ("teaching.local", "partitions.json", "admission.json",
                                         "contact-query.local", "contact-intersections.local",
                                         "pages/complete.json")}

    def __call__(self, event, args):
        if event.startswith("socket.") or event == "urllib.Request":
            raise PermissionError("offline only")
        if event == "open" and isinstance(args[0], (str, bytes, os.PathLike)):
            path = Path(os.path.abspath(os.fsdecode(args[0])))
            if path.is_relative_to(self.root):
                if path not in self.allowed or path.resolve() != path or args[2] & (os.O_WRONLY | os.O_RDWR):
                    raise PermissionError("unavailable study input")


def window(start):
    if "2020-01-01" <= start <= "2020-06-30":
        return "2020-H1"
    if "2021-01-01" <= start <= "2021-12-31":
        return f"2021-Q{(int(start[5:7])-1)//3+1}"
    return None


def early(guard):
    pages = guard.root/"pages"
    source = read(pages/"complete.json", PAGES)
    index = defaultdict(dict)
    for span, supplied in zip(s.periods(), source["periods"], strict=True):
        require(list(span) == supplied["span"])
        f, begin, end = span
        if f != SUBJECT or end > CUTOFF:
            continue
        n = 0
        for name, pin in supplied["pages"]:
            file = pages/name
            require(file.parent == pages)
            guard.allowed.add(file)
            page = read(file, pin)["page"]
            require(page["cursor"] == n and page["total"] == supplied["count"])
            for row in page["rows"]:
                require(begin <= row["date"] <= end)
                v = row["version"]
                prior = index[row["work"]].setdefault(v, row)
                require(prior == row)
                n += 1
        require(n == supplied["count"])
    return index


def event(a, b):
    day = date.fromisoformat(a)
    next_day = date.fromisoformat(b)
    require(day <= next_day)
    within = day <= next_day <= day+timedelta(days=180)
    require(within == (next_day.toordinal()-day.toordinal() in range(181)))
    return within


def primary_matches(archive, marking):
    """Use only primary DOI, bypassing the title and publication crosswalk."""
    require(archive.is_file() and archive.resolve() == archive)
    data = archive.read_bytes()
    require(sha(data) == "21ca39c6b37f4139a68d9785d3ea16ae91faf853c35d22b054aebbd99cc96a0b")
    rows = csv.DictReader(StringIO(data.decode("latin-1"), newline=""))
    years = Counter()
    deposits = set()
    for row in rows:
        key = row["biorxiv_doi"].strip().casefold()
        deposits.add(sha(("work/"+key).encode("latin-1")))
        years[row["biorxiv_submission_date"].split("/")[-1]] += 1
    require(len(deposits) == 35992 and sum(years.values()) == 86083)
    counts = [[0, 0], [0, 0]]
    for paper, hit in marking.items():
        counts[int(paper in deposits)][hit] += 1
    return dict(versions=years, by_membership=counts)


def study(guard, archive):
    root = guard.root
    assignment = read(root/"partitions.json", PARTITIONS)
    subset = read(root/"teaching.local", assignment["contents"]["teaching.local"])
    stopped = read(root/"admission.json", GATE)
    require(stopped["partition"] == PARTITIONS and stopped["admitted"] is False)
    histories = alias_bridge.decode((root/"contact-query.local").read_bytes(), CONTACTS)
    unions, _ = alias_bridge.recover(histories, (root/"contact-intersections.local").read_bytes(), MATCHES)
    index = early(guard)
    counters = defaultdict(Counter)
    source = {name: Counter() for name in unions}
    marking = {}
    intersections = Counter()
    for paper, records in index.items():
        if 1 not in records or not (w := window(records[1]["date"])):
            continue
        first = records[1]
        title, abstract, topic1, topic2 = first["first"]
        if not (title and abstract and (topic1 or topic2)):
            continue
        a = first["date"]
        v2 = records.get(2)
        hit = int(v2 is not None and event(a, v2["date"]))
        marking[paper] = hit
        keys = histories[paper]
        initial = set(first["titles"]) | set(first["ids"])
        require(initial <= keys)
        matches = [name for name, old in unions.items() if not keys.isdisjoint(old)]
        for name in matches:
            item = source[name]
            item["total"] += 1
            item["events"] += hit
            item["events_doi"] += hit*int(any(tag[0] in "dr" for tag in keys & unions[name]))
            item["from_v1"] += hit*int(not initial.isdisjoint(unions[name]))
            item["v1_doi"] += hit*int(not unions[name].isdisjoint(first["ids"]))
            item["exclusive"] += hit*int(len(matches) == 1)
        if hit:
            intersections["+".join(sorted(matches)) or "no_contact"] += 1
        count = counters[w]
        count["papers"] += 1
        count["events"] += hit
        count["any_v2"] += int(v2 is not None)
        count["no_direct_contact"] += int(not matches)
        count["events_without_contact"] += hit*int(not matches)
        count["events_matched"] += hit*int(bool(matches))
        count["direct"] += int(bool(matches))
        count["initial_match"] += int(any(not initial.isdisjoint(v) for v in unions.values()))
    sets = [subset["fit"], subset["bank"], *[[x for x, _ in wave] for wave in subset["waves"]]]
    training = [x for group in sets for x in group]
    require(len(set(training)) == len(training) and set(training) == set(subset["dates"]))
    counts = []
    for ids in sets:
        found = 0
        for paper in ids:
            recorded = subset["dates"][paper]
            require(recorded[0] == [1, SUBJECT, index[paper][1]["date"]])
            require(marking[paper] == calendar_roles.flag(recorded))
            require(all(histories[paper].isdisjoint(v) for v in unions.values()))
            found += marking[paper]
        counts.append([found, len(ids)-found])
    require(counts == stopped["events"])
    total = Counter()
    for c in counters.values():
        total.update(c)
    require(total["papers"] == len(marking) and sum(intersections.values()) == total["events"])
    require(total["events"] == total["events_matched"]+total["events_without_contact"])
    require(total["papers"] == total["direct"]+total["no_direct_contact"])
    primary = primary_matches(archive, marking)
    require(primary["by_membership"][1][1] == source["preprints"]["v1_doi"] == total["events"])
    return dict(periods=counters, total=total, allocated=counts, direct_sources=source, primary=primary,
                overlaps=intersections, partitions=PARTITIONS, admission=GATE, queries=CONTACTS,
                intersections=MATCHES, manifest=PAGES)


def diagnose(root, archive):
    guard = EarlyOnly(root)
    sys.addaudithook(guard)
    for key in ("targets.local", "support.local", "roster.local"):
        try:
            guard("open", (str(root/key), "r", os.O_RDONLY))
        except PermissionError:
            continue
        raise ValueError("invalid scope")
    return study(guard, archive)


if __name__ == "__main__":
    require(__debug__ and len(sys.argv) == 3)
    print(encoded(diagnose(Path(sys.argv[1]), Path(sys.argv[2]))).decode("ascii"), end="")
