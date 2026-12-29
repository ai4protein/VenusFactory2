"""Descriptive changes for every submitted expression, including uninstalled drafts."""

from collections import Counter
from eval_scores import DEN, SLOTS, menu_outcome, items
from transport import need
from trial import ACTION, INITIAL

ROLES = {"decline": 0, "install": 1, "restore": 2}
NAMES = ("incoming", "submitted", "reset")


def metric(scores, key):
    if key == "learning":
        return scores["adapted"] - scores["cold"]
    if key == "link":
        return scores["adapted"] - scores["rotated"]
    return scores[key]


def step(scored, g):
    return {key: v[g] for key, v in scored["scores"].items()}


def aim_value(aim, scores, picks, rewards):
    if aim in ROLES:
        return -sum(
            max(values) - values[a]
            for a, values in zip(picks, rewards, strict=True)
            if a == ROLES[aim]
        )
    need(aim in ("adapted", "learning", "approval"))
    return metric(scores, aim)


class Claims:
    def __init__(self, histories):
        self.writers = histories
        self.summary = {}

    def add(self, b, a, book, archive, scored):
        writer = self.writers[b, a]
        previous = 0
        for g, (offer, aim, lever) in enumerate(
            zip(writer.offers, writer.aims, writer.levers, strict=True), 1
        ):
            stats = self.summary.setdefault((b, a, g), Counter())
            stats["journals"] += 1
            r = archive["reset"][g - 1]
            role = archive["paths"]["active"][g - 1][2]
            stats["native_" + role] += 1
            need((r is None) == (offer is None) == (aim is None) == (lever is None))
            if offer is None:
                need(scored["reset"][g - 1] is None and role == "failed")
                continue
            incoming = step(scored, previous)
            current = step(scored, g)
            counter = scored["reset"][g - 1]
            selected = archive["choices"]["adapted"]
            groups = []
            for name, values, code in zip(
                NAMES,
                (incoming, current, counter),
                (selected[previous], selected[g], r["adapted"]),
                strict=True,
            ):
                picks = items(code)
                value = aim_value(aim, values, picks, book.unit_values("adapted"))
                groups.append(value)
                stats[name] += value
                for idx, tag in enumerate(ACTION):
                    stats[name + "_" + tag] += picks.count(idx)
            start, new, reset = groups
            for name, diff in (("gain", new - start), ("isolated", new - reset)):
                stats[name] += diff
                stats[name + "_wins"] += int(diff > 0)
                stats[name + "_ties"] += int(diff == 0)
            previous = g

    def report(self, n):
        records = []
        for (b, a, g), c in sorted(self.summary.items()):
            author = self.writers[b, a]
            offer = author.offers[g - 1]
            aim = author.aims[g - 1]
            lever = author.levers[g - 1]
            prefix = dict(block=b, arm=a, generation=g, aim=aim, lever=lever)
            need(c["journals"] == n)
            if offer is None:
                records.append(dict(**prefix, valid=False, statistics=dict(c)))
                continue
            latest = next((p for p in reversed(author.offers[: g - 1]) if p is not None), INITIAL)
            changed = offer.export()[lever] != latest.export()[lever]
            if not changed:
                need(c["isolated"] == 0 and c["isolated_ties"] == n)
            for name in NAMES:
                need(sum(c[name + "_" + tag] for tag in ACTION) == SLOTS * n)
            records.append(
                dict(
                    **prefix,
                    valid=True,
                    denominator=DEN * n,
                    action_denominator=SLOTS * n,
                    changed=changed,
                    statistics=dict(c),
                    direction_supported=c["gain"] > 0 and c["isolated"] > 0,
                )
            )
        return records


def split(old, update, choice, new):
    """Contributions use twice the original denominator to retain half-unit effects."""
    update_alone = update - old
    choice_alone = choice - old
    interaction = new - update - choice + old
    x = 2 * update_alone + interaction
    y = 2 * choice_alone + interaction
    need(x + y == 2 * (new - old))
    return dict(
        total=new - old,
        first_update=update_alone,
        first_choice=choice_alone,
        interaction=interaction,
        twice_update=x,
        twice_choice=y,
    )


