"""Reprice reached votes and replay prefix corrections on public measurements."""
from collections import defaultdict
from pathlib import Path
import sys

from agent.scientist.evidence_lab.vote_credit import Episode, Memory, METHODS, replay
import audit_tables
import calibration_review
import episodes
import evidence
import vote_controls
from tally import need, protect, wire


def reconstruct(detail, slots, number):
    values = audit_tables.movement(detail, slots)
    diffs = tuple(values[k] for k in ("preliminary", "trial", "monitor", "follow_up"))
    e = Episode(number, slots, diffs, tuple(detail["votes"]))
    need(e.used == detail["action"] and e.realized == values["realized"], "original return")
    rows = []
    for j in range(e.reached):
        used, gain = e.flip(j)
        vote = e.votes[j]
        v, w = e.hindsight[j], e.continuation[j]
        excess = v * (1 - 2*vote)
        name = episodes.LOSSES[2*j + int(vote)]
        need(values[name] == max(0, excess), "original vote cost")
        need(w <= v and (j != 2 or w == v), "continuation values")
        rows.append(dict(stage=j+1, advance=int(vote), hindsight=v, continuation=w,
                         original_cost=max(0, excess), flip_cost=max(0, gain),
                         used=e.used, used_after_flip=used, flip_gain=gain))
    need(sum(values[k] for k in episodes.LOSSES) == sum(r["original_cost"] for r in rows),
         "unreached charge")
    return e, rows


def lower(key, choices, slots, tables):
    memory = Memory(slots)
    for n, item in enumerate(choices, 1):
        e, rows = reconstruct(item["actual"], slots, n)
        meta = dict(**key, episode=n, stage_slots=slots)
        tables["vote_values"].extend(dict(**meta, level="lower", **v) for v in rows)
        decisions = replay(memory, e)
        tables["vote_controls"].extend(vote_controls.controls(meta, memory, e, decisions))
        for result in decisions:
            tables["vote_replay"].append(dict(
                **meta, method=result.method, original=e.used, used=result.used,
                original_return=e.realized, gain=result.gain, changed_at=(
                    0 if result.changed is None else result.changed + 1),
                eligible=len(result.advice),
                matches=sum(a.matches > 0 for a in result.advice),
                rotation_changed=sum(a.rotation_changed for a in result.advice),
                value_changed=sum(a.value_changed for a in result.advice)))
        memory = memory.complete(e)


def totals(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row["g"], row["year"], row["arm"], row["method"]].append(row)
    for (g, year, arm, method), cases in sorted(groups.items()):
        def rate(rest):
            return round(100 * sum(r["gain"] for r in rest) /
                         sum(4*r["stage_slots"] for r in rest), 8)

        lines = {r["line"] for r in cases}
        deletion = [rate([r for r in cases if r["line"] != k]) for k in lines] if len(lines)>1 else []
        changed = [r for r in cases if r["changed_at"]]
        yield dict(g=g, year=year, arm=arm, method=method, paths=len(lines), episodes=len(cases),
                   slots=sum(4*r["stage_slots"] for r in cases),
                   eligible=sum(r["eligible"] for r in cases),
                   matches=sum(r["matches"] for r in cases),
                   changed=len(changed), gained=sum(r["gain"] > 0 for r in changed),
                   harmed=sum(r["gain"] < 0 for r in changed),
                   tied=sum(r["gain"] == 0 for r in changed),
                   trials=sum(r["used"] >= 1 for r in cases),
                   installs=sum(r["used"] >= 2 for r in cases),
                   kept=sum(r["used"] == 3 for r in cases),
                   original=sum(r["original_return"] for r in cases),
                   gain=sum(r["gain"] for r in cases), per_hundred=rate(cases),
                   omit_low=min(deletion, default=None), omit_high=max(deletion, default=None))


