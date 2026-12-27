"""Offline validation of the numerical projection of this one historical run.

The public hashes allow checks of the reconstructed inputs and the numerical
ledger. Checking that each formula was extracted from the corresponding
original answer needs the separately retained private receipts.
"""
from datetime import datetime, timedelta
import math
import re

import bank
from bank import HERE, ac
import check_crossover
import check_install as ci
from check_install import require
import check_returns
import crossover
import diagnosis
import evaluation
import failed_slots
import pilot as p
import scalar_vote
import stability

SEAL = "7d784c5143b2d699779a82571430eab73a6114bdac7274f55349c871cd0d4bfa"
LINKS = "6e48621de5871892df8d905eba1839a7d0b0e48632f406d8ab44494d3b6aa872"
RESULT = "4a1e32dd17719ed77a1e2f8acf5f4b94a09eb1593d0dd171a0e59b8f67e3a269"


def read(name):
    return ci.parse(ci.read(HERE/(name+".json")))


def hash_value(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def record(link, formula, usage):
    require(set(link) == {"started", "finished", "prompt_digest", "answer_digest"},
            "commitment fields")
    require(hash_value(link["prompt_digest"]), "input hash")
    for name in ("started", "finished"):
        stamp = datetime.fromisoformat(link[name])
        require(stamp.utcoffset() == timedelta() and stamp.isoformat() == link[name], "UTC")
    require(set(usage) == {*ci.TOKENS, *ci.METADATA, "error"}, "usage fields")
    require(usage["actual_model"] is usage["exception_type"] is usage["cost_usd"] is None
            and usage["https_retry"] is True and usage["reconnections"] == 4
            and usage["version"] == "codex-cli 0.180.0-alpha.5.1", "transport metadata")
    sec = usage["seconds"]
    require(type(sec) in (float, int) and math.isfinite(sec) and sec >= 0, "elapsed")
    counts = [usage[k] for k in ci.TOKENS]
    if formula is None:
        require(link["answer_digest"] is None and usage["error"] == "timeout"
                and usage["exit"] is None and all(v is None for v in counts), "timeout")
    else:
        require(hash_value(link["answer_digest"]) and usage["error"] is None
                and type(usage["exit"]) is int and usage["exit"] == 0, "delivery")
        require(p.wire(ac.parse(formula)) == formula, "normalized rule")
        i, o, total, cached, reason = counts
        require(all(type(v) is int and 0 <= v < 2**63 for v in counts)
                and i+o == total and cached <= i and reason <= o, "token accounting")
    return dict(link, formula=formula, usage=usage)


def projection(plan, seal, ledger, links):
    names = set.union(*(ci.slots(g) for g in range(1, 6)))
    expected = {"registration.json", "ledger.json"} | {"calls/"+s+".json" for s in names}
    require(set(seal) == expected and all(hash_value(v) for v in seal.values()), "seal inventory")
    for name in ("registration.json", "ledger.json"):
        require(p.digest(HERE/name) == seal[name], name)
    require(plan["profile"] == ci.PROFILE and hash_value(plan["seed"])
            and plan["sources"] == p.sources(), "registered sources")
    submitted = {}
    for line in ledger["lines"].values():
        for item in line:
            s = item["slot"]
            require(submitted.setdefault(s, item["submitted"]) == item["submitted"], "shared draw")
    require(names == set(submitted) == set(ledger["usage"]) == set(links), "slots")
    return {s: record(links[s], submitted[s], ledger["usage"][s]) for s in sorted(names)}


def verify_receipts(private):
    """Optional on-site audit. Never copies receipts into the public checkout."""
    plan, ledger, records = ci.archive(private)
    require(p.digest(private/"sealed.json") == SEAL, "original seal")
    links = read("commitments")
    for slot, row in records.items():
        link = dict(started=row["started"], finished=row["finished"],
                    prompt_digest=row["prompt_sha256"], answer_digest=row.get("answer_sha256"))
        require(links[slot] == link, "receipt commitment")
    return ci.reconstruct(plan, ledger, records, *bank.load())


def main():
    for name, digest in (("sealed", SEAL), ("commitments", LINKS), ("results", RESULT)):
        require(p.digest(HERE/(name+".json")) == digest, name)
    plan, ledger, report = map(read, ("registration", "ledger", "results"))
    records = projection(plan, read("sealed"), ledger, read("commitments"))
    batch, prior = bank.load()
    audit = ci.reconstruct(plan, ledger, records, batch, prior, projected=True)
    require({k: audit[k] for k in ("physical", "attributed")} == report["usage"], "accounting")
    print("Delivery", audit["physical"], flush=True)
    primary = evaluation.evaluate(batch, ledger)
    primary["seal"] = SEAL
    require(primary == report, "primary evaluation")
    print("Returns", check_returns.verify(batch, ledger, report), flush=True)
    sampled = scalar_vote.verify(batch, report["formulas"])
    require(not sampled["scalar_vector_disagreements"] and not sampled["summation_disagreements"],
            "sample votes")
    print("Scalar", sampled, flush=True)
    for name, run in (
        ("diagnosis", lambda: diagnosis.analyze(batch, report, ledger)),
        ("failure_bounds", lambda: failed_slots.audit(batch, ledger, report)),
        ("stability", lambda: stability.verify(batch, report)),
        ("crossover", lambda: crossover.analyze(batch, ledger, report)),
    ):
        print("Checking", name, flush=True)
        computed = run()
        computed["results"] = RESULT
        require(read(name) == computed, name)
        if name == "stability":
            require(computed["counts"]["differences"] == 0, "order sensitivity")
        if name == "crossover":
            print("Crossed", check_crossover.verify(batch, ledger, report, computed), flush=True)


if __name__ == "__main__":
    main()
