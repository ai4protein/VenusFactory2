"""Allow the exact full-year publication-date rendering. Keep the unmodified reply."""
import json
import sys

import enumeration as e

ORIGINAL = "903c471e0c55add3d19027840a80e298f616865aa71f2ee9a1aa3503a6e2fc6d"
FIRST = "92e90b1a29c177a67027a0780d9afadefc7efb1d8be2c88e7a9dbcb3ff943855"
ADDENDUM = e.HERE / "dates.lock"


def checked(raw, year):
    page = json.loads(raw)
    data = page["esearchresult"]
    text = data["querytranslation"]
    exact = f"{year}/01/01:{year}/12/31[Date - Publication]"
    e.need(text.endswith(exact))
    data["querytranslation"] = text[:-len(exact)] + f"{year}[Date - Publication]"
    ids, _ = e.parse_page(e.pack(page), year)
    return ids, text


def spec():
    e.need(e.read(e.SCHEDULE, ORIGINAL) == e.spec())
    return e.pack(dict(plan=ORIGINAL, observed=FIRST, files={n: e.sha(e.read(e.HERE / n))
                  for n in ("more_search.py", "test_dates.py", "DATES.md")}))


def scan(online):
    folder = e.home() / "search"
    pages, trace = {}, []
    for y in e.YEARS:
        raw, entries = e.receive(folder, f"ids-{y}", e.link(y), online and y > 2016)
        if y == 2016:
            e.need(e.sha(raw) == FIRST and len(entries) == 1)
        pages[y] = checked(raw, y)
        trace.extend(entries)
        print("checked", y, len(pages[y][0]), len(entries), flush=True)
    e.consistent(folder, trace)
    return pages, trace


def run(argv):
    e.need(argv and argv[0] in ("--plan", "--fetch", "--record", "--check"))
    if argv[0] == "--plan":
        e.need(len(argv) == 1 and not e.PUBLIC.exists())
        e.need(len(list((e.home() / "search").iterdir())) == 3)
        print("date plan", e.put(ADDENDUM, spec()))
        return
    e.need(len(argv) == 2 and e.read(ADDENDUM, argv[1]) == spec())
    online = argv[0] == "--fetch"
    e.need(not online or not e.PUBLIC.exists())
    pages, trace = scan(online)
    sample, report = e.select(pages)
    data = e.pack(dict(plan=ORIGINAL, dates=argv[1], attempts=trace, **report))
    if not online:
        create = argv[0] == "--record"
        e.put(e.home() / "selected.json", e.pack(sample), create)
        e.put(e.PUBLIC, data, create)
    print("sample", len(sample), "repeated", report["cross_year"], "report", e.sha(data))


if __name__ == "__main__":
    run(sys.argv[1:])
