"""Historical title exclusions. Decode only title strings in mixed legacy inputs."""
from collections import Counter
from hashlib import sha256
import csv
import gzip
import json
from pathlib import Path
import re
from zipfile import ZipFile

from title_source import ROOT, digest, pack, plan, require, store, PRIOR
from historical_ids import FOLDER, d
from scripts.evidence_lab import collect, relish_exclusions
from scripts.evidence_lab import attribution_corpus as bio

HISTORY = ROOT/"title_history.json"
BANK = ROOT/"historical-private"
TITLE = re.compile(rb'"title"\s*:\s*(null|"(?:[^"\\]++|\\.)*")')
SOURCES = ("fixed_prior","reviews_2023","reviews_2022","relish","adhoc_2005",
           "bioasq_reference","bioasq_candidates","synergy","early_records")


def key(value):
    return sha256(value.encode("utf8")).digest()


def projection(data):
    for match in TITLE.finditer(data):
        if match.start() and data[match.start()-1]==92:
            continue
        yield json.loads(match[1]) or ""


def fixed():
    prior, names, _ = d._history(FOLDER)
    yield "fixed_prior",names
    for year in ("2023","2022"):
        root = FOLDER/d.YEARS[year][0]
        rules,_,files,events,requests = d._receipts(year,root)
        require(d._digest(sorted(map(str,prior)))==rules["history"]["ids_sha256"] and
                d._digest(sorted(names))==rules["history"]["titles_sha256"],"Previous inventory mismatch")
        pages = d._Pages(root,rules,requests)
        docs = pages.collect()
        selected = d._json(files["cohort.json"])["selected"]
        refs = {p:pages.collect(p) for p in selected}
        pages.finish()
        require(d._digest([docs,refs])==d._json(files["inventory.json"])["source_sha256"],
                "Cached metadata changed")
        new,extra = d.replica._blocked(set(),docs,refs)
        prior.update(new)
        names.update(extra)
        yield "reviews_"+year,extra
    require(d._digest(sorted(map(str,prior)))==PRIOR,"PMID mismatch")


def raw_layer(source):
    """Input fingerprints only, with no source names or titles released."""
    files, strings, hashes = [], Counter(), set()
    def read(path):
        raw = d._read(path)
        files.append(digest(raw))
        return raw
    def add(value):
        strings["title_fields"] += 1
        title = bio._normal(value)
        if title:
            hashes.add(key(title))
            strings["nonempty"] += 1
    def mixed(raw):
        for name in projection(raw):
            add(name)
    if source in ("relish","adhoc_2005"):
        root = FOLDER/"memory-validation"
        if source=="adhoc_2005":
            root /= "trec05"
        for file in sorted((root/"metadata").glob("*.json")):
            row = d._json(read(file))
            require(set(row["titles"])<=set(row["requested"]) and
                    digest(",".join(row["requested"]).encode())==file.stem,"Metadata key mismatch")
            for name in row["titles"].values():
                add(name)
        require(len(files)==(139 if source=="relish" else 110),"Title projection count changed")
    elif source in ("bioasq_reference","bioasq_candidates"):
        root = FOLDER/"screening-validation"/"elicit"
        name = bio.QUESTIONS if source=="bioasq_reference" else bio.RANKINGS
        compressed = read(root/name)
        require(files[-1]==bio.HASHES[name],"Historical source digest mismatch")
        if source=="bioasq_candidates":
            with gzip.open(root/name,"rb") as rows:
                for raw in rows:
                    mixed(raw)
        else:
            mixed(compressed)
    elif source=="synergy":
        # Each ZIP member is a work array. Only the JSON title field is decoded.
        root = FOLDER/"screening-validation"/"raw"
        for file in sorted(root.glob("*/works_*.zip")):
            files.append(digest(d._read(file)))
            with ZipFile(file) as archive:
                for entry in archive.infolist():
                    if entry.filename.endswith(".json"):
                        mixed(archive.read(entry))
        require(len(files)==121,"Unverified work volume count")
    elif source=="early_records":
        for name in collect.PRIOR:
            mixed(read(FOLDER/name))
        for folder in relish_exclusions.PRIOR_STUDIES:
            path = FOLDER/"venus-research"/folder/"records.csv"
            with path.open(newline="",encoding="utf8") as fp:
                reader = csv.reader(fp)
                header = next(reader)
                if "title" in header:
                    i = header.index("title")
                    for row in reader:
                        add(row[i])
                else:
                    strings["csv_without_title"] += 1
    else:
        raise ValueError("Unknown source")
    return hashes,dict(files=len(files),inputs_sha256=digest(pack(sorted(files))),**strings)


def freeze_history():
    plan()
    BANK.mkdir(exist_ok=True)
    require(not BANK.is_symlink(),"Invalid cache")
    earlier = set()
    info = {}
    def append(name,current,meta):
        raw = b"".join(sorted(current))
        store(BANK/(name+".bin"),raw)
        info[name] = dict(distinct=len(current),new=len(current-earlier),sha256=digest(raw),**meta)
        earlier.update(current)
        print(name,info[name],flush=True)
    for layer,words in fixed():
        append(layer,{key(x) for x in words},{})
    for layer in SOURCES[3:]:
        append(layer,*raw_layer(layer))
    summary = dict(layers=info, order=SOURCES, unique=len(earlier),
                   source_sha256=digest(Path(__file__).read_bytes()),
                   digest_sha256=digest(b"".join(sorted(earlier))))
    store(HISTORY,pack(summary))


def exclusions():
    info = json.loads(HISTORY.read_bytes())
    require(info["order"]==list(SOURCES) and info["source_sha256"]==digest(Path(__file__).read_bytes()),
            "Changed historical layer order or parser")
    for name in SOURCES:
        raw = d._read(BANK/(name+".bin"),info["layers"][name]["sha256"])
        require(len(raw)==32*info["layers"][name]["distinct"],"Unexpected hash count")
        yield name,{raw[i:i+32] for i in range(0,len(raw),32)}


if __name__=="__main__":
    freeze_history()
