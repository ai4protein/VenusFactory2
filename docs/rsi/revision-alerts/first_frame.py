"""Recount the stopped intake and produce a private exclusion set for the next cohort."""
from collections import Counter, defaultdict
from pathlib import Path
import re
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from source import AREA, encoded, read, require, sha


FIRST = "04c175428f57941cb7153bdaf214403d0e1f1698"
MANIFEST = "294049a8109a3b14c237cf1c1a2db00d6bf3388f5bc879ad6003dcaa0c9c40a5"
COLLECTION = "1b3297ef3f0c01461d253f88d75924956b765c2dbe83ee42155759d112c6e96d"


def occurrences(pages):
    by_pair = defaultdict(list)
    aliases = set()
    for group, page, rows in pages:
        for row in rows:
            pair = row["work"], row["version"]
            by_pair[pair].append((group, page, sha(encoded(row))))
            aliases.update(row["titles"])
            aliases.update(row["ids"])
    require(all(re.fullmatch(r"[tdar][0-9a-f]{64}", key) for key in aliases))
    repeated = [entries for entries in by_pair.values() if len(entries) > 1]
    per_group = Counter()
    for entries in repeated:
        for group in {r[0] for r in entries}:
            per_group[str(group)] += 1
    raw = ("\n".join(sorted(aliases))+"\n").encode("ascii")
    result = dict(unique_pairs=len(by_pair), repeated=len(repeated), groups=dict(per_group),
                  excess=sum(len(r)-1 for r in repeated),
                  same_page=sum(len({x[:2] for x in r}) == 1 for r in repeated),
                  identical_projection=sum(len({x[2] for x in r}) == 1 for r in repeated),
                  aliases=len(aliases), inventory=sha(raw))
    return result, raw


def frames(folder):
    whole = read(folder/"complete.json", MANIFEST)
    require(len(whole["periods"]) == 44)
    for i, study in enumerate(whole["periods"]):
        require(study["span"][0] == ("biochemistry", "biophysics")[i % 2])
        cursor = 0
        for name, pin in study["pages"]:
            require(name == f"part-{i:02d}-{cursor:04d}.json")
            page = read(folder/name, pin)["page"]
            require(cursor == page["cursor"] and study["count"] == page["total"])
            require(len(page["rows"]) == page["n"] > 0)
            yield i, cursor, page["rows"]
            cursor += page["n"]
        require(cursor == study["count"])


def verify(collection, evidence):
    require(collection["manifest"] == MANIFEST == evidence["manifest"])
    require(evidence["commit"] == FIRST and evidence["stop"] == "duplicate version key")
    require(evidence["requests"] == 0 and evidence["scores"] == 0)
    report = evidence["counts"]
    size = sum(x["versions"] for x in collection["groups"])
    require(size == collection["versions"] == report["unique_pairs"]+report["excess"])
    require(report["repeated"] == report["excess"] == report["same_page"] > 0)
    require(report["identical_projection"] == report["repeated"] == sum(report["groups"].values()))
    require(len(collection["groups"]) == 44 and len(report["groups"]) == 5)
    clock = collection["timing"]
    require(clock["statuses"]["ok"] == sum(x["pages"] for x in collection["groups"]))
    require(clock["count"] == sum(x["attempts"] for x in collection["groups"]))
    require(clock["count"] == clock["statuses"]["ok"]+len(clock["incomplete"]))
    return report


if __name__ == "__main__":
    require(len(sys.argv) == 1)
    info = verify(read(AREA/"first_collection.json", COLLECTION), read(AREA/"first_frame.json"))
    print("Stopped on repeated DOI and version pairs", info["repeated"])
    print("No authoring requests or scores")