def two_to_three(scored, archive):
    old = step(scored, 2)
    new = step(scored, 3)
    swap = scored["hybrid"]
    values = {}
    for k in ("adapted", "cold", "rotated", "learning", "link"):
        attribution = split(
            metric(old, k),
            metric(swap["update3_choice2"], k),
            metric(swap["update2_choice3"], k),
            metric(new, k),
        )
        values.update({k + "_" + key: v for key, v in attribution.items()})
    utility = scored["scores"]["adapted"]
    active = scored["paths"]["active"]
    gate = archive["paths"]["active"][2]
    action, eligible = menu_outcome(3, gate, utility)
    need(eligible[0] == active[2] and eligible[action] == active[3])
    frontier = max(eligible.values())
    install = eligible.get(1, active[2])
    prior = eligible.get(2, active[2])
    values.update(
        approval=new["approval"] - old["approval"],
        active=active[3] - active[2],
        offered_if_legal=install - active[2],
        predecessor_if_legal=prior - active[2],
        offer_upside=max(0, install - active[2]),
        extra_return_upside=frontier - max(install, active[2]),
        local_regret=frontier - active[3],
        prior_active_minus_draft=active[2] - utility[2],
        after_active_minus_draft=active[3] - utility[3],
        forced_judge_turn3=scored["pair23"][0][1] - scored["pair23"][0][0],
        forced_judge_turn4=scored["pair23"][1][1] - scored["pair23"][1][0],
    )
    need(
        values["active"]
        == values["offer_upside"] + values["extra_return_upside"] - values["local_regret"]
    )
    need(
        values["active"]
        == values["adapted_total"]
        + values["after_active_minus_draft"]
        - values["prior_active_minus_draft"]
    )
    need(values["learning_total"] == values["adapted_total"] - values["cold_total"])
    return values


def changes(scored):
    levels = dict(scored["scores"])
    y = levels["adapted"]
    for k, control in (("learning", "cold"), ("link", "rotated")):
        levels[k] = [u - v for u, v in zip(y, levels[control], strict=True)]
    levels.update({"path_" + name: series for name, series in scored["paths"].items()})
    out = {}
    for name, series in levels.items():
        for g, value in enumerate(series):
            out[f"{name}/g{g}"] = value
            if g:
                out[f"{name}/step{g}"] = value - series[g - 1]
    return out


def ablation(scored):
    g4 = scored["scores"]["adapted"][4]
    out = {}
    for action, (drop, control) in scored["omitted"].items():
        out[action + "_full_minus_targeted"] = g4 - drop
        out[action + "_full_minus_hash"] = g4 - control
        out[action + "_hash_minus_targeted"] = control - drop
    return out


def transfer(scored, arm):
    values = {}
    fifth = scored["fifth"]
    if fifth is None:
        return values
    for mode, trial in fifth.items():
        actor = trial["actor"]
        keep = trial["controls"]["fixed"]
        prefix = mode + "/"
        values[prefix + "native"] = trial["native"] - keep
        for judge, (g3, g4) in trial["forced"].items():
            key = prefix + judge
            values[key + "_difference"] = g4 - g3
            values[key + "_vs_native"] = g4 - trial["native"]
            if judge == arm:
                values[prefix + "authority"] = (g4 - g3) * int(actor == 4)
        for key, v in trial["controls"].items():
            values[prefix + "vs_" + key] = trial["native"] - v
    return values


def isolation(all_scores):
    """Separate the reviewer's source from the cohort that supplied the assessed proposal."""
    out = {}
    for mode in ("fresh", "origin", "other"):
        for reviewer in all_scores:
            changes = {}
            for source, record in all_scores.items():
                g3, g4 = record["fifth"][mode]["forced"][reviewer]
                changes[source] = g4 - g3
            name = mode + "/" + reviewer
            out[name + "_own"] = changes[reviewer]
            out[name + "_sum_others"] = sum(changes.values()) - changes[reviewer]
            out[name + "_sum_all"] = sum(changes.values())
    return out
