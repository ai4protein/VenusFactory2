"""PMID and title identity checks only. No target fields enter the roster."""
from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import sys
import tarfile
import unicodedata

ROOT = Path(__file__).resolve().parent
MGI = ROOT.parent / "mgi-screening-validation"
UP = ROOT.parent / "upclass-feasibility-validation"
FULL = "ad25ee9bc6dbbc0391aff918fa5b31c37273df775971ee6713bba293642c6c14"
EXPECTED = "a075dd6dd0057d047254a7263fbcde21a02be9d89938a6ad1aff6141df5ea726"
SOURCES = {
    "archive": (UP/"upclass_labels.tar.gz", "f78b174f6d99b8dae68cca9b20089efc2f605733beeb08d420b1472463b49e0e"),
    "previous": (MGI/"historical_ids.py", "7bba03110cf2a726750bc8f7a2ebc7e083d14ea1c7dbfdc44a86e5497146f7be"),
    "train": (MGI/"train.crosswalk.txt", "17b5e8bb86468e03faeaa8a0f3ce140308261ea19aea912f3570ada7d6ed9766"),
    "test": (MGI/"test.crosswalk.txt", "b04cb7184fc893a4d0d4f4b5837bcc2c45ed7bbabf1f75adbec21f8145c557ff"),
    "historical_titles": (MGI/"title_history.json", "72d1744f4b9cec9e796785d7c1cdc2c29dd481d2d2eb20563e6364fc293a374a"),
    "mgi_receipts": (MGI/"title_requests.jsonl", "0c67515d3e9b3481633cc1a693c4c05a0fb15b1c3b97628458dc44ad1a393569"),
    "mgi_plan": (MGI/"title_plan.json", "66941cd68076c9ac384e1837d741a9ee3531b0eed5606bdf605d396a10e86196"),
    "mgi_roster": (MGI/"roster-private.json", "64bd4d3006b536cdc1a7a17a2e415d2ecfedb74bc16fba214f11a4718c223452"),
}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return sha256(data).hexdigest()


def pack(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                       allow_nan=False)+"\n").encode()


def checked(path, expected):
    check(not path.is_symlink() and path.is_file(), "Missing or indirect input")
    data = path.read_bytes()
    check(digest(data) == expected, "Input digest mismatch: "+path.name)
    return data


def source(name):
    return checked(*SOURCES[name])


def canonical(p):
    return type(p) is str and re.fullmatch("[1-9][0-9]{0,8}", p) is not None


def roster_hash(ids):
    return digest(("\n".join(sorted(ids, key=int))+"\n").encode("ascii"))


def upclass():
    ids = set()
    count = members = 0
    with tarfile.open(mode="r|gz", fileobj=BytesIO(source("archive"))) as tar:
        for entry in tar:
            if entry.isdir():
                continue
            members += 1
            check(entry.isfile() and not entry.sparse and entry.size == 82345349
                  and entry.name.endswith(".tsv") and members == 1, "Unexpected table")
            with tar.extractfile(entry) as data:
                for line in data:
                    # Decode just the bytes between the first and second tab.
                    first = line.find(b"\t")
                    end = line.find(b"\t", first+1)
                    check(0 <= first < end and line.count(b"\t") == 5, "Column layout changed")
                    p = line[first+1:end].decode("ascii")
                    check(canonical(p), "Malformed PMID")
                    ids.add(p)
                    count += 1
    check(count == 483159 and len(ids) == 201358 and roster_hash(ids) == FULL, "Unexpected input IDs")
    return ids


