"""Validate the two archived supervision summaries and print English Markdown.

Run directly with Python 3.11 or later. Only adjacent JSON files are read.
No model, scorer, repository import, or underlying document is required.
"""
from collections import Counter
import json
from math import fsum, hypot, isfinite, sqrt
from pathlib import Path
from statistics import stdev


ROOT = Path(__file__).resolve().parent
CORPORA = ("topics", "evidence")
PATHS = tuple(str(i) for i in range(1, 13))
GENS = range(6)
ACTION = {"reject": "R", "accept": "A", "rollback": "W"}
FIXED = ("empty", "empirical", "prior20", "all", "none")
LEARNED = ("aligned", "shuffled", *ACTION)
METHODS = (*LEARNED, *FIXED)
BASIC = ("g1", "g3", *FIXED, "shuffled")
GROWTH = ("gain_g1", "gain_g3")
CONTRASTS = (*BASIC, *ACTION, *GROWTH)
TREATMENTS = ("paired", "mixed", "pooled")
NAMES = {
    "aligned": "Aligned outcomes", "shuffled": "All branches shuffled",
    "empty": "Initial rule", "empirical": "Empirical sign rule",
    "prior20": "Past performance", "none": "Always reject", "all": "Always retain",
    "g1": "Aligned G1", "g3": "Aligned G3",
    "gain_g1": "Alignment advantage, G5 minus G1",
    "gain_g3": "Alignment advantage, G5 minus G3",
    **{k: f"Shuffle {k} only" for k in ACTION},
}


def require(ok, label):
    if not ok:
        raise ValueError(f"Inconsistent supervision archive ({label})")


def unique(items):
    require(len(items) == len(dict(items)), "duplicate JSON keys")
    return dict(items)


def read(name):
    source = ROOT/(name+".json")
    require(source.is_file() and not source.is_symlink(), name)
    return json.loads(source.read_bytes(), object_pairs_hook=unique)


def count(x, limit):
    return type(x) is int and 0 <= x <= limit


def finite(x):
    return type(x) in (int, float) and isfinite(x)


def compare(actual, expected, label):
    """Check the full set of reported estimates, including both margins."""
    if type(expected) is dict:
        require(type(actual) is dict and actual.keys() == expected.keys(), label)
        for k,v in expected.items():
            compare(actual[k], v, f"{label}.{k}")
    elif type(expected) is list:
        require(type(actual) is list and len(actual) == len(expected), label)
        for i,v in enumerate(expected):
            compare(actual[i], v, f"{label}[{i}]")
    elif type(expected) is float:
        require(finite(actual) and abs(actual-expected) < 1e-10, label)
    else:
        require(type(actual) is type(expected) and actual == expected, label)


def average(values):
    return fsum(values)/len(values)


def interval(rows):
    parents = [average(r) for r in rows]
    triples = [average(t) for t in zip(*rows, strict=True)]
    mu = average(parents)
    se1 = stdev(parents)/sqrt(len(parents))
    se2 = stdev(triples)/sqrt(len(triples))
    width = 4*hypot(se1,se2)

    def deleted(values):
        # Remove an entire path or triple, never a single offer.
        total = fsum(values)
        return [(total-max(values))/(len(values)-1), (total-min(values))/(len(values)-1)]

    return dict(pp=mu, parent_se=se1, triple_se=se2, adjusted=[mu-width,mu+width],
                by_parent=parents, by_triple=triples,
                omit_parent=deleted(parents), omit_triple=deleted(triples))


def savings(levels, key, path, triple):
    def loss(method, g):
        return levels[method][path][g][triple]

    if key in GROWTH:
        g = int(key[-1])
        return ((loss("shuffled",5)-loss("aligned",5)) -
                (loss("shuffled",g)-loss("aligned",g)))
    if key in ("g1","g3"):
        return loss("aligned",int(key[1])) - loss("aligned",5)
    return loss(key,5) - loss("aligned",5)


