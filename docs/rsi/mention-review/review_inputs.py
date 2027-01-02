"""Independent check of the numerical inputs, with the sixth answer kept sealed.

This pass starts from the eligible spans. It shares the corpus parsers,
but not the formulas used to encode the examples. The held identifier is
only hashed and compared with its own commitment.
"""
from __future__ import annotations

from collections import Counter
from decimal import Decimal, localcontext, ROUND_HALF_UP
from hashlib import sha256
import re

from acquire import digest, encoded, need
import records


def integer(value):
    return int((value*1000).to_integral_value(rounding=ROUND_HALF_UP))


def dice(left, right):
    def tokens(s):
        text = " "+s+"\n"
        return {text[i:i+2] for i in range(len(text)-1)}

    a, b = tokens(left), tokens(right)
    return Decimal(2*len(a.intersection(b)))/(len(a)+len(b))


def design(words):
    need(len(words) == 6 and all(x.isalnum() for x in words))
    result = []
    with localcontext() as ctx:
        ctx.prec = 48
        previous = [words[0]]
        for offset, word in enumerate(words[1:]):
            match = Decimal(int(word in previous))
            overlap = 2*max(dice(word, v) for v in previous)-1
            f = overlap.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
            g = Decimal(offset-2)/2
            values = (match, f, g, f**2, g**2, match*f, match*g, f*g)
            index = (0, 0, 1, 2, 2)[offset]+(3 if match else 0)
            result.append([index, *map(integer, values)])
            previous.append(word)
    return result


def flags(keys):
    need(len(keys) in (5, 6))
    return [int(keys[:i+1].count(keys[i]) > 1) for i in range(1, len(keys))]


def codes(keys, code):
    return [sha256(("mention39/id/"+code+"/"+key).encode()).hexdigest() for key in keys]


def signature(summary, fitting, tasks, sealed):
    need(set(tasks) == set(sealed) == {"nlm", "med"})
    need(set(tasks["nlm"]) == set(sealed["nlm"]) and set(tasks["med"]) == set(sealed["med"]))
    need(set(fitting).isdisjoint(tasks["med"]) and set(fitting).isdisjoint(tasks["nlm"]))
    need(set(tasks["med"]).isdisjoint(tasks["nlm"]))
    need(summary["articles"] == len(fitting))
    need(summary["targets"] == {k: len(v) for k, v in tasks.items()})
    sizes = Counter(value for row in fitting.values() for value in row["y"])
    need(summary["fit"] == [sizes[0], sizes[1]] and sum(summary["fit"]) == 5*len(fitting))
    enough = (len(fitting) >= 120 and min(sizes[0], sizes[1]) >= 30
              and len(tasks["nlm"]) >= 50 and len(tasks["med"]) >= 120)
    need(summary["admitted"] is enough and bool(summary["failures"]) != enough)
    for target, rows in tasks.items():
        for label, row in rows.items():
            ref = sealed[target][label]
            need(len(ref) == 6 and all(re.fullmatch("[a-f0-9]{64}", tag) for tag in ref))
            need(row["split"] in ({"test"} if target == "nlm" else {"test", "trng", "dev"}))
            need(row["y"] == flags(ref[:5]) and len(row["x"]) == 5)
            need(set(row) == {"split", "x", "y"})
    need(summary["fingerprints"] == {k: digest(encoded(value)) for k, value
                                    in (("fit", fitting), ("policy", tasks), ("hidden", sealed))})


def review(papers, excluded, summary, fitting, tasks, sealed):
    signature(summary, fitting, tasks, sealed)
    counts, processed, removed = {}, set(), set()
    for item in papers:
        name = item.corpus+"_"+item.period
        x = counts.setdefault(name, Counter())
        if item.ticket in excluded:
            x["excluded"] += 1
            removed.add(item.ticket)
            continue
        spans, _ = records.retained(item)
        if len(spans) < 6:
            x["short"] += 1
            continue
        x["eligible"] += 1
        key = sha256(("mention39/"+str(int(item.number))).encode("ascii")).hexdigest()
        need(key not in processed)
        processed.add(key)
        numerical = design([v.name for v in spans[:6]])
        ids = [v.identity for v in spans[:6]]
        if name == "nlm_train":
            need(fitting[key] == {"x": numerical, "y": flags(ids)})
        else:
            need(sealed[item.corpus][key] == codes(ids, key))
            need(tasks[item.corpus][key] == {"split": item.period, "x": numerical, "y": flags(ids[:5])})
    need(removed == set(excluded))
    need(processed == set(fitting) | set(tasks["nlm"]) | set(tasks["med"]))
    for role, profile in summary["counts"].items():
        c = counts.get(role, Counter())
        need(sum(c.values()) == profile.get("records", 0))
        need(all(n == profile.get(k, 0) for k, n in c.items()))
    return digest(encoded(summary))
