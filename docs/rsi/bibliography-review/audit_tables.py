"""Produce tidy tables from a validated numerical record. No service access."""
import csv
from io import StringIO
from pathlib import Path
import sys

import calibration_review as calibration
import decisions
import episodes as e
import evidence
import learning as l
import scientist_replay as scientist
import writing as w
from release import data
from tally import digest, need, protect, wire


def movement(detail, slots):
    def hits(x):
        return e.divide(x*slots, e.PRICE) if x is not None else None

    values = detail or dict(action=None, prefix=[None]*4, costs=[None]*6, realized=None)
    return dict(stage_slots=slots,
                decision=e.ACTIONS[values["action"]] if detail else None,
                **dict(zip(("preliminary","trial","monitor","follow_up"),
                           map(hits, values["prefix"]), strict=True)),
                **dict(zip(e.LOSSES, map(hits, values["costs"]), strict=True)),
                realized=hits(values["realized"]))


def study(items):
    """One copy of shared G1. Never pool across branches as independent reviews."""
    records = [p["evaluation"] for p in items]
    assigned = scientist.verify(records)
    profiles = calibration.compare(records)
    out = {k:[] for k in ("requests", "baselines", "histories", "votes")}
    for g, (pair, totals, profiles_g) in enumerate(zip(items, assigned, profiles, strict=True), 1):
        record = pair["evaluation"]
        batch = pair["calls"]
        panel = dict(g=g, year=record["panel"])
        obs = decisions.baselines(record["blocks"])
        slots = obs["slots"]
        width = record["blocks"][0]["questions"] if slots else None
        for name, score in obs["ranking"].items():
            out["baselines"].append(dict(**panel, slots=slots, available=obs["coverage"],
                hidden=obs["hidden"], reachable=obs["reachable"], method=name,
                uniform_expected=obs["uniform_hits"], **score))

        for k in batch["order"]:
            call = batch["slots"][k]
            _, arm, index = k.split("-")
            line = int(index)
            key = dict(**panel, arm="shared" if g==1 else arm, line=line)
            row = record["decisions"][arm][line]
            out["requests"].append(dict(**key, error=call["error"], seconds=call["seconds"],
                reconnects=call["reconnections"], https_retry=int(call["https_retry"]),
                model_observed=int(call["actual_model"] is not None),
                effort_observed=int(call["observed_effort"] is not None),
                **{counter:call[counter] for counter in w.delivery.COUNTERS}))
            path = record["paths"]
            p = row["program"]
            prior = sum(scientist.counts(path[row["parent"]])) if slots else None
            offer = decisions.path_report(path[l.fingerprint(p)]) if slots and p is not None else {}
            earned = totals[arm][line] if slots else None
            upper = row["upper"]
            change = earned-prior if slots else None
            if slots:
                need(change==movement(upper, slots//4)["realized"] if upper else not change,
                     "unmatched assigned reading totals")
            out["histories"].append(dict(**key, status=row["status"], width=width, slots=slots,
                reference_hits=obs["ranking"][decisions.BASES[record["fitted"]["reference"]]]["hits"],
                forced_hits=offer.get("forced_hits"), reviewed_hits=offer.get("realized_hits"),
                incumbent_hits=prior, assigned_hits=earned, change=change,
                advanced=int(row["installed"]!=row["parent"])))
            if not slots:
                continue
            case = profiles_g[arm][line]
            for level, stages, budget in (("upper", [case["upper"]], slots//4),
                                           ("lower", case["lower"], 5*width)):
                for j, choices in enumerate(stages, 1):
                    for mode, decision in choices.items():
                        out["votes"].append(dict(**key, status=row["status"], level=level,
                            episode=j, policy=mode, **movement(decision, budget)))
    return out


def checkpoints(diagnostic):
    result = {k:[] for k in ("checkpoints","contrasts","factorial")}
    for condition, matrix in diagnostic["conditions"].items():
        for source in ("submitted","installed"):
            record = matrix[source]
            key = dict(condition=condition, source=source)
            for metric, row in sorted(record["influence"].items()):
                result["contrasts"].append(dict(**key, metric=metric, value=row["value"],
                    **{axis+"_"+k:row[axis][k] for axis in ("line","block")
                       for k in ("low","high","largest","unstable")}))
            for obj in record["factorial"]:
                result["factorial"].append(dict(**key, g=obj["generation"], arm=obj["arm"],
                    **{"cell_"+k:v for k,v in sorted(obj["cells"].items())},
                    **{"effect_"+k:v for k,v in sorted(obj["effects"].items())}))
            for name in ("profile","alternate_start","single","no_donor","complete"):
                group = record[name] or {}
                for arm, profile in sorted(group.items()):
                    for generation, obs in sorted(profile.items()):
                        if generation=="1" and arm!="linked":
                            continue
                        result["checkpoints"].append(dict(**key, variant=name, g=int(generation),
                            arm="shared" if generation=="1" else arm, **dict(sorted(obs.items()))))
    return result


def write(destination, tables):
    destination.mkdir(exist_ok=True)
    need(destination.is_dir() and not destination.is_symlink(), "directory")
    hashes = {}
    for name, rows in tables.items():
        buf = StringIO(newline="")
        writer = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        body = buf.getvalue().encode("ascii")
        protect(destination/(name+".csv"), body)
        hashes[name] = digest(body)
    return hashes


def export(folder, destination):
    index = (folder/"evidence.json").read_bytes()
    need(digest(index)==evidence.RELEASE_INDEX,"released archive")
    _,diagnostic = evidence.inspect(folder)
    manifest = data(folder/"evidence.json",digest(index))
    records = [data(folder/f,manifest["files"][f]) for f in
               (f"generation_{g}.json" for g in range(1,6))]
    tables = dict(**study(records), **checkpoints(diagnostic))
    need(len(tables["requests"])==len(tables["histories"])==102 and
         len(tables["contrasts"])==168,"table size")
    hashes = write(destination, tables)
    protect(destination/"index.json", wire(dict(evidence=digest(index), tables=hashes)))
    return {k:len(v) for k,v in tables.items()}


if __name__=="__main__":
    need(len(sys.argv)==3,"provide the anonymous archive and a new output directory")
    print(export(Path(sys.argv[1]), Path(sys.argv[2])))
