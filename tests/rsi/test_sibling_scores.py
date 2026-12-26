"""Independent scoring oracles and crossed resampling on synthetic decisions."""
import copy
import numpy as np
import pytest
from scripts.evidence_lab import (
    sibling_scores as score, sibling_bootstrap as bootstrap, sibling_targets as targets,
    check_sibling_transfer as direct, check_sibling_targets as common,
)
from agent.scientist.evidence_lab import sibling as policy

OPTION={"trial":[0,0,0,0,1,1],"keep":[4,4,1,-2,0,2,1]}
FAMILY=[OPTION,policy.POOLED,policy.FIXED,policy.PRIOR]


def example(n=5):
    rng=np.random.default_rng(167)
    rows=rng.integers(-250000,250000,size=(n,48,7),dtype=np.int64)
    rows[:,41:]=0
    h={}
    for path in range(1,13):
        initial=FAMILY[path%4]
        for idx,arm in enumerate(("true","sham","local")):
            events=h[f"{path}-{arm}"]=[]
            initial_event=dict(parent=policy.POOLED,proposal=initial,retained=initial,
                               action="initial",slot=f"g1-p{path:02}-true",diff=[0]*8)
            events.append(initial_event)
            for g in range(2,6):
                source=h[f"{path}-true"] if arm=="local" else events
                if g==2 and arm=="local":
                    events.append(copy.deepcopy(h[f"{path}-sham"][1]))
                    continue
                proposed=FAMILY[(idx+path+g)%4] if (path+idx+g)%9 else None
                before=source[g-2]["retained"]
                matrix=rng.integers(-750,751,size=(8,48,7),dtype=np.int64)
                kept,a,diff=policy.install(before,proposed,matrix)
                events.append(dict(parent=before,proposal=proposed,retained=kept,
                                  action=a,slot=f"g{g}-p{path:02}-{arm}",diff=diff))
    return {"histories":h},rows


def test_shake_int_resampling_and_edge_cases():
    a=(np.arange(60,dtype=np.int64).reshape(12,5)**2%83)-34
    data={str(i):a for i in range(10)}
    data["3"]=np.ones_like(a)
    data["4"]=-a
    results=bootstrap.intervals(data,7,"2020")
    assert results["0"]["sha256"]=="e070b7b89f83e0d43e9bbcf81efa1feabfad02ab85b09c13228cfc42bc2ce711"
    assert results["0"]["mean"]==pytest.approx(float(a.mean())/7)
    assert results["0"]["lo"]==pytest.approx(-results["4"]["hi"])
    assert not results["3"]["passed"]
    assert results["3"]["hi"]==results["3"]["lo"]
    assert bootstrap.intervals(dict(reversed(list(data.items()))),7,"2020")==results


@pytest.mark.parametrize("shape",[(1,5),(12,4),(13,7),(12,53)])
def test_reject_shape(shape):
    with pytest.raises(ValueError):
        bootstrap.intervals({str(i):np.zeros(shape,dtype=np.int64) for i in range(10)},1,"2020")


@pytest.mark.parametrize("unit,n",[(200000,7),(360000,5)])
def test_forty_contrast_family_reconstruction(unit,n):
    ledger,rows=example(n)
    result=score.score(ledger,rows,unit)
    checks=direct.verify(ledger,rows,unit,result)
    assert checks["matched_cells"]==n*12*10
    assert result["final"]["both_retain"]==0
    assert sum(result["final"]["actions"])==12*n*48
    assert sum(result["final"]["ties"])>=12*n*7
    for k in result["contrasts"]:
        changed=copy.deepcopy(result)
        changed["contrasts"][k][4][2]+=1
        with pytest.raises(ValueError):
            direct.verify(ledger,rows,unit,changed)


def test_frozen_parent_in_counterfactual():
    ledger,rows=example()
    for k,v in ledger["histories"].items():
        if k.endswith("-local"):
            for event in v[1:]:
                event["proposal"]=None
    own=score.rules(ledger,"true",4,False)
    assert score.rules(ledger,"local",5,True)==own
    assert score.score(ledger,rows,360000)["effect"][-1]==pytest.approx(
        (score.totals(rows,score.programs(score.rules(ledger,"true",5,True),rows))-
         score.totals(rows,score.programs(own,rows))).mean()/(4*48*360000))


def test_all_identity_and_no_support():
    ledger,rows=example()
    rows[:]=0
    result=score.score(ledger,rows,360000)
    assert result["effect"]==[0,0,0,0]
    assert result["final"]["matched"]==0
    assert result["final"]["refusal"]==0
    assert result["final"]["actions"]==[12*5*48,0,0]
    assert all(not np.any(x) for x in result["contrasts"].values())


def test_exact_matched_withdrawal_reference():
    # Two equally likely withdrawals cost 2 or save 4. The actual gain is 4.
    rows=np.zeros((5,48,7),dtype=np.int64)
    rows[:,0]=[0,1,1,1,1,2,0]
    rows[:,1]=[0,1,1,-2,-2,-4,0]
    result=score.final_scores([policy.FIXED]*12,rows,1)
    assert result["matched"]==pytest.approx(3/(4*48))
    assert result["withdrawal"]==pytest.approx(4/(4*48))


def test_supervisor_transfer_and_multiplicity():
    ledger,rows=example()
    out=targets.assess(ledger,rows,360000)
    assert out["logical"]["n"]==144
    assert out["unique"]["n"]==132
    for name in ("logical","unique"):
        v=out[name]
        assert sum(v["counts"]["g5"]["actions"])==11*v["n"]
        assert v["scores"]["refuse"]==0
        e=v["events"]
        assert v["scores"]["g5"]-v["scores"]["g1"]==pytest.approx(
            e["rescued"]+e["avoided"]-e["lost"]-e["introduced"])
        bad=copy.deepcopy(out)
        bad[name]["scores"]["g1"]+=0.01
        with pytest.raises(ValueError):
            common.verify(ledger,rows,360000,bad)
    # Terminal evidence cannot influence adoption on this test.
    for v in ledger["histories"].values():
        for x in v[1:]:
            if x["proposal"] is not None:
                x["diff"][-2:]=[10**8,-10**8]
    assert out==targets.assess(ledger,rows,360000)


def test_failed_proposal_cannot_acquire_fabricated_outcomes():
    ledger,rows=example()
    failed=next(x for v in ledger["histories"].values() for x in v if x["proposal"] is None)
    failed["diff"][-2:]=[10**8,-10**8]
    with pytest.raises(ValueError,match="invalid failed offer"):
        targets.assess(ledger,rows,360000)


def test_adjacent_and_joint_thresholds():
    coverage={"exposure":8,"distinct":10,"submitted":{"true":[10]*5}}
    record={"final":{"matched":1,"refusal":1},"effect":[-1,0,1,2]}
    rec={name:record for name in ("2020","2021","topics","codes")}
    contrasts={k:{str(i):{"passed":True} for i in range(10)} for k in rec}
    assert score.conclusions(coverage,rec,contrasts)["joint"]
    record["effect"][2]=2
    assert not score.conclusions(coverage,rec,contrasts)["joint"]
    record["effect"][2]=1
    contrasts["topics"]["8"]["passed"]=False
    assert not score.conclusions(coverage,rec,contrasts)["joint"]