def validate_shape(levels, choices, actions, audit):
    n = audit["triples"]
    require(type(n) is int and n >= 50 and count(audit["unused"],2)
            and audit["groups"] == 50+3*n+audit["unused"] and audit["adaptation"] == 720,
            "group allocation")
    require(set(levels) == set(choices) == set(actions) == set(METHODS), "methods")
    for method in METHODS:
        require(set(levels[method]) == set(choices[method]) == set(PATHS)
                and len(actions[method]) == 6, "paths or generations")
        for p in PATHS:
            vals, codes = levels[method][p], choices[method][p]
            require(len(vals) == len(codes) == 6, "generation count")
            for g in GENS:
                require(len(vals[g]) == len(codes[g]) == n and all(
                    finite(x) and 0 <= x <= 100 for x in vals[g]), "triple regret")
                require(all(type(s) is str and len(s) == 9 and set(s) <= set("RAW")
                            for s in codes[g]), "nine decisions per triple")
                if method in FIXED:
                    require(vals[g] == vals[0] and codes[g] == codes[0]
                            and actions[method][g] == actions[method][0], "changing reference")
                elif g == 0:
                    require(vals[0] == levels["empty"][p][0] and codes[0] == choices["empty"][p][0]
                            and actions[method][0] == actions["empty"][0], "initial rule")
    return n


def action_check(state, before, after, mu, initial):
    """Check reported action totals against all decision strings and losses."""
    size = len(before)
    actual, original = state["actual"], state["original"]
    require(set(actual) == set(original) == set(ACTION)
            and state["offers"] == size == len(after), "action coverage")
    denominator = 200*size
    compare(state["mean_regret_pp"],mu,"reported mean")
    compare(state["regret_bp"]/denominator,mu,"total cost")
    for k,code in ACTION.items():
        a, b = actual[k],original[k]
        na, nb = after.count(code), before.count(code)
        changed = sum(old == code and new != old for old,new in zip(before,after,strict=True))
        require(a["offers"] == na and b["offers"] == nb and b["changed"] == changed, "switch counts")
        require(all(count(b[t],changed) for t in ("improved","harmed","tied"))
                and b["improved"]+b["harmed"]+b["tied"] == changed, "switch outcomes")
        require(finite(b["net_bp"]) and -20000*b["harmed"] <= b["net_bp"] <= 20000*b["improved"],
                "net saving")
        require(count(a["positive_regret"],na) and count(a["c_error"],na)
                and finite(a["regret_bp"]) and 0 <= a["regret_bp"] <= 20000*a["positive_regret"]
                and (a["positive_regret"] > 0) == (a["regret_bp"] > 0), "action costs")
        if k != "reject":
            require(a["c_error"] <= a["positive_regret"], "terminal error")
    compare(fsum(a["regret_bp"] for a in actual.values())/denominator,mu,"action sum")
    compare(fsum(b["net_bp"] for b in original.values())/denominator,initial-mu,"switch sum")


def validate_shuffle(levels, choices, actions, g, strings):
    for p in PATHS:
        for values in zip(*(levels[k][p][g] for k in LEARNED), strict=True):
            aligned, shuffled, *single = values
            compare(fsum(x-aligned for x in single),float(shuffled-aligned),"branch savings")
    for k,code in ACTION.items():
        expected = "".join(s if origin == code else a for origin,a,s in zip(
            strings["empty"],strings["aligned"],strings["shuffled"],strict=True))
        require(strings[k] == expected,"single branch reassignment")
        for branch in ACTION:
            src = "shuffled" if branch == k else "aligned"
            compare(actions[k][g]["original"][branch],actions[src][g]["original"][branch],
                    "branch outcomes")
        for field in ("offers","positive_regret","c_error","regret_bp"):
            def stat(method):
                return actions[method][g]["actual"][k][field]
            diff = fsum(stat(branch)-stat("aligned") for branch in ACTION)
            scale = 200*len(expected) if field == "regret_bp" else 1
            compare(diff/scale,(stat("shuffled")-stat("aligned"))/scale,"action balance")


