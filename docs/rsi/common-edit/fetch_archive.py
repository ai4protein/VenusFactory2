"""Check the publication-number set of the XML for each committed batch."""
import sys
from xml.etree import ElementTree as xml

import more_search as m
from literature_http import HERE, address, consistent, document, home, need, pack, put, read, receive, sha

TABLE = "ccb3a11d806f9733943bbd03c36e949aac834f44556c0b3f0bef381c77501b00"
PLAN = HERE / "requests.lock"
STATUS = HERE / "archive.json"


def chosen():
    report = document(m.e.PUBLIC, TABLE)
    need(m.spec() == read(m.ADDENDUM, report["dates"]))
    pages, trace = m.scan(False)
    sample, result = m.e.select(pages)
    need(report == dict(plan=m.ORIGINAL, dates=report["dates"], attempts=trace, **result))
    need(read(home() / "selected.json", report["roster"]) == pack(sample))
    need(len({x for y, x in sample}) == len(sample) == 8000)
    return sample


def requests(sample):
    need(len(sample) == 8000)
    ids = [v for y, v in sample]
    for j in range(0, len(ids), 100):
        packet = ids[j:j + 100]
        url = address("efetch", {"db": "pubmed", "id": ",".join(packet), "retmode": "xml"})
        yield f"xml-{j // 100:03}", packet, url


def spec():
    jobs = list(requests(chosen()))
    code = {k: sha(read(HERE / k)) for k in ("fetch_archive.py", "test_fetch_archive.py")}
    return pack(dict(source=TABLE, files=code, requests=[sha(link.encode()) for _, _, link in jobs]))


def verify(raw, packet):
    need(b"<!ENTITY" not in raw and b"<![INCLUDE[" not in raw)
    root = xml.fromstring(raw)
    need(root.tag == "PubmedArticleSet" and len(root) == len(packet))
    records = {}
    for entry in root:
        need(entry.tag == "PubmedArticle" and len(entry.findall("MedlineCitation")) == 1)
        items = entry.findall("MedlineCitation/PMID")
        need(len(items) == 1 and items[0].text and items[0].text not in records)
        records[items[0].text] = entry
    need(set(records) == set(packet))
    return records


def pages(sample, online=False):
    folder = home() / "metadata"
    if online:
        folder.mkdir(exist_ok=True)
    for key, packet, url in requests(sample):
        raw, receipts = receive(folder, key, url, online)
        yield key, packet, verify(raw, packet), receipts


def run(argv):
    need(argv and argv[0] in ("--plan", "--fetch", "--record", "--check"))
    folder = home() / "metadata"
    if argv[0] == "--plan":
        need(len(argv) == 1 and not STATUS.exists() and not folder.exists())
        print("requests", put(PLAN, spec()))
        return
    need(len(argv) == 2 and read(PLAN, argv[1]) == spec())
    online = argv[0] == "--fetch"
    need(not online or not STATUS.exists())
    attempts, rows = [], []
    for name, requested, received, trace in pages(chosen(), online):
        attempts.extend(trace)
        rows.append(dict(key=name, expected=sha(pack(requested)), returned=sha(pack(list(received))),
                         equal_order=requested == list(received), size=len(received)))
        print("complete", name, len(received), len(trace), flush=True)
    consistent(folder, attempts)
    need(len(rows) == 80 and sum(row["size"] for row in rows) == 8000)
    data = pack(dict(batch_size=100, schedule=argv[1], attempts=attempts, summaries=rows))
    if not online:
        put(STATUS, data, argv[0] == "--record")
    print("verified", len(rows), len(attempts), sha(data))


if __name__ == "__main__":
    run(sys.argv[1:])