def contrasts(rows):
    """Subtract gains on each shared episode before deleting any whole line."""
    by_panel = defaultdict(dict)
    for row in rows:
        panel = by_panel[row["g"], row["year"], row["arm"]]
        key = row["line"], row["episode"]
        methods = panel.setdefault(key, {})
        need(row["method"] not in methods, "duplicate method")
        methods[row["method"]] = row
    for (g, year, arm), panel in sorted(by_panel.items()):
        for name in ("logged", *METHODS[1:]):
            pairs = []
            for (line, _), items in panel.items():
                need(set(items) == set(METHODS), "unpaired methods")
                w = items["continuation"]
                need(all((r["stage_slots"], r["original"], r["original_return"]) ==
                         (w["stage_slots"], w["original"], w["original_return"])
                         for r in items.values()), "different comparisons")
                gap = w["gain"] - (0 if name=="logged" else items[name]["gain"])
                pairs.append((line, gap, 4*w["stage_slots"]))

            def rate(values):
                return round(100*sum(p[1] for p in values)/sum(p[2] for p in values), 8)

            lines = {p[0] for p in pairs}
            omitted = [rate([p for p in pairs if p[0]!=k]) for k in lines] if len(lines)>1 else []
            yield dict(g=g, year=year, arm=arm, comparator=name, episodes=len(pairs),
                       slots=sum(p[2] for p in pairs), difference=sum(p[1] for p in pairs),
                       positive=sum(p[1]>0 for p in pairs), negative=sum(p[1]<0 for p in pairs),
                       per_hundred=rate(pairs), omit_low=min(omitted, default=None),
                       omit_high=max(omitted, default=None))


def sign_changes(rows):
    """Transitions from a perfect continuation to the recorded continuation."""
    keyed = defaultdict(list)
    for r in rows:
        keyed[r["g"], r["year"], r["arm"], r["level"], r["stage"], r["advance"]].append(
            (r["hindsight"], r["continuation"]))
    for (g, year, arm, level, stage, advance), values in sorted(keyed.items()):
        yield dict(g=g, year=year, arm=arm, level=level, stage=stage, advance=advance,
                   votes=len(values), positive_to_negative=sum(v>0>w for v,w in values),
                   positive_to_tie=sum(v>0==w for v,w in values),
                   tie_to_negative=sum(v==0>w for v,w in values),
                   old_mistakes=sum(v*(1-2*advance)>0 for v,_ in values),
                   one_vote_mistakes=sum(w*(1-2*advance)>0 for _,w in values))


def tables(items):
    result = dict(vote_assignments=[], vote_values=[], vote_replay=[], vote_controls=[])
    records = [item["evaluation"] for item in items]
    profiles = calibration_review.compare(records)
    for g, (item, profile) in enumerate(zip(items, profiles, strict=True), 1):
        record = item["evaluation"]
        blocks = record["blocks"]
        width = blocks[0]["questions"] if blocks else 0
        slots = width * 5 * len(blocks)
        for k in item["calls"]["order"]:
            _, branch, number = k.split("-")
            line = int(number)
            case = profile[branch][line]
            key = dict(g=g, year=record["panel"], arm=branch if g>1 else "shared",
                       line=line, status=case["status"])
            u = case["upper"]["actual"]
            result["vote_assignments"].append(dict(**key, upper=int(u is not None),
                                                    lower=len(case["lower"]), scheduled=slots))
            if u is not None:
                _, details = reconstruct(u, slots//4, 1)
                result["vote_values"].extend(dict(**key, episode=1, stage_slots=slots//4,
                                                   level="upper", **v) for v in details)
            if case["lower"]:
                need(4*len(case["lower"]) == len(blocks), "incomplete lower path")
                lower(key, case["lower"], width*5, result)
    result["vote_summary"] = list(totals(result["vote_replay"]))
    result["vote_comparisons"] = list(vote_controls.summarize(result["vote_controls"]))
    result["vote_pairs"] = list(contrasts(result["vote_replay"]))
    result["vote_signs"] = list(sign_changes(result["vote_values"]))
    return result


def export(folder, destination):
    evidence.inspect(folder)
    names = evidence.data(folder/"evidence.json", evidence.RELEASE_INDEX)["files"]
    items = [evidence.data(folder/f, names[f]) for f in
             (f"generation_{g}.json" for g in range(1,6))]
    out = tables(items)
    requests = out["vote_assignments"]
    need(len(requests) == len({(r["g"], r["arm"], r["line"]) for r in requests}) == 102,
         "request identities")
    need(len(out["vote_replay"]) == sum(r["lower"] for r in requests)*len(METHODS),
         "lower replay count")
    hashes = audit_tables.write(destination, out)
    protect(destination/"votes_manifest.json",
            wire(dict(evidence=evidence.RELEASE_INDEX, tables=hashes)))
    return {k:len(v) for k,v in out.items()}


if __name__ == "__main__":
    need(len(sys.argv)==3, "archive and destination required")
    print(export(*(Path(k) for k in sys.argv[1:])))
