"""Single-process anonymous projection for a fresh cohort. No scoring."""
import argparse
import calendar
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
PILOT = HERE.parent/"salience-study"
sys.path.insert(0, str(PILOT))
import census
import history
import records
import split
from census import source, require

PRIVATE = HERE.parents[3]/"venue-validation"
YEARS = (2010,2012,2013,2014,2015,2017,2018)
PLAN = "5bde7623016fc7df74bc2c6c04fdfdd85e5cd3cfe28480faa6ed705a1503c494"


def protocol():
    require(sha256((HERE/"SAMPLING.md").read_bytes().replace(b"\r\n",b"\n")).hexdigest()==PLAN,
            "sampling protocol changed")


def hashes(items):
    return sha256(source.encoded(sorted(items))).hexdigest()


def prior():
    """Use all pilot inputs but never read their labels."""
    protocol()
    ids,names = history.history()
    previous = source.read(PILOT/"inventory.json")
    require(history.fingerprint(ids,names) == previous["prior"],"pilot prehistory")
    aliases = set()
    for year in census.YEARS:
        manifest = census.CACHE/f"{year}-pages.json"
        require(records.digest(manifest.read_bytes()) == previous["manifests"][str(year)],"pilot manifest")
        count = 0
        for name,sha in source.read(manifest).items():
            rc = census.CACHE/"receipts"/name
            require(records.digest(rc.read_bytes()) == sha,"pilot receipt")
            x = (census.CACHE/"inputs"/name).read_bytes()
            require(records.digest(x)==source.read(rc)["inputs"], "raw pilot page")
            for row in json.loads(x):
                ids.add(row["id"])
                if row["title"]:
                    names.add(bytes.fromhex(row["title"]))
                aliases.update(row["doi"])
                count += 1
        require(count == previous["years"][str(year)]["raw"], "pilot census")
    groups = split.allocation(split.load_inputs())
    require(split.signature(groups) == source.read(PILOT/"roster.json"), "pilot partition")
    forbidden = {r["journal"] for grp in ("dev","test11","test16") for r in groups[grp]}
    old_train = {r["journal"] for r in groups["train"]}
    require(len(forbidden)==194 and len(old_train)==2009 and not old_train & forbidden, "pilot venues")
    info = dict(plan=PLAN,**history.fingerprint(ids,names),pilot_doi=len(aliases),
                doi_hash=hashes(aliases), excluded_journals=len(forbidden),
                excluded_hash=hashes(forbidden), pilot_training_hash=hashes(old_train))
    return info,(ids,names,aliases,forbidden,old_train)


def search(y,month,live):
    period = str(y)
    if month:
        last = calendar.monthrange(y,month)[1]
        period = f"{y}/{month:02d}/01:{y}/{month:02d}/{last}"
    file = PRIVATE/f"{y}-{month:02d}.json"
    if live and not file.exists():
        params = dict(retmode="json",term=source.QUERY.format(period=period),retmax=9999 if month else 0)
        def project(raw):
            obj = json.loads(raw)["esearchresult"]
            return dict(period=period,total=int(obj["count"]),ids=obj["idlist"])
        source.save(file,source.encoded(source.fetch(PRIVATE,"esearch",params,project)))
    row = source.read(file)
    require(row["period"]==period and len(set(row["ids"]))==len(row["ids"])==
            (row["total"] if month else 0),"monthly coverage")
    require(all(i.isascii() and i.isdecimal() and not i.startswith("0") for i in row["ids"]),"PMID")
    return row


def annual(y,live):
    total = search(y,0,live)["total"]
    ids = sorted(set().union(*(search(y,m,live)["ids"] for m in range(1,13))),key=int)
    require(total==len(ids)>0,"annual coverage")
    return ids


def collect_year(y,ids):
    parts = {}
    for n in range(0,len(ids),records.SIZE):
        group = ids[n:n+records.SIZE]
        name = f"{y}-{n//records.SIZE:04d}.json"
        x,yfile,rc = (PRIVATE/p/name for p in ("inputs","sealed","receipts"))
        if not rc.exists():
            pair = source.fetch(PRIVATE,"efetch",dict(id=",".join(group),retmode="xml"),
                                lambda raw:records.project(raw,group))
            a,b = map(source.encoded,pair)
            source.save(x,a)
            source.save(yfile,b)
            source.save(rc,source.encoded(dict(inputs=records.digest(a),sealed=records.digest(b),
                                              projected=records.digest(source.encoded(pair)))))
        info = source.read(rc)
        require(records.digest(x.read_bytes()) == info["inputs"]
                and records.digest(yfile.read_bytes()) == info["sealed"], "projection changed")
        parts[name] = records.digest(rc.read_bytes())
        if len(parts)%25==1:
            print(y,len(parts),"pages",flush=True)
    source.save(PRIVATE/f"{y}-pages.json",source.encoded(parts))
    print(y,len(parts),"complete",flush=True)


def run(online):
    info,_ = prior()
    print("Exclusions", info, flush=True)
    if not online:
        return
    PRIVATE.mkdir(exist_ok=True)
    for key in ("inputs","sealed","receipts"):
        (PRIVATE/key).mkdir(exist_ok=True)
    source.save(PRIVATE/"previous.json",source.encoded(info))
    # Look up the entire sampling frame before requesting individual records.
    all_ids = {}
    for year in YEARS:
        ids = annual(year,True)
        source.save(PRIVATE/f"{year}-ids.json",source.encoded(ids))
        all_ids[year] = ids
        print(year,len(ids),"unique identifiers",flush=True)
    for year in YEARS:
        collect_year(year,all_ids[year])


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--collect",action="store_true")
    run(parser.parse_args().collect)