def roster():
    source("previous")
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(MGI))
    import historical_ids
    check(Path(historical_ids.__file__).resolve() == SOURCES["previous"][0], "Historical reader mismatch")
    prior, info = historical_ids.audit_ids()
    check(len(prior) == 1850983 and info["ids_sha256"] ==
          "ee9144c7904bbe6bbf289b2dfed754fde01e4139a13cab64cc299e3c3a4f8c5a", "Unexpected history")
    crossed = set()
    for split, n in (("train", 5837), ("test", 6043)):
        pids = {row.split(b"\t", 2)[1].decode("ascii") for row in source(split).splitlines()}
        check(len(pids) == n and all(map(canonical, pids)) and not pids & crossed, "MGI crosswalk")
        crossed.update(pids)
    ids = upclass()
    check(len(ids & prior) == 41861 and len((ids-prior) & crossed) == 1383,
          "Historical match counts changed")
    prior.update(crossed)
    check(len(prior) == 1859109 and roster_hash(prior) ==
          "3fb95023fd00698dd72ccc827a06ed6d86574f8cb66afe6c5fbdf5b7fbe8cfdc", "Historical union")
    kept = sorted(ids-prior, key=int)
    verify_roster(kept)
    return kept


def verify_roster(ids):
    check(len(ids) == len(set(ids)) == 158114 and all(map(canonical, ids))
          and ids == sorted(ids, key=int) and roster_hash(ids) == EXPECTED, "Changed eligible roster")


def title_key(title):
    normalized = " ".join(re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", title).casefold()))
    return sha256(normalized.encode()).digest() if normalized else None


def historical_titles():
    info = json.loads(source("historical_titles"))
    earlier = set()
    for name in info["order"]:
        layer = info["layers"][name]
        raw = checked(MGI/"historical-private"/(name+".bin"), layer["sha256"])
        check(len(raw) == 32*layer["distinct"], "Historical title block shape")
        before = len(earlier)
        earlier.update(raw[j:j+32] for j in range(0, len(raw), 32))
        check(len(earlier)-before == layer["new"], "Historical title count")
    check(len(earlier) == info["unique"] == 1599658
          and digest(b"".join(sorted(earlier))) == info["digest_sha256"], "Title history mismatch")
    plan = json.loads(source("mgi_plan"))
    roster = json.loads(source("mgi_roster"))
    requests = [json.loads(line) for line in source("mgi_receipts").splitlines()]
    ids = sorted(roster["train"]+roster["test"], key=int)
    check(len(ids) == len(set(ids)) == 8126 and len(requests) == 2*plan["pages"] == 110,
          "MGI title coverage")
    additions = set()
    for i, receipt in enumerate(requests[1::2]):
        check(receipt["page"] == i and receipt["phase"] == "success"
              and receipt["plan"] == SOURCES["mgi_plan"][1], "MGI receipt mismatch")
        page = json.loads(checked(MGI/"title_pages"/f"{i:04d}.json", receipt["projection"]))
        check(set(page) == set(ids[150*i:150*(i+1)]), "MGI page mismatch")
        additions.update(title_key(title) for title in page.values())
    check(len(additions) == 8126 and None not in additions and len(additions & earlier) == 3,
          "MGI titles changed")
    return earlier, additions


REASONS = ("not_returned", "empty_title", "historical_title", "mgi_title", "duplicate_title")


def classify(ids, returned, earlier, mgi):
    check(set(returned) <= set(ids), "Foreign title")
    keys = {pid: title_key(title) for pid, title in returned.items()}
    multiplicity = Counter(k for k in keys.values() if k)
    all_counts = Counter(dict.fromkeys(REASONS, 0))
    first = all_counts.copy()
    keep, omitted = [], {}
    for pid in ids:
        key = keys.get(pid)
        flags = [pid not in returned, pid in returned and key is None,
                 key in earlier, key in mgi, multiplicity[key] > 1]
        reasons = [r for r, flag in zip(REASONS, flags, strict=True) if flag]
        if reasons:
            all_counts.update(reasons)
            first[reasons[0]] += 1
            omitted[pid] = reasons
        else:
            keep.append(pid)
    check(len(keep)+first.total() == len(ids), "Unbalanced exclusions")
    return dict(requested=len(ids), returned=len(returned), nonempty=multiplicity.total(),
                distinct_nonempty=len(multiplicity), duplicate_sets=sum(n > 1 for n in multiplicity.values()),
                all_reasons=dict(all_counts), first_reason=dict(first), retained=len(keep),
                retained_sha256=roster_hash(keep)), dict(kept=keep, omitted=omitted)
