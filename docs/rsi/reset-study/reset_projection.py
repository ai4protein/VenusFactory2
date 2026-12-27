"""Generate opaque numerical records and separate answer files. No label summaries."""
import argparse
from hashlib import sha256
from xml.etree import ElementTree

import eligibility
import frame
from frame import CACHE, require, source
from past import enroll

SIZE = 180


def digest(raw):
    return sha256(raw).hexdigest()


def project(raw, expected):
    articles = {}
    for item in ElementTree.fromstring(raw).findall("PubmedArticle"):
        # Do not allow automatic qualifiers to change a human prominence flag.
        for heading in item.findall("MedlineCitation/MeshHeadingList/MeshHeading"):
            for q in heading.findall("QualifierName[@AutoHM='Y']"):
                heading.remove(q)
        row, flags = enroll.records.record(item)
        require(row["id"] not in articles,"repeated identifier")
        articles[row["id"]] = (row,flags)
    require(len(expected)==len(articles) and set(articles)==set(expected),
            "incomplete article projection")
    return [[articles[key][col] for key in expected] for col in range(2)]


def batches(year, ids):
    for i in range(0,len(ids),SIZE):
        yield f"{year}-{i//SIZE:04d}.json",ids[i:i+SIZE]


def params(group):
    return dict(id=",".join(group),retmode="xml")


def store(folder, name, group):
    x, y, rc = (folder/k/name for k in ("inputs","sealed","receipts"))
    if not rc.exists():
        pair = frame.fetch(folder,"efetch",params(group),lambda b:project(b,group))
        a,b = map(source.encoded,pair)
        source.save(x,a)
        source.save(y,b)
        source.save(rc,source.encoded(dict(inputs=digest(a),sealed=digest(b),
                                          projected=digest(source.encoded(pair)),
                                          request=digest(frame.query("efetch",params(group)).encode()))))
    ticket = source.read(rc)
    require(ticket["inputs"]==digest(x.read_bytes()) and y.is_file() and
            ticket["request"]==digest(frame.query("efetch",params(group)).encode()),
            "changed projection or missing file")
    return digest(rc.read_bytes())


def collect():
    years = eligibility.frozen()
    for name in ("inputs","sealed","receipts"):
        (CACHE/name).mkdir(exist_ok=True)
    for year,ids in years.items():
        manifest = {}
        for name,group in batches(year,ids):
            manifest[name] = store(CACHE,name,group)
            if len(manifest)%25==1:
                print(year,len(manifest),"pages",flush=True)
        source.save(CACHE/f"{year}-pages.json",source.encoded(manifest))
        print(year,len(manifest),"complete",flush=True)


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--collect",action="store_true",required=True)
    p.parse_args()
    collect()
