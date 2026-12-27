"""Rebuild the archived study and check against the independent normal equations."""
from fractions import Fraction as Q
import json
import subprocess
import sys

import independent
import refit as f
import revision_probe as probe
from refit import require


def compare(data,model,stored):
    independent_fit = independent.process(data,model,True)
    require(list(independent_fit["reference_ppm"])==stored["parent"], "reference")
    require(not stored["differences"] and independent_fit["float_quarter_differences"]==[0,0],
            "rounding differences")
    for independent_row, record in zip(independent_fit["group_details"],stored["groups"],strict=True):
        r = record["arms"]["main"]
        require(r["weights"]==list(independent_row["revision_ppm"]), "coefficients")
        require(independent_row["distinct"]==len(set(map(tuple,record["first"]))), "refit variation")
        for check,row in zip(independent_row["outcomes"],r["decisions"],strict=True):
            require(check[0][0]==row["action"] and
                    all(Q(check[j])/100000==Q(row[k]) for j,k in enumerate("abc",1)),
                    "target outcome")
    s = stored["summary"]
    require(all(independent_fit["main"]["distinct_groups"][k]==v for k,v in s["signs"].items()),
            "sign counts")
    aliases = dict(main="main",inv_lambda_1000="light",inv_lambda_10="strong",
                   quarter_local="local",quarter_pooled="pooled",unedited="uncorrected")
    for side in ("source","target"):
        for i,name in enumerate(probe.SHIFTS):
            aliases[side+str(i)] = side+"_"+name
    estimates = dict(independent_fit["controls"], main=independent_fit["main"]["bp"])
    require(set(estimates)==set(aliases), "missing control")
    for key,other in estimates.items():
        row = s["estimates"][aliases[key]]
        for ours,theirs in (("a","a"),("b","b"),("c","c"),("gain","realized"),("best","oracle")):
            require(abs(float(Q(row[ours]))-other[theirs])<1e-11, "control score")
    pooled = independent_fit["pooled_alternative"]
    print(model, "three-journal votes", pooled["distinct_groups"]["W+"],
          "groups with premature withdrawal, mean",pooled["bp"]["realized"])
    for arm in ("main","target_self","target_next","target_previous"):
        trials = [r for g in stored["groups"] for r in g["arms"][arm]["decisions"]]
        original = f.mean((Q(r["parent"][1])+Q(r["parent"][2]))/2 for r in trials)
        gain = f.mean(Q(r["gain"]) for r in trials)
        print(model,arm,*[round(float(x),6) for x in (original,gain,original+gain)])


def verify():
    raw = f.read(f.HERE/"refits.json")
    require(probe.write(probe.run())==raw,"numerical replay")
    result = json.loads(raw)
    data = f.load()
    for model in ("adjusted","title"):
        compare(data,model,result["models"][model])
    print("Verified all 300 main decisions and 22 control means.",flush=True)


if __name__=="__main__":
    verify()
    import era_verify
    import language_count
    language_count.verify()
    import verify_writers
    import precision
    import test_era_census
    import operator_pilot as op
    from reader import wire
    census = test_era_census.validate(json.loads(f.read(f.HERE/"era_census.json")))
    require(census["unique"]==era_verify.verify()["unique"],"inventory totals")
    verify_writers.verify()
    if op.DONE.exists():
        import operator_tables
        require(operator_tables.render()==f.read(f.HERE/"TABLES.md"),"numeric tables")
        import decompose
        output = json.loads(f.read(f.HERE/"operator_readout.json"))
        require(wire(decompose.run(output))==f.read(f.HERE/"decomposition.json"),"factor attribution")
        diagnostics = precision.compute(output)
        require(wire(diagnostics)==f.read(f.HERE/"precision.json"),"crossed sensitivity")
    verify_writers.tests()
    subprocess.run([sys.executable,"-B","-S","-m","unittest","discover"],cwd=f.HERE,check=True)
