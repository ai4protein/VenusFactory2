"""Recheck the same three examples using only numeric annual keys and shapes."""
import probe as p

SCHEMA = "a057294b70f1e8a0b78b238947237cdb311e2d6d54cdf85eb51eee6d89c25413"
FIRST = "1930993c166b8bff01ff97822051c55e326ea0134b22f2f03a340eb413b9f24a"
basic = p.inspect


def validate(answer, report):
    report["follow_up"] = SCHEMA
    basic(answer, report)
    rows = answer["data"]
    years = [x["citedByPmidsByYear"] for x in rows]
    report["singletons"] = all(len(y) == 1 for data in years for y in data)
    report["year_keys"] = all(k.isascii() and k.isdecimal() and len(k)==4
                              for data in years for y in data for k in y)
    report["objects"] = sorted({type(value).__name__ for data in years
                                for y in data for value in y.values()})
    report["elements"] = sorted({type(i).__name__ for data in years
                                 for y in data for value in y.values()
                                 if type(value) is list for i in value})
    allowed = {"year", "y", "pmids", "pmid", "pubYear", "citingPmids",
               "citedByPmids", "count", "key", "value", "citedByYear",
               "citingYear", "citedBy", "citationYear", "citationCount"}
    report["named"] = sorted({k for data in years for y in data for k in y if k in allowed})
    p.need(report["year_keys"] and report["objects"] == ["list"] and report["elements"] == ["int"])
    for x, data in zip(rows, years, strict=True):
        keys = [key for y in data for key in y]
        p.need(len(keys) == len(set(keys)))
        all_ids = [i for y in data for value in y.values() for i in value]
        p.need(sorted(all_ids) == sorted(x["citedByPmids"]) and len(all_ids)==len(set(all_ids)))
    report["reconciled"] = True


if __name__ == "__main__":
    p.need(p.digest(p.LOG.read_bytes()) == FIRST)
    p.need(p.digest((p.HERE/"SCHEMA.md").read_bytes()) == SCHEMA)
    p.LOG = p.HERE / "schema.jsonl"
    p.inspect = validate
    p.collect()
