"""Delivery, budget and tamper checks without desktop or article access."""
from contextlib import redirect_stdout
import copy
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
import pytest

from scripts.evidence_lab import run_sibling as run, check_sibling, sibling_scores
from agent.scientist.evidence_lab import sibling as policy


def _case():
    rng = np.random.default_rng(309)
    data = {p:[rng.integers(-120000,120000,(8,48,7),dtype=np.int64)
               for _ in range(5)] for p in range(1,13)}
    return data,dict(profile=run.PROFILE,seed="8"*64,numeric=run.panel_digest(data))


def _send(row,prompt,fields,*,evidence):
    assert evidence and list(fields)==["hypothesis","rationale","falsifier","program"]
    row["exit"]=0
    if row["id"].startswith("g1-p01-"):
        row["error"]="timeout"
        return None
    row.update(input_tokens=15,output_tokens=5,total_tokens=20,cached_input_tokens=3,
               reasoning_output_tokens=2)
    if row["id"].startswith("g4-p03-"):
        raise OSError("synthetic")
    if row["id"].startswith("g3-p05-"):
        return "not a program"
    k=int(row["prompt_sha256"][:8],16)%3
    program=[policy.PRIOR,policy.POOLED,policy.FIXED][k]
    return json.dumps(dict(hypothesis="h",rationale="r",falsifier="f",program=json.dumps(program)))


def _mask(g):
    assert 2<=g<=4
    return np.zeros(48,dtype=bool)


def test_full_fake_collection_and_resumption(tmp_path):
    data,plan=_case()
    with patch.object(run.panels,"failures",_mask),redirect_stdout(io.StringIO()):
        result=run.replay(tmp_path,data,plan,_send)
        assert result==run.replay(tmp_path,data,plan)
        assert result==run.replay(tmp_path,data,plan,lambda *a,**kw:pytest.fail("duplicate call"))
    audit=check_sibling.audit(result,data,_mask)
    totals=sibling_scores.usage(result)
    assert sum(audit["physical"])==totals["physical"]["n"]
    assert sum(audit["logical"])==180
    assert totals["physical"]["fields"]["total_tokens"]["unknown"]==1
    assert totals["physical"]["delivery"]["timeout"]==1
    for status in ("transport_exception","invalid_program"):
        assert totals["physical"]["delivery"][status]>0
    assert audit["physical"][0]==12 and audit["physical"][1]==24
    for a,arm in totals["by_arm"].items():
        assert arm["n"]==60
        assert result["histories"]["1-"+a][0]["retained"]==policy.POOLED
        assert arm["fields"]["total_tokens"]=={"known":1180,"unknown":1}
        assert result["histories"]["5-"+a][2]["action"]=="failed"
        assert result["histories"]["3-"+a][3]["action"]=="failed"
    bad=copy.deepcopy(result)
    bad["histories"]["3-local"][2]["diff"][7]+=1
    with pytest.raises(ValueError):
        check_sibling.audit(bad,data,_mask)


def test_unfinished_request_never_retried(tmp_path):
    data,plan=_case()
    folder=tmp_path/"calls"
    folder.mkdir()
    (folder/"first.pending").write_text("{}",encoding="utf8")
    with pytest.raises(ValueError,match="interrupted"):
        run.replay(tmp_path,data,plan,_send)
    assert len(list(folder.iterdir()))==1


@pytest.mark.parametrize("field,value",[
    ("id","different"),("requested","wrong"),("effort","low"),("raw","broken"),
    ("input_tokens",-1),("total_tokens",500),("reasoning_output_tokens",8),("cached_input_tokens",18),
    ("exit",1),("prompt_sha256","unknown")])
def test_changed_receipt(tmp_path,field,value):
    path=tmp_path/"test.json"
    rule,usage=run.response(path,"test","prompt",_send)
    assert rule and usage["total_tokens"]==20
    receipt=run.read(path)
    receipt[field]=value
    path.write_text(json.dumps(receipt),encoding="utf8")
    with pytest.raises(ValueError):
        run.response(path,"test","prompt",None)


def test_partial_wave_rejected(tmp_path):
    data,plan=_case()
    (tmp_path/"calls").mkdir()
    histories={f"{p}-{a}":[] for p in data for a in run.prompt.ARMS}
    jobs,_=run.prompt.allocation(plan["seed"],1,histories,data,_mask)
    late=list(jobs)[-1]
    run.response(tmp_path/"calls"/(late+".json"),late,jobs[late],_send)
    with pytest.raises(ValueError,match="Skipped wave"),patch.object(run.panels,"failures",_mask):
        run.replay(tmp_path,data,plan,_send)


def test_no_upload_or_scoring_before_seal():
    from scripts.evidence_lab import evaluate_sibling as evaluate
    with TemporaryDirectory() as temp,patch.object(evaluate,"BASE",Path(temp)),\
            patch.object(run,"collect",side_effect=AssertionError("unexpected replay")):
        with pytest.raises(ValueError):
            evaluate.evaluate(True)
