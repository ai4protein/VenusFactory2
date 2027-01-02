"""Recreate all inference from aggregate cells. The public reader has no need for XML."""
import csv
import io
import math

import editions as e
from editions import need
import action_changes
import crossed_intervals as ci
import evidence_tests as claims
import monthly
import recompute_intervals as independent
from terminal_cost import ACTIONS,SCORE


def stable(item):
    """Round only the publication layer. Tests are applied to unrounded quantities."""
    if isinstance(item,dict):
        return {k:stable(v) for k,v in item.items()}
    if isinstance(item,(tuple,list)):
        return [stable(z) for z in item]
    if type(item) is float:
        need(math.isfinite(item))
        return round(item,12) or 0.0
    need(item is None or type(item) in (bool,str,int))
    return item


def read_transitions(saved,totals):
    need(saved["blocks"] == 12 and saved["manuscripts"] == 230 and saved["pairs"] == 2760)
    need(saved["actions"] == list(ACTIONS))
    table = action_changes.Switches()
    need(set(saved["changes"]) == set(table.matrices))
    need(set(saved["versions"]) == {f"{arm}.G{g}" for arm in monthly.CONDITIONS for g in range(1,6)})
    for name,matrix in saved["versions"].items():
        size = int(name[-1])
        need(len(matrix) == size and all(len(row)==size for row in matrix))
        need(all(e.integer(k,0,2760) for row in matrix for k in row))
    for matrix in saved["changes"].values():
        need(len(matrix)==3 and all(len(row)==3 for row in matrix))
        for row in matrix:
            for cell in row:
                need(set(cell) == {"n","moved","helped","hurt","gain"})
                need(all(e.integer(cell[k],0,2760) for k in ("n","moved","helped","hurt")))
                need(e.integer(cell["gain"],-cell["hurt"]*980100,cell["helped"]*980100))
    table.matrices = saved["changes"]
    table.installed = saved["versions"]
    table.seen = saved["manuscripts"]
    need(table.audit(totals) == saved)
    return len(table.matrices)


def csv_bytes(columns,rows):
    target = io.StringIO(newline="")
    out = csv.writer(target,lineterminator="\n")
    out.writerow(columns)
    for row in rows:
        need(len(row) == len(columns))
        out.writerow(row)
    return target.getvalue().encode("ascii")


def curves(performance):
    columns = ["history","generation","blocks","targets",*SCORE]
    decision = ["keep","install","return","offered_install","offered_return",
                "harm_install","miss_install","harm_return","miss_return","wrong_keep"]
    for key in ("J","E"):
        columns.extend([key+"_"+name for name in decision])
    def values():
        for g in range(1,6):
            for arm in monthly.CONDITIONS:
                if (arm == "swapped" and g < 4) or (g == 1 and arm != "paired"):
                    continue
                result = performance[arm+f".G{g}"]
                label = "shared" if g == 1 else arm
                data = [label,g,monthly.WRITERS,230,*(result["scores"][k] for k in SCORE)]
                for key in ("J","E"):
                    data.extend(result[key]["counts"][name] for name in decision)
                yield data
    return csv_bytes(columns,values())


def comparisons(records):
    columns = ("comparison","group","test","estimate","coverage","lower","upper","blocks_positive","passed")
    def values():
        for name,r in sorted(records.items()):
            result = "" if r["passed"] is None else int(r["passed"])
            yield [name,r["family"],r["test"],r["point"],r["confidence"],
                   *r["interval"],r["positive_blocks"],result]
    return csv_bytes(columns,values())


def movement(changes):
    columns = ("comparison","prior","later","pairs","probability_changed","improved","worsened",
               "change_per_pair","contribution")
    def values():
        for name,table in sorted(changes["changes"].items()):
            for i,row in enumerate(table):
                for j,stats in enumerate(row):
                    n = stats["n"]
                    gain = stats["gain"]/10**6
                    average = round(gain/n,12) if n else ""
                    yield [name,ACTIONS[i],ACTIONS[j],n,stats["moved"],stats["helped"],
                           stats["hurt"],average,round(gain/changes["pairs"],12)]
    return csv_bytes(columns,values())


def reproduce(tabular,changes,description,*,draws=ci.DRAWS):
    cells = monthly.parse(tabular)
    size = monthly.validate(cells,description)
    totals = monthly.total(cells[str(j)] for j in range(monthly.MONTHS))
    movements = read_transitions(changes,totals)
    main,extra = ci.evaluate(cells,draws=draws)
    check = independent.verify(cells,main,extra,draws=draws)
    decision = claims.conclusion(totals,main)
    curves_by_arm = stable(claims.performance(totals))
    result = dict(verification=dict(**check,transitions=movements),months=size,targets=sum(size),blocks=12,
                  contrasts=main,sensitivity=extra,**decision)
    output = {
        "statistics.json":e.pack(stable(result)),
        "trajectories.json":e.pack(curves_by_arm),
        "estimates.csv":comparisons(stable(main)),
        "actions.csv":movement(changes),
        "scores.csv":curves(curves_by_arm),
    }
    return output
