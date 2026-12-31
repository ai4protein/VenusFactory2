"""Validate PubMed translations, exclude cross-year repeats and sample without replacement."""
from collections import Counter
import json
import re
import sys

from literature_http import HERE, home, need, sha, pack, read, put, address, receive, consistent

SPEC = {"QUESTION.md": "224c435b69b2bcb94d8097fe6a50d04a355c86179ab427ae1e8fa0ea67f78d43",
        "FRAME.md": "70ab3f73635b26108e1306fccadbe8c9c4d0d0245887b983520858de772627c3"}
YEARS = tuple(range(2016, 2026))
PUBLIC = HERE / "enumeration.json"
SCHEDULE = HERE / "enumeration.lock"


def query(year):
    need(year in YEARS)
    return ('("Proteomics"[mh:noexp] OR "Protein Domains"[mh:noexp]) AND English[lang] AND hasabstract '
            f'AND "Journal Article"[pt:noexp] AND {year}[dp]')


def link(year):
    return address("esearch", {"db": "pubmed", "term": query(year), "retmode": "json", "retmax": 9999})


def parse_page(raw, year):
    page = json.loads(raw)
    need(set(page) == {"header", "esearchresult"})
    result = page["esearchresult"]
    need(not result.get("error") and not result.get("errorlist") and not result.get("warninglist"),
         "search expressed a warning")
    n = int(result["count"])
    need(0 < n < 10000 and int(result["retstart"]) == 0 and int(result["retmax"]) == n,
         "enumeration incomplete")
    ids = result["idlist"]
    need(isinstance(ids, list) and len(ids) == len(set(ids)) == n)
    need(all(re.fullmatch(r"[1-9][0-9]{0,9}", v) for v in ids))
    text = result["querytranslation"]
    actual = re.sub(r'["()\s]', "", text).lower()
    desired = (f"proteomics[meshterms:noexp]orproteindomains[meshterms:noexp]andenglish[language]"
               f"andhasabstractandjournalarticle[publicationtype:noexp]and{year}[date-publication]")
    for normalized in ("hasabstract[allfields]", "hasabstract[filter]", "hasabstract[sb]"):
        actual = actual.replace(normalized, "hasabstract")
    need(actual == desired and text.count(" OR ") == 1 and text.count(" AND ") == 4, "translation")
    prefix = re.sub(r'["\s]', "", text).lower()
    need(prefix.count("(") == prefix.count(")"))
    need(prefix.lstrip("(").startswith("proteomics[meshterms:noexp]orproteindomains[meshterms:noexp])"),
         "headings not grouped")
    return ids, text


def key(year, number):
    return sha(f"common-edit-2026-a/{year}/{number}".encode("ascii")), number


def select(pages):
    need(tuple(pages) == YEARS)
    counts = Counter(x for ids, _ in pages.values() for x in ids)
    sample, summaries = [], []
    for year, (ids, text) in pages.items():
        need(len(ids) == len(set(ids)))
        available = [v for v in ids if counts[v] == 1]
        chosen = sorted(available, key=lambda z: key(year, z))[:800]
        sample.extend((year, x) for x in chosen)
        summaries.append(dict(year=year, query=query(year), translation=text, records=len(ids),
                              repeated=len(ids) - len(available), retained=len(chosen),
                              received=sha(pack(ids)), selected=sha(pack(chosen))))
    need(len(sample) == len({v for _, v in sample}) and len(sample) > 0)
    return sample, dict(by_year=summaries, unique=len(counts), cross_year=sum(k > 1 for k in counts.values()),
                        selected=len(sample), roster=sha(pack(sample)))


def spec():
    for f, pin in SPEC.items():
        read(HERE / f, pin)
    code = {k: sha(read(HERE / k)) for k in ("literature_http.py", "enumeration.py", "test_enumeration.py")}
    return pack(dict(documents=SPEC, files=code, calls=[sha(link(y).encode()) for y in YEARS]))


def run(argv):
    need(argv and argv[0] in ("--plan", "--fetch", "--record", "--check"))
    folder = home() / "search"
    if argv[0] == "--plan":
        need(len(argv) == 1 and not PUBLIC.exists() and not folder.exists())
        print("plan", put(SCHEDULE, spec()))
        return
    need(len(argv) == 2 and read(SCHEDULE, argv[1]) == spec())
    online = argv[0] == "--fetch"
    if online:
        need(not PUBLIC.exists())
        folder.mkdir(exist_ok=True)
    pages, trace = {}, []
    for y in YEARS:
        raw, entries = receive(folder, f"ids-{y}", link(y), online)
        pages[y] = parse_page(raw, y)
        trace.extend(entries)
        print("checked", y, len(pages[y][0]), len(entries), flush=True)
    consistent(folder, trace)
    sample, report = select(pages)
    data = pack(dict(plan=argv[1], attempts=trace, **report))
    if not online:
        create = argv[0] == "--record"
        put(home() / "selected.json", pack(sample), create)
        put(PUBLIC, data, create)
    print("sample", len(sample), "repeated", report["cross_year"], "report", sha(data))


if __name__ == "__main__":
    run(sys.argv[1:])
