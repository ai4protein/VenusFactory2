"""Alternate scoring of all 60 differences. Reads actions and archived masks only."""
from literature_http import need
import read_choices as prior

REFERENCES = ("shared", "initial", "displaced5", "withheld5", "regret")
LAST = "paired5"
HISTORY = ("shared", "paired2", "paired3", "paired4", LAST)


def tally(data, truth):
    need(type(truth) is int and 0 <= truth < 2**80)
    picks = prior.extract(data)
    result = {}
    for name, entries in picks.items():
        vals = {k: sum((p & truth).bit_count() for p in positions) * (5 // len(positions))
                for k, positions in entries.items()}
        for k in ("1", "2"):
            vals["L" + k] = vals["J" + k] - vals["Z" + k]
        keep, add, back = 0, 0, 0
        for n, selected in enumerate(data["edits"][name]["judgment"][1][0]):
            menu = data["common"]["menus"][n]
            gain = [(data["common"]["picks"][i] & truth).bit_count() if i is not None else -1 for i in menu]
            if selected == 0:
                keep += int(max(gain) > gain[0])
            elif selected == 1:
                add += int(gain[1] < gain[0])
            else:
                need(selected == 2 and gain[2] >= 0)
                back += int(gain[2] < gain[0])
        vals.update(missed=16 * keep, harmful_install=16 * add, harmful_return=16 * back)
        result[name] = vals
    return result


def test_values(table):
    new, first = table[LAST], table["shared"]
    out = []
    for k in ("D", "J", "L"):
        full, draft = k + "2", k + "1"
        out.extend(new[full] - table[a][full] for a in REFERENCES)
        out.append(new[full] if k == "L" else new[draft] - first[draft])
        gain = new[full] - new[draft]
        out.extend([gain, gain - first[full] + first[draft]])
    for outcome in ("D2", "J2", "L2"):
        values = [table[h][outcome] for h in HISTORY]
        out.extend(right - left for left, right in zip(values, values[1:]))
    for category in ("missed", "harmful_install", "harmful_return"):
        for arm in ("shared", "displaced5", "withheld5"):
            out.append(table[arm][category] - new[category])
    out.extend(new["N"] - table[a]["N"] for a in REFERENCES)
    out.extend(new["N"] - new[target] for target in ("static", "latest", "greedy", "frozen", "coupled",
                                                    "cumulative", "no_review_return", "no_rank_return",
                                                    "linear", "quadratic"))
    need(len(out) == 60)
    return out
