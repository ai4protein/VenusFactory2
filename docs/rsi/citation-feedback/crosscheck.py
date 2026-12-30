"""Direct check from anonymous numerical matrices, recorded programs, and released action files.

No imports from the primary experimental implementation. This checks arithmetic and
state transitions conditional on the recorded method choices and fitted coefficients.
"""

from collections import Counter

from recheck_rank import Journal, require, selected
from recheck_stack import START, check_common, check_path

ARMS = ("matched", "reassigned", "absent")
DENOMINATOR = 2304000000


def verify_subject(journals, order, index, raw, offer, common, claimed):
    """Verify all scores and stack transfers for one journal and one complete author history."""
    j = order[index]
    require(claimed["j"] == j)
    subject = journals[index]
    neighbor = journals[(index + 1) % len(order)]
    checkpoints = [common["root"], *raw["checkpoints"]]
    version = START
    direct = []
    local = []
    elsewhere = []
    for g, actions in enumerate(checkpoints):
        if g and offer[g - 1] is not None:
            version = offer[g - 1]["algorithm"]
        check_common(subject, version["approve"], actions["approval"][index])
        check_common(subject, version["approve"], actions["stale_approval"][index], True)
        val, card = subject.read(actions, index)
        direct.append(val)
        local.append(card)
        elsewhere.append(neighbor.read(actions, (index + 1) % len(order))[1])
    expected = {k: [v[k] for v in direct] for k in direct[0]}
    paths = raw["paths"]
    require(
        set(paths)
        == {
            "active",
            "stale",
            "other",
            "audit",
            "margin",
            "always",
            "no_return",
            "fixed",
            "suppressed",
        }
    )
    for label, histories in paths.items():
        active = check_path(label, histories[index], offer, elsewhere if label == "other" else local)
        target = {"other": "foreign_path", "active": "native"}.get(label, label)
        require(target not in expected)
        expected[target] = [direct[x]["adapted"] for x in active]
    expected["selectors"] = subject.control
    require(expected == claimed["series"])
    aim = []
    for g, item in enumerate(offer, 1):
        reset = raw["reset"][g - 1]
        if not item:
            require(reset is None)
            aim.append(None)
        else:
            alternate = subject.read(reset, index, True)[0]
            name = item["aim"]
            y = direct[g][name]
            aim.append([y - direct[g - 1][name], y - alternate[name]])
    require(claimed["hypotheses"] == aim)

    def result(row):
        return subject.score(selected(row[index], subject.ordinary))

    middle = list(map(result, raw["swap"]))
    shift = direct[3]["adapted"] - direct[2]["adapted"]
    require(claimed["choice_twice"] == shift + middle[0] - middle[1])
    require(claimed["update_twice"] == shift + middle[1] - middle[0])
    for role in ("keep", "install", "restore"):
        exp = raw["omissions"][role]
        costs = [direct[4]["adapted"] - result(exp[k]["actions"]) for k in ("error", "matched_count")]
        require(claimed["omissions"][role] == costs)
    return expected


def effect(row):
    # Deliberately use the independently reconstructed learning margins.
    M = row["matched"]
    out = {
        "learn/benefit": M["learning"][-1],
        "learn/link": M["link"][-1],
        "learn/link_change": M["link"][-1] - M["link"][1],
    }
    for key in ("learning", "adapted", "native", "approval"):
        prefix = ("judge/" if key in ("native", "approval") else "learn/") + key
        for g in (1, 2, 3, 4):
            out["step/" + key + "_" + str(g)] = M[key][g] - M[key][g - 1]
        out[prefix + "_root"] = M[key][-1] - M[key][0]
        out[prefix + "_change"] = M[key][-1] - M[key][1]
        for arm in ("absent", "reassigned"):
            final = M[key][-1] - row[arm][key][-1]
            first = M[key][1] - row[arm][key][1]
            out[prefix + "_change_" + arm] = final - first
            out[prefix + "_final_" + arm] = final
    for k in ("audit", "method", "ridge", "joint"):
        out["learn/selector_" + k] = M["adapted"][-1] - M["selectors"][k]
    for k in ("stale", "margin", "audit", "always", "no_return", "suppressed"):
        out["judge/authority_" + k] = M["native"][-1] - M[k][-1]
    require(len(out) == 53)
    return out


def audit(matrices, keys, beta, common, histories, read, actual, references):
    ids = common["order"]
    journals = []
    for i, j in enumerate(ids):
        controls = {name: row[i] for name, row in common["selectors"].items()}
        view = Journal(matrices[j], keys[j], beta, controls)
        require(view.solo == references["methods"][i] and view.control == references["selectors"][i])
        journals.append(view)
    require(ids == references["order"])
    sums = []
    for b in range(8):
        table = [{} for _ in ids]
        for arm in ARMS:
            files = read(b, arm)
            for i, result in enumerate(actual[b, arm]["results"]):
                table[i][arm] = verify_subject(
                    journals, ids, i, files, histories[b, arm], common, result
                )
        values = Counter()
        for row in table:
            values.update(effect(row))
        sums.append(dict(values))
    by_metric = {k: [s[k] for s in sums] for k in sums[0]}
    return dict(
        journals=len(ids),
        scored=24 * len(ids),
        block_sums=by_metric,
        denominator=8 * len(ids) * DENOMINATOR,
    )


def reconcile(verification, report):
    require(
        verification["journals"] == report["n"]
        and verification["denominator"] == report["denominator"]
    )
    require(set(report["contrasts"]) == set(verification["block_sums"]))
    for key, tally in verification["block_sums"].items():
        claimed = report["contrasts"][key]
        require(tally == claimed["blocks"] and sum(tally) == claimed["total"])
