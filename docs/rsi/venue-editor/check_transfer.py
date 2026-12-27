"""Read-only scalar verification of published anonymous transfer summaries.

Run from this directory with python -B -E -S check_transfer.py. No receipt,
individual assignment, private source or result generator is read. The replay
checks point estimates and support, not the bootstrap or provenance of labels.
"""
from collections import Counter
from hashlib import sha256
import json
from math import fsum, isfinite
from pathlib import Path

import scalar_editor


HERE = Path(__file__).resolve().parent
PATHS = range(1, 13)
AGES = range(1, 6)
ARMS = ("real", "fixed", "masked", "rotated")
UNIT = 400_000  # Sum of four signed half-period gains in billionths -> bp.
REFERENCE = dict(edit=["mul", .25, "d"], trial="a", keep=["add", "a", "b"])


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def read(name, expected=None):
    path = HERE/name
    check(path.parent == HERE and path.is_file() and not path.is_symlink(), "unknown input")
    body = path.read_bytes().replace(b"\r\n", b"\n")
    check(expected is None or sha256(body).hexdigest() == expected, "digest "+name)
    return json.loads(body)


def mean(values):
    return fsum(values)/len(values)


class Audit:
    def __init__(self):
        self.checked = 0
        self.error = 0.

    def match(self, value, recorded, field):
        if type(value) is int:
            check(type(recorded) is int and recorded == value, field)
        else:
            gap = abs(value-recorded)
            check(isfinite(gap) and gap < 1e-9, f"{field}: {value} versus {recorded}")
            self.error = max(self.error, gap)
        self.checked += 1


def offer(event):
    return event["parent"] if event["child"] is None else event["child"]


def states(history, arm, g, submitted=False):
    events = [history[f"{p}-{arm}"][g-1] for p in PATHS]
    return [offer(e) if submitted else e["installed"] for e in events]


class Replay:
    """Cache each distinct rule's integer returns per journal for one outcome."""
    def __init__(self, panel, predictor):
        self.sizes = panel["blocks"]
        self.rows = panel["statistics"][predictor]
        self.cache = {}
        check(sum(self.sizes) == len(self.rows) and min(self.sizes) > 0, "unpaired journals")

    def score(self, program):
        key = json.dumps(program, sort_keys=True, separators=(",", ":"))
        if key not in self.cache:
            totals = []
            first = 0
            for size in self.sizes:
                edit = policy = 0
                for row in self.rows[first:first+size]:
                    _, gain, _, paid = scalar_editor.evaluate(program, row)
                    edit += 2*(gain[4]+gain[5])
                    policy += paid
                first += size
                totals.append((edit, policy))
            self.cache[key] = totals
        return self.cache[key]


def support(replay, saved, audit):
    """Reference decisions repeat across paths. Count each journal only once."""
    signs = {action: Counter() for action in "RWA"}
    offset = 0
    for n in replay.sizes:
        seen = set()
        for row in replay.rows[offset:offset+n]:
            _, gains, code, _ = scalar_editor.evaluate(REFERENCE, row)
            c = gains[4]+gains[5]
            label = "positive" if c > 0 else "negative" if c < 0 else "ties"
            action = "RWA"[code]
            signs[action][label] += 1
            seen.add((action, label))
        for action, label in seen:
            signs[action][label+"_journals"] += 1
        offset += n
    reference = saved["common"]["quarter"]
    out = {}
    for action, data in signs.items():
        stored = reference["default"]["decisions"][action]
        for name in ("positive", "negative", "ties"):
            audit.match(data[name]*12, stored[name], "reference cases")
        out[action] = [data[k] for k in ("positive_journals", "negative_journals")]
        for name, value in zip(("positive_journals", "negative_journals"), out[action]):
            audit.match(value, stored[name], "reference journals")
    audit.match(min(map(min, out.values())), reference["support"], "support minimum")
    return out


