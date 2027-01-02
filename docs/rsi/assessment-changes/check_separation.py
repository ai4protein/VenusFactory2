"""Check the published estimates against bounds made without the later outcomes."""
from fractions import Fraction

from editions import need
import estimands
import paired_margins as pair


def compare(bounds, report):
    records = report["contrasts"]
    expected = {item.name for item in estimands.targets() if item.test != "describe"}
    need(set(bounds["tests"]) == expected and len(expected) == 50)
    need(bounds["draws"] == report["verification"]["draws"])
    need(set(bounds["pairs"]) == {"learning", "decisions", "procedure", "credit", "joint",
                                    "original", "reversed"})
    values = {}
    for name, info in bounds["tests"].items():
        item = records[name]
        found = Fraction(item["numerator"], item["denominator"])
        values[name] = found
        lo, hi = [Fraction(*q) for q in info["point"]]
        need(lo <= found <= hi, name)
        # The public interval endpoints are rounded to twelve decimals.
        for field, x in zip(("lower", "upper"), item["interval"], strict=True):
            a, b = [Fraction(*q) for q in info[field]]
            need(float(a)-5.1e-13 <= x <= float(b)+5.1e-13, name + " " + field)
        if item["passed"]:
            direction = "planned"
            if item["test"] == "difference":
                direction = "positive" if found > 0 else "negative"
            need(info["remaining"][direction], name + " not attainable")
    for name, proof in bounds["pairs"].items():
        mix = Fraction(*proof["first_weight"])
        need(0 <= mix <= 1 and 0 <= proof["impossible"] <= proof["pairs"])
        left, right = (values[proof[k]] for k in ("first", "second"))
        sign = -1 if name == "reversed" else 1
        cap = Fraction(*proof["upper"])
        need(sign == proof["sign"] and sign*(mix*left + (1-mix)*right) <= cap, name)
        need((cap < pair.MARGIN) == (proof["impossible"] > 0))
    need(set(bounds["exclusions"]) == {*report["families"], "joint"})
    for name, decision in bounds["exclusions"].items():
        certified = report["joint"] if name == "joint" else report["families"][name]["supported"]
        need(not decision["excluded"] or not certified, name + " was ruled out")
    return len(values)
