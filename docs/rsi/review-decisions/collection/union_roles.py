"""Isolated list-union adapter. Never expose eligibility signs or raw values."""
from capacity import *
LOCK="7146e08677f965320958e55d6ecb563054c113a1f8d5801c9f9dc0287574fe78"
OLD="fd7ac79b4b034c91e3d0b3f65a9c0b167e74c4b98cb73ddab7c929dd1c92fa75"
SOURCE="1eed13c9a18cbefd36a5ea4ad2d761f4c77a99980a09e007e02a88c7bc09e14d"

def require_inputs():
    need(digest(Path("UNION.md").read_bytes())==LOCK,"plan")
    need(digest(Path("capacity.py").read_bytes())=="5b8069c386c21c68d64ccca7709c36ee3b787c4cd43dcd3f5f43371b07626f18","script")
    verify()
    with NAME.open("rb") as f:
        need(__import__("hashlib").file_digest(f,"sha256").hexdigest()==SOURCE,"release")

def historical():
    summaries=Path("../../versions-study/docs/rsi/screening-study")
    sets=[]
    for doc,n in (("external/cohorts.json",60),("calibration/cohort.json",31)):
        sample={x["topic"].lower() for x in json.loads((summaries/doc).read_bytes())["flow"]}
        need(len(sample)==n,"topics")
        sets.append(sample)
    public=set.union(*sets)
    need(public==old() and digest(("\n".join(sorted(public))+"\n").encode())==OLD,"topics")
    return public

class Discrepancy(ValueError):
    pass

def excluded_code(hist):
    if len(hist)!=3 or sorted(hist.values())!=[93333,191364,259460]:
        raise Discrepancy("source totals")
    for v,n in hist.items():
        token=v.strip().casefold()
        if re.fullmatch(r"[+-]?[0-9]+(?:\.[0-9]+)?",token):
            continue
        known={"included":93333,"excluded":191364,"additional":259460}
        if token not in known or known[token]!=n:
            raise Discrepancy("inconsistent role names")
    return next(x for x,count in hist.items() if count==259460)

def source():
    csv.field_size_limit(2**24)
    with zipfile.ZipFile(NAME) as z:
        for k in z.infolist():
            with z.open(k) as raw,io.TextIOWrapper(raw,encoding="utf-8-sig",newline="") as f:
                records=csv.reader(f)
                need(next(records)==COLS,"header")
                for row in records:
                    need(len(row)==9,"columns")
                    yield row

def pairs():
    require_inputs()
    marker=excluded_code(Counter(row[-1] for row in source()))
    for row in source():
        yield row[1],row[2],row[6] if row[-1]!=marker else ""

def main():
    info=screen(pairs(),historical())
    earlier=json.loads(Path("blind_counts.json").read_bytes())
    need(all(earlier[k]==info[k] for k in ("rows","unknown_address_rows","topics","consistent","matched_prior","prior_digest")),"changed frame")
    info.update(union=LOCK,archive=SOURCE)
    print(info)
    with Path("union_counts.json").open("x",encoding="utf8") as f:
        f.write(json.dumps(info,sort_keys=True)+"\n")

if __name__=="__main__":
    try:
        main()
    except Exception as e:
        print(type(e).__name__,str(e) if type(e) in (ValueError,Discrepancy) else getattr(e,"code",None))
        raise SystemExit(1)
