"""Counts and opaque exclusions for an independent calendar pilot."""
from collections import Counter
from pathlib import Path
import re
import shutil
import sys

ROOT = Path(__file__).resolve().parent
PRIVATE = ROOT.parents[3] / "literature-audit22"
sys.path.insert(0, str(ROOT.parent / "heading-link"))
import baseline_parts as source  # noqa: E402
import heading_projection as h  # noqa: E402
from transport import digest, lines, need, pack, write  # noqa: E402

PILOT = (595, 703, 811, 919, 1027, 1135)
LOG = ROOT / "pilot_requests.jsonl"
REPORT = ROOT / "calendar.json"
PIN = {
    "baseline_parts.py": "4c7b809d14748968eb373e47b2078fa0fd45fe8d846a04e1437eb2dfae895e54",
    "heading_projection.py": "9fcc54f9c0c0c5ff20f988b102e368e559b05004c1d66a74af94df03d747b94f",
}
source.LIMIT = 96 << 20


def environment():
    need(ROOT.name == "adaptive-audit" and source.ROOT == ROOT.parent / "heading-link")
    for file, expected in PIN.items():
        path = source.ROOT / file
        need(path.resolve() == path and digest(path.read_bytes()) == expected)
    need(source.PREFIX == "https://ftp.ncbi.nlm.nih.gov/pubmed/baseline/")
    return h.scope()


def calendar(records, branch):
    flow, years, count = Counter(), Counter(), Counter()
    ids = []
    for node in records:
        c = node.find("MedlineCitation")
        ids.append(digest(("med/" + source.med_id(c)).encode()))
        raw = c.findtext("Article/Journal/JournalIssue/PubDate/Year", "").strip()
        year = int(raw) if re.fullmatch("[0-9]{4}", raw) else -1
        years[str(year) if year >= 0 else "unknown"] += 1
        manual = c.get("IndexingMethod") == "Manual" and c.get("Status") == "MEDLINE"
        flow["manual"] += manual
        if not 2010 <= year <= 2019:
            continue
        flow["calendar"] += 1
        if not manual or not any(x.text == "eng" for x in c.findall("Article/Language")):
            continue
        flow["indexed_english"] += 1
        if not any(x.get("UI") in branch for x in c.findall("MeshHeadingList/MeshHeading/DescriptorName")):
            continue
        flow["scope"] += 1
        if h.contains_literal(c, h.text(c.find("Article/ArticleTitle"))):
            continue
        count[str(year)] += 1
    need(len(set(ids)) == len(ids) == sum(years.values()) > 0)
    return dict(records=len(ids), years=years, eligible_years=count, flow=flow), ids


def directory(name):
    need(name in ("calendar", "projection"))
    for folder in (PRIVATE, PRIVATE / name):
        need(folder.resolve() == folder and not folder.is_symlink())
        folder.mkdir(exist_ok=True)
        need(folder.is_dir())
    return PRIVATE / name


def progress(ledger, grid, folder):
    events = lines(ledger)
    used = tuple(q["part"] for q in events if q["event"] == "recorded")
    need(used == grid[:len(used)] and len(used) <= len(grid))
    need(not events or events[-1]["event"] == "recorded", "unresolved request")
    if folder:
        need(folder.resolve() == folder)
        need(set(folder.iterdir()) == {source.path(folder, n) for n in used})
    checks = source.inspect(ledger, used, folder)
    need(len({v["source"] for v in checks}) == len(checks))
    return checks


def start():
    branch = environment()
    need(not REPORT.exists() and not REPORT.is_symlink())
    folder = directory("calendar")
    prior = progress(LOG, PILOT, folder)
    rd = source.Reader(LOG)
    for n in PILOT[len(prior):]:
        need(shutil.disk_usage(PRIVATE).free >= 1_500_000_000, "space")
        rd.read(n, folder, lambda records: calendar(records, branch))
    samples = progress(LOG, PILOT, folder)
    need(len(samples) == len(PILOT))
    write(REPORT, dict(parts=samples, ledger=digest(LOG.read_bytes())))


def review():
    samples = progress(LOG, PILOT, None)
    need(len(samples) == len(PILOT))
    need(REPORT.read_bytes() == pack(dict(parts=samples, ledger=digest(LOG.read_bytes()))))
    for v in samples:
        q = v["summary"]
        need(sum(q["years"].values()) == q["records"])
        need(sum(q["eligible_years"].values()) <= q["flow"].get("scope", 0))
        mode = max(q["years"], key=q["years"].get)
        print(v["part"], q["records"], mode, q["flow"].get("manual", 0),
              sum(q["eligible_years"].values()), sorted(q["eligible_years"].items()))


if __name__ == "__main__":
    need(sys.argv[1:] in (["--pilot"], ["--check"]))
    if sys.argv[1] == "--pilot":
        start()
    review()
