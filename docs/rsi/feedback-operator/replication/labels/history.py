"""Rebuild all previously indexed IDs without importing repository code."""
from hashlib import sha256
import json
from pathlib import Path
import re
import tarfile

HOME = Path(__file__).resolve().parent.parent


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def roster_hash(ids):
    return sha256(("\n".join(sorted(ids, key=int))+"\n").encode("ascii")).hexdigest()


def decimal(value):
    return type(value) is str and re.fullmatch("[1-9][0-9]{0,8}", value)


def historical():
    # Stop before the title array in the historical exclusion inventory.
    expert = HOME/"expert-validation"
    raw = (expert/"exclusions.json").read_bytes()
    require(raw.startswith(b'{"ids":['), "exclusion array")
    ids = set(json.loads(raw[7:raw.index(b"]")+1]))
    del raw
    require(len(ids) == 1675807, "pre-2008")
    ids.update(json.loads((expert/"identifiers.json").read_bytes()))
    require(len(ids) == 1696792, "2008")
    for name in ["data_2006_trec2006.raw.relevance.tsv.txt", "data_2007_trecgen2007.all.judgments.tsv.txt"]:
        with (HOME/"passage-validation"/name).open("rb") as f:
            for line in f:
                if line.startswith(b"#") or not line.strip():
                    continue
                start = line.index(b"\t")+1
                ids.add(line[start:line.index(b"\t", start)].decode("ascii"))
    require(len(ids) == 1721175, "passage")
    reviews = HOME/"review-inheritance-validation"
    with (reviews/"greekc_triage_training_v02.tsv").open("rb") as f:
        for line in f:
            ids.add(line[:line.index(b"\t")].decode("ascii"))
    require(len(ids) == 1732989, "Greek")
    ids.update(json.loads((reviews/"index09"/"identifiers.json").read_bytes()))
    require(len(ids) == 1751761, "2009")
    pattern = re.compile(rb'"id"\s*:\s*"\s*([0-9]+)\s*"\s*,\s*(?:"isOpenAccess"\s*:\s*"[^"]*"\s*,\s*)?"source"\s*:\s*"MED"')
    for year, part, n, total in [(2023, "review", 68544, 1802253), (2022, "replication", 70473, 1850983)]:
        base = HOME/("direct-"+part+"-validation")
        pages = [*base.glob("search-*.json"), *(base/"refs").rglob("*.json")]
        require(len(pages) == 602, "pages")
        more = {str(int(pid)) for path in pages for pid in pattern.findall(path.read_bytes()) if int(pid)}
        ids.update(more)
        require(len(more) == n and len(ids) == total, "year "+str(year))
    original = "ee9144c7904bbe6bbf289b2dfed754fde01e4139a13cab64cc299e3c3a4f8c5a"
    require(all(map(decimal, ids)), "noncanonical ID")
    value = json.dumps(sorted(ids), separators=(",", ":")).encode("ascii")
    require(original in {sha256(data).hexdigest() for data in (value,value+b"\n")}, "history hash")
    return ids


def crosswalks():
    ids = set()
    for part in ("train", "test"):
        with (HOME/"mgi-screening-validation"/(part+".crosswalk.txt")).open("rb") as f:
            for row in f:
                start = row.index(b"\t")+1
                ids.add(row[start:row.index(b"\t", start)].decode("ascii"))
    require(len(ids) == 11880 and all(map(decimal, ids)), "crosswalks")
    return ids


def upclass():
    archive = HOME/"upclass-feasibility-validation"/"upclass_labels.tar.gz"
    expected = "f78b174f6d99b8dae68cca9b20089efc2f605733beeb08d420b1472463b49e0e"
    require(sha256(archive.read_bytes()).hexdigest() == expected, "UPCLASS archive")
    ids = set()
    n = 0
    with tarfile.open(archive, "r|gz") as tf:
        for entry in tf:
            if entry.isdir():
                continue
            require(entry.isfile() and not entry.sparse and entry.size == 82345349, "UPCLASS shape")
            with tf.extractfile(entry) as f:
                for line in f:
                    start = line.index(b"\t")+1
                    ids.add(line[start:line.index(b"\t", start)].decode("ascii"))
                    n += 1
    expected = "ad25ee9bc6dbbc0391aff918fa5b31c37273df775971ee6713bba293642c6c14"
    require(n == 483159 and len(ids) == 201358 and all(map(decimal,ids))
            and roster_hash(ids) == expected, "UPCLASS IDs")
    return ids


def excluded():
    original = historical()
    mgi = crosswalks() - original
    require(len(mgi) == 8126 and roster_hash(original|mgi)
            == "3fb95023fd00698dd72ccc827a06ed6d86574f8cb66afe6c5fbdf5b7fbe8cfdc", "MGI hash")
    up = upclass() - original - mgi
    require(len(up) == 158114 and roster_hash(up)
            == "a075dd6dd0057d047254a7263fbcde21a02be9d89938a6ad1aff6141df5ea726", "UPCLASS increment")
    return {"previous":original, "mgi_increment":mgi, "upclass_increment":up}


def summary(parts):
    pooled = set().union(*parts.values())
    return dict(increments={k:len(v) for k,v in parts.items()}, distinct=len(pooled),
                sha256=roster_hash(pooled))


if __name__ == "__main__":
    print(summary(excluded()))
