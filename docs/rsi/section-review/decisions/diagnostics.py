"""Explanatory comparisons of adjacent decision rules with no learning or tuning."""
from independent import LABELS,require,reference,simulate


def diagnostics(rows,lines,report):
    output=reference(rows,lines,report)
    scale=100/report["raw_denominator"]
    def hybrid(first,second):
        rules=[(line[first][0],line[second][1]) for line in lines]
        return simulate(rows,rules)[0]["raw"]
    for name,values in output.items():
        new,old=name.split("_minus_")
        x=report["tables"][old]["raw"]
        y=report["tables"][new]["raw"]
        a=hybrid(new,old)
        r=hybrid(old,new)
        part_a=a-x+y-r
        part_r=r-x+y-a
        require(part_a+part_r==2*values["real"])
        values["hybrids"]=dict(admit_only=a,restore_only=r,admit_credit=part_a/2,
                                 restore_credit=part_r/2,interaction=y-a-r+x)
    def marginal(i,j):
        return report["tables"][LABELS[i]]["raw"]-report["tables"][LABELS[j]]["raw"]
    margins=[0]+[marginal(i,i+1) for i in (1,3,5)]
    increments=[(b-a)*scale for a,b in zip(margins,margins[1:])]
    slope=sum(k*v for k,v in zip((-3,-1,1,3),margins,strict=True))*scale/10
    comp=report["contrasts"]
    require(abs(slope-comp["linked_slope"]["per100"]+comp["rotated_slope"]["per100"])<1e-10)
    return dict(decomposition=output,matched_steps=increments,slope_difference=slope)