def trajectories(replay, history, saved, audit, flags=None, inference=None):
    sizes = replay.sizes
    report = {"support_positive_negative_journals": support(replay, saved, audit)}
    means = {}
    if flags is not None:
        check(len(flags) == len(sizes) and all(type(f) is bool for f in flags), "venue history")
        prior = {}
        for fresh, name in enumerate(("previous", "fresh")):
            selected = [n for n, flag in zip(sizes, flags) if flag == fresh]
            prior[name] = dict(journals=len(selected), blocks=sum(selected), means={})
        report["prior_venues"] = prior
    for arm in ARMS:
        for submitted in (False, True):
            kind = "offered" if submitted else "installed"
            for g in AGES:
                key = f"{arm}/{kind}/G{g}"
                bank = [replay.score(p) for p in states(history, arm, g, submitted)]
                values = {}
                for i, axis in enumerate(("edit", "policy")):
                    actual = saved["trajectory"][key][axis]
                    by_path = [mean([r[i]/(UNIT*n) for r, n in zip(path, sizes)]) for path in bank]
                    by_paper = sum(r[i] for path in bank for r in path)/(12*UNIT*sum(sizes))
                    values[axis] = mean(by_path)
                    audit.match(values[axis], actual["mean"], key+" "+axis)
                    audit.match(by_paper, actual["per_paper"], key+" per paper")
                    for x, y in zip(by_path, actual["per_path"], strict=True):
                        audit.match(x, y, key+" per path")
                    if flags is not None and not submitted:
                        weighted = 0.
                        for fresh, part in enumerate(("previous", "fresh")):
                            group = prior[part]
                            subtotal = mean([r[i]/(UNIT*n) for path in bank
                                             for r, n, flag in zip(path, sizes, flags)
                                             if flag == fresh])
                            group["means"].setdefault(f"{arm}/G{g}", {})[axis] = subtotal
                            weighted += subtotal*group["journals"]
                        audit.match(weighted/len(sizes), actual["mean"], "subgroup identity")
                means[arm, kind, g] = values
    for kind in ("installed", "offered"):
        report[kind] = {axis: [means["real", kind, g][axis] for g in AGES]
                        for axis in ("edit", "policy")}
    report["G5"] = {a: means[a, "installed", 5] for a in ARMS}
    if inference is not None:
        for axis in ("edit", "policy"):
            x, y = report["installed"][axis], report["offered"][axis]
            delta = {f"G{g}-G{g-1}": x[g-1]-x[g-2] for g in range(2, 6)}
            delta.update({"G5-G1": x[4]-x[0], "G5-G3": x[4]-x[2],
                          "offered_G5-G1": y[4]-y[0], "offered_G5-G3": y[4]-y[2],
                          "acceleration": (x[4]-2*x[2]+x[0])/2, "G5-zero": x[4]})
            for arm in ARMS[1:]:
                delta["G5-"+arm] = x[4]-means[arm, "installed", 5][axis]
            for key, value in delta.items():
                audit.match(value, inference["contrasts"][axis+"/"+key]["mean"], key)
    return report


def bank(history, adjusted, title):
    """Form 48 submissions in natural order, keeping failures as zero credit."""
    grouped = {}
    for p in PATHS:
        grouped[p] = []
        for event in history[f"{p}-real"][1:]:
            if event["child"] is None:
                grouped[p].append(None)
                continue
            values = []
            for replay in (adjusted, title):
                old = replay.score(event["parent"])
                new = replay.score(event["child"])
                values.append([(b[1]-a[1])/(4*n) for a, b, n in zip(old, new, replay.sizes)])
            grouped[p].append([(a+b)/2 for a, b in zip(*values)])
    return grouped


def vote_mean(values):
    """Match a binary64 pairwise reduction for a single journal or width 12."""
    if len(values) == 1:
        return round(values[0])
    check(8 <= len(values) < 16, "vote width")
    a, b, c, d, e, f, g, h = values[:8]
    total = ((a+b)+(c+d))+((e+f)+(g+h))
    for x in values[8:]:
        total += x
    return round(total/len(values))


