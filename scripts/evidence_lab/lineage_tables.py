"""Export locked summaries to tidy, lossless tables. Default mode verifies them."""
import argparse
from collections import Counter
from csv import DictWriter
from io import StringIO
from statistics import fmean
from scripts.evidence_lab import evaluate_lineage as study

BASE=study.BASE
ARMS=study.run.ARMS
PATHS=study.rank.PATHS
BRANCHES=("R","A","W")


def annual(tables, year, scores, supervision, summary):
    rank_unit=scores["unit"]
    reg_unit=supervision["unit"]
    n=scores["groups"]
    m=supervision["sets"]
    for family in ("ranking","supervision"):
        for k,d in sorted(summary[family]["estimates"].items()):
            tables["contrasts"].append(dict(
                year=year,family=family,contrast=k,pp=d["pp"],low=d["adjusted"][0],
                high=d["adjusted"][1],minimum_pp=d["threshold"],passed=int(d["passes"]),
                improved=d["improved"],tied=d["tied"],worse=d["worse"],se_path=d["se_path"],
                se_group=d["se_group"],drop_path_low=d["path_deletion"][0],
                drop_path_high=d["path_deletion"][1],drop_group_low=d["group_deletion"][0],
                drop_group_high=d["group_deletion"][1],draws_positive=d["positive"],
                draws_negative=d["negative"],draws_tied=d["zero"]))
    for k,v in enumerate(scores["static"]):
        tables["references"].append(dict(year=year,method="column_"+str(k),pp=fmean(v)/rank_unit))
    for k,v in sorted(scores["reference"].items()):
        tables["references"].append(dict(year=year,method=k,pp=fmean(v)/rank_unit))

    for arm in ARMS:
        for g in range(5):
            for p in PATHS:
                d=dict(year=year,condition=arm,path=p,generation=g+1)
                def credit(x):
                    return sum(x[p][g])/(rank_unit*n)
                score=credit(scores["credit"][arm])
                offered=credit(scores["offered"][arm])
                variables={k:None for k in ("no_memory","no_generator","no_decision","no_withdraw",
                                            "memory_value","common","changed_vs_g1")}
                if arm=="adaptive":
                    variables.update({k:credit(v) for k,v in scores["variants"].items()})
                    variables.update(memory_value=score-variables["no_memory"],
                                     common=credit(scores["common"]),
                                     changed_vs_g1=scores["changed"][p][g])
                tables["trajectories"].append(dict(d,credit=score,offered=offered,**variables))
                decisions=scores["actions"][arm][p][g]
                for a in BRANCHES:
                    row=decisions["branches"][a]
                    fields=("n","distinct_offer","different_y","different_z","positive","negative",
                           "terminal_error","immediate_better","immediate_tied","immediate_worse",
                           "leader_better","leader_tied","leader_worse")
                    numbers={k:row.get(k,0) for k in fields}
                    totals={k+"_sum":row.get(k,0) for k in ("gain","regret","leader_delta")}
                    tables["inner_actions"].append(dict(d,action=a,**numbers,**totals))
    for judge,loss in sorted(supervision["regret"].items()):
        counts=supervision["actions"][judge]
        fields=(*BRANCHES,"terminal_error","positive_regret","helped","harmed","tied",
                "changed_R","changed_A","changed_W")
        values={k:counts.get(k,0) for k in fields}
        study.check(sum(values[a] for a in BRANCHES)==12*m*176,"Decision count")
        pp=sum(map(sum,loss.values()))/(12*m*reg_unit)
        tables["supervisors"].append(dict(year=year,judge=judge,regret_pp=pp,**values))
        for p in PATHS:
            tables["supervisor_paths"].append(dict(year=year,judge=judge,path=p,
                                                   regret_pp=sum(loss[p])/(m*reg_unit)))
    for key,rows in sorted(supervision["changed_judges"].items()):
        for a,v in sorted(rows.items()):
            tables["switches"].append(dict(year=year,judge=key,fixed_action=a,
                paths=len(v["paths"]),parameter_sets=v["rules"]))
    for a,branches in sorted(supervision["support"]["branches"].items()):
        for sign,row in sorted(branches.items()):
            tables["support"].append(dict(year=year,action=a,alternative_sign=sign,
                                          offers=row["n"],sets=row["sets"],paths=row["paths"]))
    for base,cells in sorted(supervision["paired"].items()):
        for old,changes in sorted(cells.items()):
            for new,row in sorted(changes.items()):
                values={k:row.get(k,0) for k in ("n","better","tied","worse","terminal_corrected",
                                                 "c_positive","c_negative")}
                contribution=row.get("net",0)/(12*m*reg_unit)
                tables["transitions"].append(dict(year=year,reference=base,before=old,after=new,
                                                  **values,contribution_pp=contribution))
    for order,details in sorted(summary["order"].items()):
        for name,value in sorted(details["savings"].items()):
            tables["order"].append(dict(year=year,permutation=order,contrast=name,pp=value,
                                        support=int(details["support"]["eligible"])))


