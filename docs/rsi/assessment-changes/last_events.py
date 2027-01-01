"""Public aggregates of paired review changes, independent of the input readers."""
from collections import Counter
import csv
import io

from editions import need, integer
import monthly

CATEGORIES = (("good_install", "wrong_install", "false_refusal", "avoided_install"),
              ("good_return", "wrong_return", "missed_return", "avoided_return"))
MASKS = ("error", "outcome")
KEYS = ("events", "targets", "blocks", "credit", "action", "forecast")
RESULTS = ("helped", "hurt", "tied", "gain")
ALL = (*KEYS, *RESULTS)


def layouts():
    result = {}
    for case in monthly.histories()[1:]:
        _, _, arm, g = case.split("-")
        for path in ("J", "E"):
            result.setdefault((arm, int(g), path), None)
    for t in (1, 3, 5):
        result["matched", t, "J"] = None
    need(len(result) == 33)
    return sorted(result)


def samples(cases):
    need(len(cases) == 180)
    for case, item in cases.items():
        _, b, arm, g = case.split("-")
        need(set(item) == {"J", "E"})
        for path, records in item.items():
            yield (arm, int(g), path), int(b), records
    for b in range(12):
        series = {g:cases[monthly.item(b, "paired", g)]["J"] for g in (1, 3, 5)}
        common = set.intersection(*({tuple(r[1:4]) for r in items} for items in series.values()))
        for g, items in series.items():
            yield ("matched", g, "J"), b, [r for r in items if tuple(r[1:4]) in common]


class Counts:
    def __init__(self):
        self.coverage = {k:Counter() for k in layouts()}
        self.events = {(*k, name, mask):Counter() for k in layouts()
                       for names in CATEGORIES for name in names for mask in MASKS}
        self.targets = {k:set() for k in self.events}
        self.blocks = {k:set() for k in self.events}
        self.scored = 0
        self.n = 0

    def include(self, index, cases, flag):
        need(index == self.n and (flag is None or integer(flag, 0, 1)))
        self.n += 1
        self.scored += flag is not None
        for group, block, records in samples(cases):
            need(len(records) <= 2 and len({r[2] for r in records}) == len(records))
            need(integer(block, 0, 11))
            self.coverage[group][len(records)] += 1
            for turn, earlier, option, kind, observed, error, outcome in records:
                need(turn == 3 and option in (1, 2) and earlier in (0, option))
                need(kind in CATEGORIES[option-1][:2] if earlier else kind in CATEGORIES[option-1][2:])
                if kind.startswith(("good_", "avoided_")):
                    need(observed == error)
                for mask, revised in zip(MASKS, (error, outcome), strict=True):
                    key = (*group, kind, mask)
                    self.targets[key].add(index)
                    self.blocks[key].add(block)
                    counts = self.events[key]
                    counts["events"] += 1
                    for field, old, new in zip(("credit", "action", "forecast"), observed, revised, strict=True):
                        counts[field] += old != new
                    need(observed[0] != revised[0] or observed == revised)
                    need(observed[1] != revised[1] or observed[2] == revised[2])
                    if flag is not None:
                        p, q = observed[2], revised[2]
                        delta = (q-p)*(q+p-2000*flag)
                        need(delta == (q-1000*flag)**2 - (p-1000*flag)**2)
                        counts["gain"] += delta
                        counts["helped" if delta > 0 else "hurt" if delta < 0 else "tied"] += 1

    def exposure(self):
        need(self.n > 0 and self.scored in (0, self.n))
        output = {}
        for group, sizes in self.coverage.items():
            need(sum(sizes.values()) == 12*self.n)
            name = ".".join(map(str, group))
            output[name] = dict(zero=sizes[0], one=sizes[1], two=sizes[2])
            for mask in MASKS:
                stats = [data for key, data in self.events.items() if key[:3] == group and key[-1] == mask]
                totals = {k:sum(row[k] for row in stats) for k in ("events", "credit", "action", "forecast")}
                need(totals["events"] == sizes[1] + 2*sizes[2])
                output[name][mask] = totals
        return output

    def table(self):
        need(self.scored == self.n > 0)
        stream = io.StringIO(newline="")
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(("arm", "generation", "path", "previous", "removed", *ALL, "mean_gain"))
        for key, raw in sorted(self.events.items()):
            record = dict(raw, targets=len(self.targets[key]), blocks=len(self.blocks[key]))
            mean = round(raw["gain"]/(10**6*raw["events"]), 12) if raw["events"] else ""
            writer.writerow((*key, *(record.get(k, 0) for k in ALL), mean))
        return stream.getvalue().encode("ascii")


def verify(raw, exposure, manuscripts=230):
    reader = csv.DictReader(io.StringIO(raw.decode("ascii"), newline=""))
    need(tuple(reader.fieldnames) == ("arm", "generation", "path", "previous", "removed", *ALL, "mean_gain"))
    want = set(Counts().events)
    observed = {}
    for row in reader:
        group = row["arm"], int(row["generation"]), row["path"]
        kind, mask = row["previous"], row["removed"]
        key = (*group, kind, mask)
        need(key in want)
        want.remove(key)
        values = {name:int(row[name]) for name in ALL}
        n = values["events"]
        need(0 <= n <= manuscripts*12)
        need(0 <= values["forecast"] <= values["action"] <= values["credit"] <= n)
        need(0 <= values["targets"] <= min(manuscripts, n))
        need(0 <= values["blocks"] <= min(12, n))
        need(values["targets"] * values["blocks"] >= n)
        need(min(values[x] for x in ("helped", "hurt", "tied")) >= 0)
        need(values["helped"] + values["hurt"] == values["forecast"] == n-values["tied"])
        need(-980100*values["hurt"] <= values["gain"] <= 980100*values["helped"])
        if kind.startswith(("good_", "avoided_")) and mask == "error":
            need(values["credit"] == 0)
        if not n:
            need(row["mean_gain"] == "")
        else:
            need(float(row["mean_gain"]) == round(values["gain"]/(n*10**6), 12))
        observed[key] = values
    need(not want and len(exposure) == 33)
    for g in layouts():
        base = exposure[".".join(map(str, g))]
        need(base["zero"] + base["one"] + base["two"] == 12*manuscripts)
        for mask in MASKS:
            subset = [v for k, v in observed.items() if k[:3] == g and k[4] == mask]
            need(base[mask]["events"] == base["one"] + 2*base["two"])
            for field in ("events", "credit", "action", "forecast"):
                need(base[mask][field] == sum(v[field] for v in subset))
    for key, counts in observed.items():
        group, kind, mask = key[:3], key[3], key[4]
        source = observed[(*group, kind, "outcome")]
        for field in ("events", "targets", "blocks"):
            need(counts[field] == source[field])
            if group[0] == "matched":
                need(counts[field] == observed[("matched", 1, "J", kind, mask)][field])
                origin = "shared" if group[1] == 1 else "paired"
                need(counts[field] <= observed[(origin, *key[1:])][field])
    return len(observed)
