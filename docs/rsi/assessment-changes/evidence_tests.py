"""Apply the prespecified conjunctions. No ranking or dropping writing histories."""
from editions import need
from monthly import CONDITIONS,WRITERS,item
from terminal_cost import COUNTS,DIRECTIONS,EVENTS,SCORE,FIXED,COMMON


def divide(a,n):
    return a/n if n else None


def decisions(rows,name):
    totals = {key:sum(r[name+"_"+key] for r in rows) for key in COUNTS}
    n = sum(r["n"] for r in rows)
    amounts = {key:totals[key] for key in EVENTS}
    denominators = {"harm_install":"install","harm_return":"return",
                    "miss_install":"keep","miss_return":"keep","wrong_keep":"keep"}
    rates = {key:dict(unconditional=value/n,conditional=divide(value,totals[denominators[key]]),
                      mean_excess=totals["cost_"+key]/(n*10**6))
             for key,value in amounts.items()}
    exposure = {k:divide(totals[k],totals["offered_"+k]) for k in ("install","return")}
    return dict(pairs=n,available_rates=exposure,counts=totals,errors=rates,
                mean_regret=totals["regret"]/(n*10**6))


def performance(total):
    output = {}
    for arm in CONDITIONS:
        for g in range(1,6):
            rows = [total[item(b,arm,g)] for b in range(WRITERS)]
            n = sum(v["n"] for v in rows)
            need(n == 230*WRITERS)
            scores = {k:sum(v[k] for v in rows)/(n*10**6) for k in SCORE}
            output[arm+f".G{g}"] = dict(scores=scores,J=decisions(rows,"J"),E=decisions(rows,"E"))
    for a in CONDITIONS:
        need(output[a+".G1"] == output["paired.G1"])
    for j in (2,3):
        need(output[f"swapped.G{j}"] == output[f"paired.G{j}"])
    return output


def groups(contrasts):
    result = {}
    for family in ("learning","decisions","procedure","credit","order"):
        tests = {k:r["passed"] for k,r in contrasts.items() if r["family"] == family}
        need(tests and all(type(flag) is bool for flag in tests.values()))
        missing = [k for k,flag in tests.items() if not flag]
        ok = not missing
        if family == "order":
            direction = contrasts["order.J.G4"]["point"]*contrasts["order.J.G5"]["point"] > 0
            ok = ok and direction
        result[family] = dict(met=sum(tests.values()),required=len(tests),criteria=tests,
                              unmet=missing,supported=ok)
    return result


def opportunities(total):
    values = {}
    for k in DIRECTIONS:
        n = {row["J_"+k] for name,row in total.items() if name != "fixed"}
        need(len(n) == 1)
        values[k] = n.pop()
    return values


def error_evidence(main,sample):
    findings = {}
    for option in ("install","return"):
        exposed = min(sample["better_"+option],sample["worse_"+option]) >= 20
        for kind,other in (("miss","harm"),("harm","miss")):
            name = kind+"_"+option
            improved = main[name+".rate"]["interval"][0] > 0
            no_damage = main[other+"_"+option+".cost"]["interval"][0] > -0.002
            findings[name] = dict(opportunities=exposed,lower_rate=improved,
                                  complementary_preserved=no_damage,
                                  supported=exposed and improved and no_damage)
    return findings


def conclusion(total,main):
    families = groups(main)
    seen = opportunities(total)
    reference = {key:total["fixed"][key]/(230*10**6) for key in (*FIXED,*COMMON)}
    decline = {name:bool(500*row["numerator"] <= -row["denominator"] and row["interval"][1] < 0)
               for name,row in main.items() if name.split(".")[0] in ("D","C","J","E")
               and name.split(".")[1] in ("G3-G2","G4-G3","G5-G4")}
    return dict(reference=reference,families=families,opportunities=seen,error_claims=error_evidence(main,seen),
                adjacent_declines=decline,
                joint=all(families[k]["supported"] for k in ("learning","decisions","procedure")))