def decisions(tables,dev,ledger):
    usage=ledger["usage"]
    counts=Counter()
    for arm in ARMS:
        for p in PATHS:
            for g,e in enumerate(ledger["histories"][p+"-"+arm],1):
                slot=e["slot"]
                counts[slot]+=1
                gate=e["retained"]["gate"]
                tables["decisions"].append(dict(
                    path=p,condition=arm,generation=g,slot=slot,delivery=e["error"] or "valid",
                    search=e["action"],supervisor=e["gate_action"],
                    inherited_u=gate[0],inherited_w=gate[1],inherited_v=gate[2],
                    acting_u=e["gate"][0],acting_w=e["gate"][1],acting_v=e["gate"][2],
                    new_search=int(study.trace.changed(e,"search")),
                    new_gate=int(study.trace.changed(e,"gate"))))
    for v in dev["shadow"]:
        for row in v["components"]:
            tables["development"].append(dict(
                path=v["path"],generation=v["generation"],component=row["component"],
                observed=row["actual"],fixed=row["fixed"],inherits_differently=int(row["different_inheritance"]),
                savings_pp=row["saving_per_period"],terminal_pp=row["saving_last"],
                terminal_error=int(row["terminal_error"]),regret_pp=row["regret"],
                later_round=int(v["has_following_round"]),different_prompt=int(v["different_next_prompt"]),
                different_program=int(v["different_next_program"]),path_step_exposed=int(v["exposed"])))
    study.check(set(counts)==set(usage) and sum(counts.values())==240,"Assignment count")
    for slot,r in sorted(usage.items()):
        fields=("input_tokens","cached_input_tokens","output_tokens","reasoning_output_tokens",
                "total_tokens","seconds","reconnections","https_retry","version","actual_model","cost_usd")
        tables["calls"].append(dict(slot=slot,uses=counts[slot],delivery=r["error"] or "valid",
                                    **{k:r.get(k) for k in fields}))


def encode(rows):
    output=StringIO(newline="")
    writer=DictWriter(output,fieldnames=list(rows[0]),lineterminator="\n")
    writer.writeheader()
    for row in rows:
        study.check(row.keys()==rows[0].keys(),"Inconsistent fields")
        study.check(all(not isinstance(v,str) or not v.lstrip().startswith(("=","+","@","-"))
                        or v=="-1" for v in row.values()),"Unexpected string")
        writer.writerow(row)
    return output.getvalue().encode("utf-8")


def extract():
    def get(k):
        return study.read(BASE/(k+".json"))
    manifest=get("evaluation")
    for key,path in [("freeze","frozen"),("summary","summary")]+[
            (y+"_"+k,y+"_"+k) for y in study.YEARS for k in ("rank","supervisor")]:
        study.check(manifest[key]==study.digest(BASE/(path+".json")),"Evaluation changed")
    for key,path in [("calls","locked"),("development","development")]:
        study.check(get("frozen")[key]==study.digest(BASE/(path+".json")),"Development changed")
    study.check(get("locked")["decisions.json"]==study.digest(BASE/"decisions.json"),"Ledger changed")
    names=("contrasts","references","trajectories","inner_actions","supervisors","supervisor_paths",
           "switches","support","transitions","order","decisions","development","calls")
    tables={k:[] for k in names}
    decisions(tables,get("development"),get("decisions"))
    for y,results in sorted(get("summary")["years"].items()):
        annual(tables,y,get(y+"_rank"),get(y+"_supervisor"),results)
    for k,total in dict(contrasts=84,trajectories=480,inner_actions=1440,transitions=36,order=132,
                        decisions=240,development=96,supervisors=22,supervisor_paths=264).items():
        study.check(len(tables[k])==total,"Missing rows in "+k)
    return tables


def export(tables,folder,create=False):
    if create:
        folder.mkdir(exist_ok=True)
    study.check(not folder.is_symlink() and folder.is_dir(),"Missing tables")
    for name,rows in tables.items():
        path=folder/(name+".csv")
        required=encode(rows)
        if create and not path.exists():
            with path.open("xb") as out:
                out.write(required)
        study.check(not path.is_symlink() and path.read_bytes().replace(b"\r\n",b"\n")==required,
                    "Table differs "+name)
    study.check({p.name for p in folder.iterdir()}=={k+".csv" for k in tables},"Extra table")
    return {k:len(v) for k,v in tables.items()}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write",action="store_true")
    args=parser.parse_args()
    print(export(extract(),BASE/"tables",args.write))
