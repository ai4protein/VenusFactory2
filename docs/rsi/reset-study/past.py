"""Reconstruct all known article exclusions and journal histories without outcomes."""
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
VENUE = HERE.parent / "venue-editor"
CANTO = HERE.parents[3] / "canto-inventory"
sys.path.insert(0, str(VENUE))

import enroll
import partition
from enroll import require
from screen_venues import manifest_rows

INVENTORY = "3eacbeacfd4e2a8129c075d205ee0d4531ee32c44b0f62972a6341caec9eefcb"
ROSTER = "9b80a53f88fd2007964c0a3fd8f02d7b1b882a6bbf39e87ddfe92fe0a0a0c060"
CANTO_LOG = "735f3797da707ccd43f3da42dce32a917905e95b4021f720a8ff0759c1526c8e"
CANTO_SOURCE = "9043b2369021047ca2750962c1c8b12380084f220659cace8fdfcd769d194369"
CANTO_IDS = "e139ef23bff2a430f9f1dd47b59fc76846e3b15ee454aff9ddc980a36bb4bef2"


def _verified(path, digest, *, text=False):
    raw = path.read_bytes()
    if text:
        raw = raw.replace(b"\r\n", b"\n")
    require(sha256(raw).hexdigest() == digest, "history fingerprint mismatch for " + path.name)
    return raw


def _aliases(row, titles, dois):
    if row["title"]:
        titles.add(bytes.fromhex(row["title"]))
    dois.update(row["doi"])


def _add_canto(ids, titles, dois):
    """Include all release IDs, even those without a PubMed article projection."""
    raw = _verified(CANTO / "attempts.jsonl", CANTO_LOG)
    log = [json.loads(line) for line in raw.splitlines()]
    folder = CANTO / "opaque"
    roster = json.loads(_verified(folder / "ids.json", CANTO_IDS))
    require(any(r.get("projected") == CANTO_IDS and r.get("digest") == CANTO_SOURCE
                for r in log), "release receipt")
    require(len(roster) == len(set(roster)) == 14850, "incomplete release")
    pages = {r["url"]: r["projected"] for r in log
             if "projected" in r and r["digest"] != CANTO_SOURCE}
    pending = sorted(set(roster) - ids, key=int)
    missing = 0
    for j in range(0, len(pending), 160):
        batch = pending[j:j+160]
        key = ",".join(batch).encode("ascii")
        url = (b"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?"
               b"db=pubmed&tool=VenusFactory2Bibliometrics&retmode=xml&id=" + key)
        expected = pages.pop(sha256(url).hexdigest(), None)
        require(expected is not None, "unregistered bibliographic projection")
        data = json.loads(_verified(folder / (sha256(key).hexdigest() + ".json"), expected))
        require([r["id"] for r in data] == batch, "release order")
        for row in data:
            if row.get("missing"):
                missing += 1
            else:
                _aliases(row, titles, dois)
    require(not pages and len(pending) == 9183 and missing == 46, "release coverage")
    ids.update(roster)


def exclusions():
    """Return ID strings, binary title hashes, DOI hashes, banned and trained journals.

    A journal that was used for fitting in the pilot and subsequently evaluated
    belongs to both histories. Always exclude banned journals first.
    """
    inventory = json.loads(_verified(VENUE / "inventory.json", INVENTORY, text=True))
    roster = json.loads(_verified(VENUE / "roster.json", ROSTER, text=True))
    info, prior = enroll.prior()
    ids, titles, dois, banned, trained = prior
    require(info == inventory["history"], "prehistory")
    require(enroll.source.read(enroll.PRIVATE / "inventory.json") == inventory,
            "private inventory differs from release")
    for year in enroll.YEARS:
        record = inventory["yearly"][str(year)]
        _verified(enroll.PRIVATE / f"{year}-pages.json", record["manifest"])
        count = 0
        for row in manifest_rows(enroll.PRIVATE, year):
            ids.add(row["id"])
            _aliases(row, titles, dois)
            count += 1
        require(count == sum(record["flow"].values()), "incomplete annual exclusions")

    folds, signature = partition.load_folds()
    require(signature == roster, "journal roster")
    for name in ("dev", "one", "two"):
        banned.update(r["journal"] for r in folds[name])
    trained.update(r["journal"] for r in folds["train"])
    require(len(banned) == 194 + 360 + 106 + 106, "missing excluded journals")
    _add_canto(ids, titles, dois)
    return ids, titles, dois, banned, trained


def fingerprint(prior):
    ids, titles, dois, banned, trained = prior
    return dict(**enroll.history.fingerprint(ids, titles),
                doi_count=len(dois), doi_hash=enroll.hashes(dois),
                excluded_journals=len(banned), excluded_hash=enroll.hashes(banned),
                training_journals=len(trained), training_hash=enroll.hashes(trained),
                training_banned=len(trained & banned))


if __name__ == "__main__":
    print(json.dumps(fingerprint(exclusions()), sort_keys=True, indent=2))