def outer(history, offers, n_journals, width, saved, audit, inference=None):
    groups, spare = divmod(n_journals, 6*width)
    failed = sum(v is None for panel in offers.values() for v in panel)
    n = 12*44*groups
    for key, count in dict(width=width, groups=groups, trailing_journals=spare, offers=48,
                           failed=failed, paired_per_path=44).items():
        audit.match(count, saved[key], "outer "+key)
    gates = {f"{a}/G{g}": states(history, a, g)
             for a in ("real", "rotated", "masked") for g in AGES}
    gates["default"] = [REFERENCE]*12
    check(gates.keys() == saved["by_gate"].keys(), "outer gate coverage")
    scores, diagnostic = {}, {}
    trials = []
    for donor in PATHS:
        for values in offers[donor]:
            if values is not None:
                for j in range(groups):
                    i = j*width*6
                    v = [vote_mean(values[k:k+width]) for k in range(i, i+6*width, width)]
                    trials.append((donor, j, v))
    for key, rules in gates.items():
        recorded = saved["by_gate"][key]
        stats = {a: Counter(positive=0, negative=0, ties=0) for a in "RWA"}
        terminal = dict.fromkeys("RWA", 0)
        branch_regret = dict.fromkeys("RWA", 0)
        support_sets = {(a, s): set() for a in "RWA" for s in ("positive", "negative")}
        paid = regret = forced = always = valid = 0
        for path, rule in enumerate(rules, 1):
            for donor, j, values in trials:
                if donor == path:
                    continue
                code = scalar_editor.decide(rule, values[:2], values[2:4])
                action = "RWA"[code]
                b, c = sum(values[2:4]), sum(values[4:])
                actual = (0, b, b+c)[code]
                paid += actual
                regret += max(0, b, b+c)-actual
                branch_regret[action] += max(0, b, b+c)-actual
                if (c < 0 and code == 2) or (c > 0 and code != 2):
                    terminal[action] += 2*abs(c)
                forced += b+c if code else 0
                always += b+c
                valid += 1
                sign = "positive" if c > 0 else "negative" if c < 0 else "ties"
                stats[action][sign] += 1
                if c:
                    support_sets[action, sign].add(j)
        denom = UNIT*n
        audit.match(valid, recorded["cases"], "outer valid")
        audit.match(n, recorded["score_denominator"], "outer denominator")
        check(valid == n-failed*11*groups, "missing donor weighting")
        scores[key] = paid/denom
        for field, number in (("decision", paid), ("regret", regret), ("always", always),
                              ("no_withdrawal", forced), ("withdrawal_contribution", paid-forced)):
            audit.match(number/denom, recorded[field], key+" "+field)
        for action, signs in stats.items():
            row = recorded["decisions"][action]
            audit.match(sum(signs.values()), row["total"], key+" branch")
            audit.match(terminal[action]/denom, row["terminal_loss"], key+" terminal loss")
            audit.match(branch_regret[action]/denom, row["regret"], key+" two-period loss")
            audit.match(signs["negative" if action == "A" else "positive"]/n,
                        row["error_share_all"], key+" terminal error frequency")
            for field in ("positive", "negative", "ties"):
                audit.match(signs[field], row[field], key+" "+field)
                if field != "ties":
                    audit.match(len(support_sets[action, field]), row[field+"_journals"], key+" coverage")
        if key in ("real/G1", "real/G5"):
            diagnostic[key] = dict(policy=paid/denom, regret=regret/denom, signs=stats,
                                   terminal_loss={a: x/denom for a, x in terminal.items()},
                                   always=always/denom, withdrawal=(paid-forced)/denom)
    gains = [scores[f"real/G{g}"] for g in AGES]
    differences = {"G5-G1": gains[4]-gains[0], "G5-G3": gains[4]-gains[2],
                   "G5-default": gains[4]-scores["default"],
                   "G5-masked": gains[4]-scores["masked/G5"],
                   "G5-rotated": gains[4]-scores["rotated/G5"],
                   "withdraw": diagnostic["real/G5"]["withdrawal"],
                   "always_admit": gains[4]-diagnostic["real/G5"]["always"],
                   "acceleration": (gains[4]-2*gains[2]+gains[0])/2, "zero": gains[4]}
    for a in "RWA":
        differences["terminal_"+a] = (diagnostic["real/G1"]["terminal_loss"][a] -
                                      diagnostic["real/G5"]["terminal_loss"][a])
    for g in range(2, 6):
        differences[f"G{g}-G{g-1}"] = gains[g-1]-gains[g-2]
    check(differences.keys() == saved["means"].keys(), "outer contrast coverage")
    for field, value in differences.items():
        audit.match(value, saved["means"][field], "outer "+field)
        if inference is not None:
            audit.match(value, inference["contrasts"][field]["mean"], "outer inference "+field)
    return dict(groups=groups, width=width, trailing=spare, valid=valid, denominator=n,
                failed=failed, real=gains, diagnostics=diagnostic, differences=differences)


def verify():
    sealed = read("sealed.json")
    history = read("ledger.json", sealed["ledger.json"])["history"]
    plan = read("registration.json", sealed["registration.json"])
    def registered(filename):
        return read(filename, plan["sources"]["docs/rsi/venue-editor/"+filename])
    flags, roster = registered("freshness.json"), registered("roster.json")
    manifest = read("assessment.json")
    campaign = read("campaign.json", manifest["campaign"])
    check(read("sealed.json", campaign["accounting"]["seal_sha256"]) == sealed, "campaign seal")
    report = {}
    checks = Audit()
    for fold in ("one", "two"):
        panels = [read(f"{fold}-{i}.json", manifest["panels"][f"{fold}-{i}.json"]["sha256"])
                  for i in (0, 1)]
        counts = panels[0]["blocks"]
        check(counts == panels[1]["blocks"], "journal blocks changed")
        for key, value in {"journals": len(counts), "blocks": sum(counts), "n": sum(counts)*24,
                           "fresh": sum(flags[fold]), "prior_training": len(counts)-sum(flags[fold])}.items():
            checks.match(value, roster[fold][key], fold+" "+key)
        published = read(f"results-{fold}.json")
        adjusted, title = (Replay(panels[0], name) for name in ("adjusted", "title"))
        descriptor = Replay(panels[1], "adjusted")
        item = report[fold] = {}
        item["primary"] = trajectories(adjusted, history, published["primary"], checks,
                                       flags[fold], published["inference"])
        for key, replay in (("title", title), ("descriptor", descriptor)):
            item[key] = trajectories(replay, history, published[key], checks)
        offers = bank(history, adjusted, title)
        item["outer"] = outer(history, offers, len(counts), 1, published["outer"],
                              checks, published["outer_inference"])
        item["outer_full_width"] = outer(history, offers, len(counts), roster["dev"]["journals"]//30,
                                         published["outer_full_width"], checks)
    return dict(verified=True, checked_values=checks.checked, max_abs_difference=checks.error,
                units="basis points", bootstrap_recomputed=False,
                prior_venues_check="Recomputed from registered flags and reconciled to pooled means",
                assessments=report)


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2, sort_keys=True, allow_nan=False))