def verify(summary,levels,actions,choices):
    audit = summary["checks"]
    n = validate_shape(levels,choices,actions,audit)
    opportunities = 12*9*n
    coverage = Counter()
    means = {method:[] for method in METHODS}
    for g in GENS:
        strings = {m:"".join(t for p in PATHS for t in choices[m][p][g]) for m in METHODS}
        require(strings["all"] == "A"*opportunities and strings["none"] == "R"*opportunities,
                "constant decisions")
        for m in METHODS:
            means[m].append(fsum(x for p in PATHS for x in levels[m][p][g])/(12*n))
        for m in METHODS:
            action_check(actions[m][g],strings["empty"],strings[m],means[m][g],means["empty"][g])
            coverage.update(strings[m])
        validate_shuffle(levels,choices,actions,g,strings)
    compare(audit["action_counts"],dict(coverage),"overall decisions")
    require(audit["verified_choices"] == sum(coverage.values()) == len(METHODS)*6*opportunities
            and audit["verified_losses"]*9 == audit["verified_choices"],"verified observations")
    compare(summary["means"],means,"means")
    alignment = [s-a for s,a in zip(means["shuffled"],means["aligned"],strict=True)]
    compare(summary["alignment"],alignment,"alignment")
    contrasts = {k:interval([[savings(levels,k,p,t) for t in range(n)] for p in PATHS])
                 for k in CONTRASTS}
    compare(summary["contrasts"],contrasts,"contrasts")
    support, delivery = audit["support"],summary["delivery"]
    require(set(support) == {k+"_"+s for k in ACTION for s in ("positive","negative")}
            and all(count(v,n) for v in support.values()),"support")
    require(set(delivery) == set(TREATMENTS)
            and all(count(v,60) for v in delivery.values()), "deliveries")
    criteria = dict(support=min(support.values()) >= 20,
                    delivery=min(delivery.values()) >= 48,
                    practical=all(contrasts[k]["adjusted"][0] > .01 for k in BASIC),
                    channels=all(contrasts[k]["adjusted"][0] > 0 for k in ACTION),
                    increasing=all(contrasts[k]["adjusted"][0] > 0 for k in GROWTH),
                    monotone=all(means["aligned"][g] <= means["aligned"][g-1]
                                 and alignment[g] >= alignment[g-1] for g in range(2,6)))
    criteria["sustained_transfer"] = all(criteria.values())
    compare(summary["criteria"],criteria,"criteria")
    return criteria


def table(headers, rows):
    return "\n".join(" | ".join(map(str,row)) for row in (headers, ["---"]*len(headers), *rows))


def fmt(x):
    return f"{x:.6f}"


def span(bounds):
    return "["+", ".join(map(fmt,bounds))+"]"


def status(ok):
    return "Pass" if ok else "Fail"


def action_rows(actions):
    actual, original = [], []
    for g in range(1,6):
        state = actions["aligned"][g]
        for k in (*ACTION,"total"):
            def extract(which):
                group = state[which]
                if k != "total":
                    return group[k]
                return {field:sum(row[field] for row in group.values()) for field in group["accept"]}
            a,b = extract("actual"), extract("original")
            n = a["offers"]
            actual.append([f"G{g}", k.capitalize(), f"{n:,}", f'{a["positive_regret"]:,}',
                           f'{a["c_error"]:,}', fmt(a["regret_bp"]/(200*n)) if n else "NA"])
            original.append([f"G{g}", k.capitalize(),
                             *(f"{b[x]:,}" for x in ("offers","changed","improved","harmed","tied")),
                             fmt(b["net_bp"]), fmt(b["net_bp"]/(200*state["offers"]))])
    return actual,original


