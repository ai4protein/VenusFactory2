import io
import json
from pathlib import Path
from contextlib import redirect_stdout
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

import writing as w
import learning as l


def receipt(path, key, msg, fields, timeout, error=None, program=l.START):
    answer = w.wire(dict(hypothesis="private",rationale="private",falsifier="private",
                         program=w.wire(program).decode())).decode()
    row = dict(id=key,prompt=msg,prompt_sha256=w.digest(msg.encode()),requested=w.delivery.MODEL,
               effort=w.delivery.EFFORT,timeout_limit=timeout,version="codex-cli test",
               started="2020-01-01T00:00:00+00:00",finished="2020-01-01T00:00:01+00:00",
               seconds=1,actual_model=None,cost_usd=None,raw=None,error=error,events=[],problems=[],
               reconnections=0,https_retry=False,model_unavailable=False,
               turn_completed_seconds=None,completed_by_360s=False,**dict.fromkeys(w.delivery.COUNTERS))
    if error is None:
        row.update(raw=answer,exit=0,response_characters=len(answer),answer_sha256=w.digest(answer.encode()),
                   turn_completed_seconds=0.8,completed_by_360s=True,input_tokens=200,
                   output_tokens=20,cached_input_tokens=10,total_tokens=220,
                   events=[["turn.started",0],["item.completed.agent_message",0.5],["turn.completed",0.8]])
    else:
        row["problems"] = [error]
    row["usage_events"] = [w.delivery._counts(row)]
    path.write_bytes(w.wire(row))


def fake():
    def example(i):
        note = dict(solo=[i]*12,forced=i,realized=i,actions=[0]*4,errors=[0]*6,costs=[i]*6,upper=None)
        return dict(program=dict(l.START,base=[i]*12),report=note)
    return {a:[example(i) for i in w.LINES] for a in w.ARMS}


class Writer(TestCase):
    def test_rotation(self):
        self.assertEqual(sum(len(w.waves(g))*3 for g in range(1,6)),102)
        for g in range(2,6):
            pairs = [pair for wave in w.waves(g) for pair in wave]
            self.assertCountEqual(pairs,[(a,i) for a in w.ARMS for i in w.LINES])
            for j,(a,i) in enumerate(pairs):
                self.assertEqual(w.ARMS.index(a),(j//6+i+g)%4)
                self.assertEqual(i,(j//6+g+j%6)%6)

    def test_privacy(self):
        x = fake()
        for i in w.LINES:
            for a in w.ARMS:
                m = w.prompt("t",a,i,[x]*4)
                if a=="fresh":
                    self.assertEqual(m,w.prompt("t","linked",i,[]))
                    continue
                h = json.loads(m.splitlines()[-1])["history"]
                self.assertEqual(len(h),4)
                for rec in h:
                    self.assertEqual(rec["submitted"],x[a][i]["program"])
                    j = (i+1)%6 if a=="reassigned" else i
                    self.assertEqual(rec["report"],None if a=="concealed" else x[a][j]["report"])
        for key,value in (("solo",[1]*11),("extra",[]),("forced",True),("forced",float("nan")),
                          ("upper","unknown"),("actions",["extra"]*4)):
            with self.assertRaises(ValueError):
                w.report(dict(x["linked"][0]["report"],**{key:value}))

    def test_wave(self):
        def send(*args,**kw):
            code = args[1][-1]
            if code=="0":
                kw["error"]="timeout"
            if code=="1":
                kw["program"]={"text":"private"}
            receipt(*args,**kw)

        with TemporaryDirectory() as tmp, mock.patch.object(w.delivery,"invoke",side_effect=send) as call, \
                redirect_stdout(io.StringIO()):
            vault = Path(tmp)
            result = w.conduct(vault,[],True)
            self.assertNotIn(b"private",w.wire(result))
            self.assertEqual(result["usage"]["total_tokens"],dict(known=1100,unknown=1))
            self.assertEqual(result["slots"]["g1-linked-1"]["error"],"invalid_program")
            self.assertEqual(w.conduct(vault,[],True),result)
            self.assertEqual(w.conduct(vault,[]),result)
            self.assertEqual(call.call_count,6)
            for a,ps in w.submissions(result).items():
                self.assertEqual(ps,[None,None]+[l.START]*4)
            p = vault/"writer-1"/"g1-linked-3.json"
            p.write_bytes(p.read_bytes()+b" ")
            with self.assertRaises(ValueError):
                w.conduct(vault,[])

    def test_missing_wave_after_completion(self):
        with TemporaryDirectory() as tmp, mock.patch.object(w.delivery,"invoke",side_effect=receipt) as call, \
                redirect_stdout(io.StringIO()):
            vault = Path(tmp)
            w.conduct(vault,[],True)
            # Simulate loss of a whole wave, retaining its original evidence.
            kept = vault/"saved"
            kept.mkdir()
            for i in range(3,6):
                p = vault/"writer-1"/f"g1-linked-{i}.json"
                p.rename(kept/p.name)
            with self.assertRaisesRegex(ValueError,"terminal integrity"):
                w.conduct(vault,[],True)
            self.assertEqual(call.call_count,6)

    def test_stop(self):
        def send(*args,**kw):
            receipt(*args,**kw,error="unexpected_tool")
        with TemporaryDirectory() as tmp, mock.patch.object(w.delivery,"invoke",side_effect=send) as call, \
                redirect_stdout(io.StringIO()):
            vault = Path(tmp)
            for _ in range(2):
                with self.assertRaisesRegex(ValueError,"delivery stop"):
                    w.conduct(vault,[],True)
            self.assertEqual(call.call_count,3)
            (vault/"writer-1"/"g1-linked-4.pending").touch()
            with self.assertRaisesRegex(ValueError,"interrupted wave"):
                w.conduct(vault,[],True)
