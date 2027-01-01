"""Public checks of acquisition counts, journal assignment and learning opportunities."""
from collections import Counter
from datetime import datetime
import re
import sys

from availability import HERE, document, need, pack, read, sha
import pages

INVENTORY = "02cce48633dec9788e9989c99da71736243eeab20d50970cd4a51277a91fd313"
OPPORTUNITIES = "18f25190427800094616209338e6539e1f95cbeffb429e714a49c1536f420cb1"
SIZES = dict(fit=32, wave1=16, wave2=16, wave3=16, wave4=16, supplements=64, fit_text=32, text=64)


def digest(value):
    need(isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value))


def received(trace):
    """All probes and pages in this specific archive succeeded on the first attempt."""
    previous = None
    index = {}
    for start, end in trace:
        label = start["batch"]
        times = [datetime.fromisoformat(t["utc"]) for t in (start, end)]
        need(label not in index and start["attempt"] == 1)
        need(times[1] >= times[0] and all(t.utcoffset().total_seconds() == 0 for t in times))
        need(previous is None or (times[0]-previous).total_seconds() >= 5)
        need(end["result"] == "ok" and end["status"] == 200 and type(end["bytes"]) is int and end["bytes"] > 0)
        need(sha(pack(start)) == end["start"])
        digest(start["requested"])
        digest(end["sha256"])
        previous = times[1]
        index[label] = (start["requested"], end["sha256"])
    return index


def intake(collection, plan, probes, requests):
    trace = received(probes["requests"])
    need(len(trace) == len(requests) == 3)
    for i, key in enumerate(requests):
        need(trace[f"set-{i:03}-01"][0] == key)
    actual = received(collection["trace"])
    need(len(plan["first"]) == 108 and len(actual) == len(collection["pages"]) <= plan["limit"])
    by_year = Counter()
    all_items = iter(collection["pages"])
    for i, expected in enumerate(plan["first"]):
        pos = 1
        while f"set-{i:03}-{pos:02}" in actual:
            name, length, pin = next(all_items)
            need(name == f"set-{i:03}-{pos:02}" and actual[name][1] == pin)
            need(pos > 1 or actual[name][0] == expected)
            need(pos <= plan["max_depth"] and type(length) is int and 0 <= length <= plan["width"])
            if f"set-{i:03}-{pos+1:02}" in actual:
                need(length == plan["width"])
            by_year[str(2023+i//36)] += length
            pos += 1
        need(pos > 1)
    need(next(all_items, None) is None)
    need(by_year == collection["years"] == {k: row["available"] for k, row in probes["census"].items()})
    need(sum(by_year.values()) == collection["rows"] == collection["distinct"])


def allocation(record, total):
    flow, sample = record["flow"], record["sample"]
    a, b = flow["first"], flow["affected"]
    need(sum(a.values()) == flow["studied"] == total and set(a) == set(b) | {"eligible"})
    need(all(type(v) is int and v >= 0 for v in a.values()) and all(a[k] <= b[k] <= total for k in b))
    need(len(flow["sources"]) == 17 and all(0 <= n <= total for n in flow["sources"].values()))
    need(a["eligible"] == sample["eligible_articles"])
    need(sample["eligible_journals"] <= flow["journal_components"])
    available = sample["eligible_journals"]-sample["short"]
    reserved = sample["reserved"]
    need(available > 0 and reserved == (available+3)//4)
    left = available-reserved
    need(left == sample["candidate_journals"])
    need(8*left <= sample["candidate_articles"] <= a["eligible"]-8*reserved)
    remaining = left-sample["short_after_condition"]
    need(0 <= 8*remaining <= sample["hosted_articles"] <= sample["candidate_articles"])
    need(sample["journals"] == remaining+reserved and sample["articles"] == 8*sample["journals"])
    cut = [0]+[remaining*i//10 for i in range(2, 7)]+[remaining]
    sizes = {k: cut[i+1]-cut[i] for i, k in enumerate(list(SIZES)[:6])}
    sizes.update(fit_text=reserved//3, text=reserved-reserved//3)
    need(sample["sizes"] == sizes and sample["minimum"] == SIZES)
    short = [k for k in SIZES if sizes[k] < SIZES[k]]
    need(sample["missing"] == short == [] and sample["sufficient"] is True)
    for role, n in sizes.items():
        links = record["overlap"][role]
        own, prior = links["linked_to_own_support"], links["linked_to_development"]
        no = links["no_match"]
        need(max(own, prior) <= n-no <= min(n, own+prior))
        need(0 <= min(own, prior, no) and (role in ("text", "supplements") or prior == 0))
    digest(record["assignment"])
    digest(record["decisions"])
    return sizes


def teaching(record, sizes):
    waves = record["reviews"]
    names = [f"wave{i}" for i in range(1, 5)]
    need(record["sufficient"] is True and record["unmet"] == [] and set(waves) == set(names))
    need(set(record["support"]) == {"fit", *names})
    for k, flags in record["support"].items():
        need(sum(flags) == 8*sizes[k] and min(flags) >= (32 if k == "fit" else 8))
    opportunities = ("harmful_install", "beneficial_install", "harmful_return", "beneficial_return")
    errors = ("wrong_install", "false_refusal", "wrong_return", "missed_return")
    for k, group in waves.items():
        journals, decisions = group["journals"], group["decisions"]
        need(set(journals) == set(decisions))
        need(all(0 <= v <= min(decisions[name], sizes[k]) for name, v in journals.items()))
        need(sum(decisions[key] for key in ("installed", "kept", "returned")) == sizes[k]*4)
        need(decisions["returned"] <= decisions["return_available"] <= sizes[k]*3)
        need(decisions["harmful_return"]+decisions["beneficial_return"] <= decisions["return_available"])
        for e, o in zip(errors, opportunities, strict=True):
            need(decisions[e] <= decisions[o] and journals[e] <= journals[o])
    for key in opportunities:
        values = [waves[k]["journals"][key] for k in names]
        need(sum(values) >= 6 and sum(v > 0 for v in values) >= 2)


def audit():
    inventory = document(HERE/"inventory.json", INVENTORY)
    screen = document(HERE/"inventory.lock", inventory["plan"])
    for k, pin in screen["files"].items():
        need("/" not in k and "\\" not in k)
        read(HERE/k, pin)
    received_pages = document(HERE/"collection.json", screen["collection"])
    plan = document(HERE/"pages.lock", received_pages["spec"])
    need(pack(plan) == pages.plan())
    probes = document(HERE/"capacity.json", plan["previous"])
    probe_plan = document(HERE/"capacity.lock", probes["spec"])
    intake(received_pages, plan, probes, probe_plan["requests"])
    sizes = allocation(inventory, received_pages["rows"])
    signal = document(HERE/"opportunities.json", OPPORTUNITIES)
    need(document(HERE/"teaching.lock", signal["protocol"])["assignment"] == INVENTORY)
    teaching(signal, sizes)
    return received_pages["rows"], sum(sizes.values()), 4*(sizes["supplements"]+sizes["text"])


if __name__ == "__main__":
    need(len(sys.argv) == 1)
    print("retrieval, enrolled journals, later articles", audit())