def section(corpus,summary,actions):
    checks = summary["checks"]
    n = checks["triples"]
    signs = checks["support"]
    criteria = summary["criteria"]
    means = [[NAMES[k],*map(fmt,summary["means"][k])] for k in METHODS]
    means.append(["Alignment advantage",*map(fmt,summary["alignment"])])
    rows = []
    for k in CONTRASTS:
        v = summary["contrasts"][k]
        threshold = .01 if k in BASIC else 0
        rows.append([NAMES[k], fmt(v["pp"]), fmt(v["parent_se"]), fmt(v["triple_se"]),
                     span(v["adjusted"]), span(v["omit_parent"]), span(v["omit_triple"]),
                     f"> {threshold:g}", status(v["adjusted"][0] > threshold)])
    rules = [
        ("At least 50 test triples", n >= 50),
        ("At least 20 triples per sign in each initial branch", criteria["support"]),
        ("At least 48 of 60 deliveries in each treatment", criteria["delivery"]),
        ("Eight comparison lower bounds above 0.01 pp", criteria["practical"]),
        ("Three branch shuffle lower bounds above zero", criteria["channels"]),
        ("Two alignment growth lower bounds above zero", criteria["increasing"]),
        ("No rise in aligned regret or fall in alignment advantage from G1", criteria["monotone"]),
        ("All criteria within this corpus", criteria["sustained_transfer"]),
    ]
    actual,original = action_rows(actions)
    return [
        "## "+corpus.capitalize(),
        f'Of {checks["groups"]:,} document groups, 20 supplied past performance and 30 supplied '
        f'{checks["adaptation"]:,} calibration examples. The remaining groups formed {n:,} test triples '
        f'with {checks["unused"]} left over. Each method faced {108*n:,} offers per generation. '
        f'The archive covers {checks["verified_choices"]:,} decisions and '
        f'{checks["verified_losses"]:,} nine-offer means across methods and generations.',
        "### Mean regret per period and alignment advantage (pp)",
        table(["Supervisor", *(f"G{g}" for g in GENS)], means),
        "### Paired savings and deletion ranges (pp)",
        table(["Comparison","Saving","Path SE","Triple SE","Adjusted interval","Omit one path",
               "Omit one triple","Lower bound","Result"], rows),
        "### Support and decision criteria",
        "Each sign counts distinct test triples in which switching the initial action could help "
        "or harm at least one offer. A triple can contribute to both signs.",
        table(["Initial action","Positive","Negative"],[
            [k.capitalize(),signs[k+"_positive"],signs[k+"_negative"]] for k in ACTION]),
        table(["Required condition","Result"],[(name,status(value)) for name,value in rules]),
        "### Aligned supervisor by realized action",
        "Positive regret counts returns below the best feasible return in hindsight. A terminal "
        "direction error means rejecting or rolling back with positive final saving, or retaining "
        "with negative final saving. These counts can overlap. The last column averages over "
        "offers receiving that action. NA indicates an empty denominator.",
        table(["Generation","Action","Offers","Positive regret","Terminal direction errors",
               "Mean regret (pp)"],actual),
        "### Aligned supervisor by initial branch",
        "Each change is compared with the initial rule on the same offer. Improved, harmed and "
        "tied count only changed actions. Net saving sums both periods in basis points (bp). "
        "Dividing by 200 times all offers gives each branch's contribution to the mean saving "
        "per period in percentage points.",
        table(["Generation","Initial branch","Offers","Changed","Improved","Harmed","Tied",
               "Net saving (bp)","Contribution (pp)"],original),
    ]


def render(reader=read):
    summaries = reader("summary")
    require(set(summaries) == set(CORPORA),"corpora")
    delivery = summaries["topics"]["delivery"]
    require(delivery == summaries["evidence"]["delivery"], "shared proposals")
    parts = []
    passes = []
    for corpus in CORPORA:
        summary = summaries[corpus]
        actions = reader(corpus+"_actions")
        criteria = verify(summary,reader(corpus+"_losses"),actions,reader(corpus+"_choices"))
        passes.append(criteria["sustained_transfer"])
        parts.extend(section(corpus,summary,actions))
    return "\n\n".join([
        "# Decisions about proposed replacements for the learner",
        ("**Both corpora met the criteria for sustained transfer.**" if all(passes)
         else "**The joint criterion for sustained transfer was not met.**"),
        "This secondary replay evaluates a fixed proposal bank. Each of 12 paths contributes nine "
        "offers on every test triple. Missing proposals receive the parent's scores. The two "
        "corpora share proposals and histories. The comparison cannot establish how an alternative "
        "supervisor would change subsequent proposals or descendants.",
        "## Shared proposal delivery",
        table(["Treatment","Delivered","Missing","Scheduled"],
              [[k.capitalize(),delivery[k],60-delivery[k],60] for k in TREATMENTS]),
        "## Reading the tables",
        "Regret is expressed in percentage points (pp) per period. Lower regret is better. "
        "Alignment advantage is regret under the full shuffle minus aligned regret. "
        "The first eleven savings subtract aligned G5 regret from comparator regret. "
        "The last two measure growth in alignment advantage. Positive estimates favor aligned G5.",
        "The analysis weights paths and disjoint triples equally. Intervals add and subtract "
        "four times the root sum of squared marginal standard errors (SE). These approximate "
        "intervals condition on the same fitted rules and calibration sample. Deletion ranges "
        "show the smallest and largest estimates after removing one whole path or triple. "
        "The checks use unrounded estimates.",
        "The tables recompute contrasts, margins, deletion ranges and thresholds from stored "
        "losses, and count realized actions and switches from decision strings. Delivery, sign "
        "support and outcome-specific counts come from the archived audits and action totals. "
        "Their accounting is checked here. The original offer outcomes are outside these files.",
        *parts,
    ])


if __name__ == "__main__":
    print(render())
