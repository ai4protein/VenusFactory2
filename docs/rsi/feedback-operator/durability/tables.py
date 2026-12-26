"""Generate the four predeclared bootstrap tables offline."""
import json
from pathlib import Path

CHANGES=((1,2),(2,3),(3,4),(4,5),(1,5))
FAMILIES={
    "gains":{f"gain_{a}_{b}":f"Loss reduction G{a} to G{b}" for a,b in CHANGES},
    "alignment":{f"alignment_{a}_{b}":f"Change in alignment advantage G{a} to G{b}"
                 for a,b in CHANGES},
    "decisions":{"always_accept":"Always accept vs G5","fixed_gate":"Original gate vs G5",
                 "without_reversal":"Disable withdrawal vs G5"},
}


def render(results):
    lines=["# Consecutive gains and removal of withdrawal",
           "The [analysis plan](PROTOCOL.md) defines the contrasts. Positive values favor "
           "the later aligned policy or the option to withdraw. Units are percentage points per period. "
           "The two-sided limits account for all 46 estimates. The last three columns count "
           "the signs of 24,000 paired bootstrap estimates. They are not independent studies."]
    for corpus, label in (("topics","Topic recovery"),("evidence","Evidence codes")):
        for key,title in (("ranking","ranking decisions"),("supervision","upgrade decisions")):
            r=results[corpus][key]
            families=list(FAMILIES)[:2 if key=="ranking" else 3]
            names={k for f in families for k in FAMILIES[f]}
            if names!=set(r["contrasts"]) or set(families)!=set(r["criteria"]):
                raise ValueError("Missing comparison or decision")
            lines.append("## "+label+" and "+title)
            rows=["| Comparison | Estimate | Lower | Upper | Positive | Tied | Negative |",
                  "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
            for family in families:
                passed=True
                for k,name in FAMILIES[family].items():
                    data=r["contrasts"][k]
                    a,b=data["adjusted"]
                    signs=[data[p] for p in ("positive","zero","negative")]
                    if sum(signs)!=24000 or min(signs)<0 or a>b:
                        raise ValueError("Invalid resampling counts")
                    passed &= 0<a<b
                    cells=[name,*[f"{x:.7f}" for x in (data["pp"],a,b)],*[str(s) for s in signs]]
                    rows.append("| "+" | ".join(cells)+" |")
                if passed!=r["criteria"][family]:
                    raise ValueError("Inconsistent conclusion")
            lines.append("\n".join(rows))
            captions={"gains":"Consecutive loss reductions","alignment":"Consecutive alignment gains",
                      "decisions":"All three decision comparisons"}
            lines.append(" ".join(captions[k]+(" met" if r["criteria"][k] else " did not meet")+
                                  " the joint criterion." for k in families))
    return "\n\n".join(lines)


if __name__=="__main__":
    print(render(json.loads(Path(__file__).with_name("summary.json").read_bytes())))
