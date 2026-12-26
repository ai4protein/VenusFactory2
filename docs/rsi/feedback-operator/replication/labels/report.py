"""Check recorded figures via inverted indexes and tabulate only aggregate counts."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json

import history


HOME = Path(__file__).resolve().parent
EXPECTED = "b250d3f8caf6cc8422a407a7cb018f73b11591dee8e00218bed66332768bd676"


def verify():
    source = (HOME/"counts.json").read_bytes()
    history.require(sha256(source).hexdigest()==EXPECTED,"summary digest")
    summary = json.loads(source)
    plan = json.loads((HOME/"plan.json").read_bytes())
    history.require(not summary["failed"],"incomplete sources")
    entries = [json.loads(line) for line in (HOME/"requests.jsonl").read_bytes().splitlines()]
    layers = history.excluded()
    prior = set().union(*layers.values())
    by_code = {}
    for i,s in enumerate(plan["order"]):
        raw = (HOME/"pairs-private"/(s+".json")).read_bytes()
        history.require(sha256(raw).hexdigest()==entries[2*i+1]["projection"],"projection")
        doc = json.loads(raw)
        by_code[s] = {c:{p for p,values in doc.items() if c in values} for c in plan["codes"]}
    ids = {s:set().union(*values.values()) for s,values in by_code.items()}
    shared = {p for s,keys in ids.items() for t,other in ids.items() if s<t for p in keys & other}
    by_code["pooled"] = {c:set().union(*(values[c] for values in by_code.values())) for c in plan["codes"]}
    ids["pooled"] = set().union(*ids.values())

    for s,keys in ids.items():
        part = summary["pooled"] if s=="pooled" else summary["sources"][s]
        history.require(part["removed"]=={k:len(v & keys) for k,v in layers.items()},"historical counts")
        history.require(part["shared"]==len((keys & shared)-prior),"shared")
        fresh = keys-prior
        for stage,left in (("original",keys),("fresh",fresh),("exclusive",fresh-shared)):
            expected = part[stage]
            counts = {c:len(owners & left) for c,owners in by_code[s].items()}
            n_codes = Counter(p for owners in by_code[s].values() for p in owners & left)
            hist = {str(n):v for n,v in Counter(n_codes.values()).items()}
            history.require(len(left)==expected["distinct_pmids"] and counts==expected["by_code"]
                            and sum(counts.values())==expected["pairs"] and hist==expected["pmids_by_code_count"]
                            and history.roster_hash(left)==expected["roster_sha256"], "code or PMID count")
    return plan, summary, entries[1::2]


def render():
    plan, report, outcomes = verify()
    order = [*plan["order"], "pooled"]
    counts = {**report["sources"],"pooled":report["pooled"]}
    lines = ["# Bibliographic feasibility audit", "",
             "The six single-species files in the [GO Consortium archive]"
             "(https://release.geneontology.org/2026-08-05/annotations/gaf/index.html) "
             "belong to the [2026-08-05 release](https://doi.org/10.5281/zenodo.21844811). "
             "All six returned HTTP 200 with GAF 2.2 headers dated 2026-07-28. "
             "See [protocol and attribution](PROTOCOL.md) and the [request ledger](requests.jsonl).", "",
             "The 2,017,223 previously encountered PMIDs were excluded before "
             "checking for repeated citations across sources. The pooled row "
             "counts each PMID once. A shared publication can contribute to "
             "several source rows. The exclusive column eliminates every such "
             "publication. No title matching or model evaluation was performed.", "",
             "Source | Cited PMIDs | Previously seen | Remaining | Shared | Exclusive | Exclusive with multiple codes",
             "---|---:|---:|---:|---:|---:|---:"]
    for source in order:
        v = counts[source]
        n = v["exclusive"]["distinct_pmids"]
        values = (v["original"]["distinct_pmids"],sum(v["removed"].values()),
                  v["fresh"]["distinct_pmids"],v["shared"],n,n-v["exclusive"]["pmids_by_code_count"]["1"])
        lines.append(source+" | "+" | ".join(f"{x:,}" for x in values))
    for key, name in [("fresh","After historical exclusion"), ("exclusive","After cross-source exclusion")]:
        lines.extend(["","## "+name,"","Distinct PMIDs with each recorded evidence code. "
                      "An article may appear in several rows.","","Code | "+" | ".join(order),
                      "---"+"|---:"*len(order)])
        for code in plan["codes"]:
            lines.append(code+" | "+" | ".join(f'{counts[s][key]["by_code"][code]:,}' for s in order))
    lines.extend(["","## Interpretation","",
                  "In this archive the recorded positives support a bibliographic "
                  "multilabel task. A code reports the evidence behind an annotation "
                  "for which the work was cited. Codes omitted by curators are unknown. "
                  "Neither the type nor the completeness of a paper can be inferred "
                  "from an absence. Source-specific curation practice and uneven "
                  "code prevalence may confound cross-source comparisons. PMID-level "
                  "deduplication does not guarantee independent underlying studies.","",
                  "## Completeness and checks",""])
    statuses = sum((Counter(e["rows_by_status"]) for e in outcomes), Counter())
    lines.extend([f'There were {statuses["usable"]:,} rows with usable pairs and '
                  f'{statuses["no_pmid"]:,} without a PMID. No row had a malformed or '
                  "ambiguous PMID, and no row with a PMID had an unknown evidence code. "
                  "No archive retrieval failed. The two metadata lookup limitations "
                  "and an initial local parsing failure are documented in "
                  "[the development record](development.json).",
                  "", "Use the private projections and original history caches for offline checks.",
                  "", "~~~sh", "python -E -S -B -X utf8 -m unittest test_bibliography",
                  "python -E -S -B -X utf8 bibliography.py verify",
                  "python -E -S -B -X utf8 report.py","~~~","",
                  "The last command recomputes counts from a separate index of "
                  "PMIDs for each code and compares both the counts and this table "
                  "with the archived versions. It verifies the projections, without "
                  "independent retrieval of the discarded source streams.", ""])
    return "\n".join(lines).encode("utf8")


if __name__ == "__main__":
    raw = render()
    file = HOME/"README.md"
    if not file.exists():
        with file.open("xb") as f:
            f.write(raw)
    history.require(file.read_bytes()==raw,"report changed")
    print("verified",EXPECTED,"report",sha256(raw).hexdigest())
