"""Human-readable exports of all registered tests and the descriptive decision accounts."""

import csv
import io
import sys
from collections import Counter
from hashlib import sha256

import external_recount as r

METRICS = ("Y", "C", "R", "L", "H", "S", "P")
INTERVALS = ("crossed", "journals", "blocks")
STEPS = ("adapted", "learning", "approval", "native")
ACTIONS = ("keep", "install", "restore")
check = r.check


def value(n, d=r.SCALE):
    check(type(n) is int and type(d) is int and d > 0)
    return f"{n / d:.10f}"


def export(rows):
    rows = list(rows)
    check(rows and all(list(e) == list(rows[0]) for e in rows))
    s = io.StringIO(newline="")
    w = csv.DictWriter(s, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    for row in rows:
        for field in row.values():
            if type(field) is str:
                check(not field.startswith(("=", "+", "@", "\n", "\r", "\t")))
        w.writerow(row)
    return s.getvalue().encode("utf-8")


def trajectory(data):
    for arm in r.ARMS:
        for g, item in enumerate(data["history"][arm]):
            check(item["Y"] - item["C"] == item["L"] and item["Y"] - item["R"] == item["H"])
            row = {"arm": arm, "generation": g}
            for name in METRICS:
                row[name] = value(item[name])
            for name in r.NAMED:
                row[name] = value(item[name])
            yield row


def effects(stats, decision):
    for name, e in sorted(stats["effects"].items()):
        check(e["denominator"] == r.SCALE)
        row = {
            "contrast": name,
            "estimate": value(e["total"]),
            "blocks_positive": e["signs"][0],
            "journals_positive": e["signs"][1],
        }
        for group in INTERVALS:
            limits = e["intervals"][group]
            for quantile in ("lo", "hi", "adjusted"):
                row[f"{group}_{quantile}"] = value(*limits[quantile])
        row["min_omit_one_block"] = value(e["worst_without_block"], 7 * 232 * r.DEN)
        row["min_omit_one_journal"] = value(e["worst_without_journal"], 8 * 231 * r.DEN)
        row["passes_direction"] = int(e["passes"])
        row["failed_conditions"] = " | ".join(decision["reasons"][name])
        row["below_minimum"] = int(name in decision["below_resolution"])
        yield row


def checks_by_subset(cuts, stats):
    for label, pair in (
        ("prior_role", ("represented", "outside_fit_and_writing")),
        ("calendar", ("strict_year", "boundary_tie")),
    ):
        parts = [cuts[k] for k in pair]
        check(sum(v["n"] for v in parts) == 232, label)
        for k, row in stats["effects"].items():
            check(sum(p["effects"][k]["numerator"] for p in parts if p["n"]) == row["total"], label)
    for label, g in sorted(cuts.items()):
        if g["n"] == 0:
            check(g["effects"] is None)
            continue
        check(set(g["effects"]) == set(stats["effects"]))
        for k, item in sorted(g["effects"].items()):
            check(g["n"] * 8 * r.DEN == item["denominator"])
            signs = [item[tag + "_units"] for tag in ("positive", "zero", "negative")]
            check(sum(signs) == g["n"])
            yield {
                "group": label,
                "journals": g["n"],
                "contrast": k,
                "estimate": value(item["numerator"], item["denominator"]),
                "positive": signs[0],
                "zero": signs[1],
                "negative": signs[2],
            }


def gate_account(data):
    for arm in r.ARMS:
        for g, entries in enumerate(data["gate"][arm], 1):
            t = Counter(entries)
            step = data["paired"][arm][g - 1]
            check(t["gain"] == step["net"] and t["slots"] == r.N)
            check(
                step["eligible_installs"] == t["install_eligible"]
                if "eligible_installs" in step
                else t["install_eligible"] == 0
            )
            check(t["any_missed_install"] == step.get("declined_superior", 0))
            for tier in ("any", "material"):
                tag = tier + "_"
                row = {
                    "arm": arm,
                    "generation": g,
                    "threshold": tier,
                    "slots": r.N,
                    "opportunities": t["opportunities"],
                    "failed": t["forced_failed"],
                    "repeat": t["forced_repeat"],
                    "install_eligible": t["install_eligible"],
                    "return_eligible": t["return_eligible"],
                    "tied_best": t["best_tie"],
                }
                for k in ACTIONS:
                    row["chosen_" + k] = t["chosen_" + k]
                    row["suboptimal_" + k] = t[tag + "error_" + k]
                for name in (
                    "better_install",
                    "better_return",
                    "better_both",
                    "missed_install",
                    "missed_return",
                    "missed_both",
                    "harm_install",
                    "harm_restore",
                    "help_install",
                    "help_restore",
                    "errors",
                ):
                    row[name] = t[tag + name]
                for k in ("gain", "gain_install", "gain_restore", "regret"):
                    row[k] = value(t[k])
                for k in ("loss_install", "loss_restore", "regret_keep", "regret_install", "regret_restore"):
                    row[k] = value(t[tag + k])
                yield row


def shifts(data, desc):
    terms = {
        "both": "total",
        "update_first": "first_update",
        "choice_first": "first_choice",
        "interaction": "interaction",
        "update_twice": "twice_update",
        "choice_twice": "twice_choice",
    }
    for arm in r.ARMS:
        saved = desc["effects"][arm]["turn23"]
        for label, metric in zip("YCRLH", ("adapted", "cold", "rotated", "learning", "link"), strict=True):
            split = data["g2g3"][arm][label]
            row = {"arm": arm, "metric": label}
            for k, reference in terms.items():
                stored = saved[metric + "_" + reference]
                d = r.SCALE * (2 if k.endswith("_twice") else 1)
                check(split[k] == stored["numerator"] and d == stored["denominator"])
                row[k.replace("_twice", "_average")] = value(split[k], d)
            yield row
        gate = data["gate"][arm][2]
        check(saved["active"]["numerator"] == gate["gain"])
        check(saved["local_regret"]["numerator"] == gate["regret"])
        check(
            saved["offer_upside"]["numerator"] + saved["extra_return_upside"]["numerator"]
            == gate["gain"] + gate["regret"]
        )


def table_set(key):
    data = r.rebuild(key)
    check((r.HERE / "recount.json").read_bytes() == r.encoded(data))
    files = r.lineage(key)["results.lock"]["files"]

    def source(name):
        return r.read(name, files[name])

    stats = source("estimates.json")
    rows = {
        "trajectories.csv": list(trajectory(data)),
        "effects.csv": list(effects(stats, data["verdict"])),
        "gate_account.csv": list(gate_account(data)),
        "third_generation.csv": list(shifts(data, source("descriptive.json"))),
        "subsets.csv": list(checks_by_subset(source("subgroups.json"), stats)),
    }
    check([len(t) for t in rows.values()] == [15, 53, 24, 15, 265])
    return {name: export(contents) for name, contents in rows.items()}


def produce(args):
    check(len(args) == 2 and args[0] in {"--verify", "--save"} and len(args[1]) == 64)
    generated = table_set(args[1])
    if args[0] == "--save":
        check(all(not (r.HERE / name).exists() for name in generated))
    for name, raw in generated.items():
        path = r.HERE / name
        check(path.resolve() == path and not path.is_symlink())
        if args[0] == "--save":
            with path.open("xb") as f:
                f.write(raw)
        check(path.read_bytes() == raw)
        print(name, len(raw.splitlines()) - 1, sha256(raw).hexdigest())


if __name__ == "__main__":
    produce(sys.argv[1:])
