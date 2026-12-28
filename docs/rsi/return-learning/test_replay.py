"""Exercise an entirely local, simulated trace, including invalid submissions."""
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch

from frame import allocation, methods, pack, sha
import replay
import writer


def simulate(folder):
    def put(key,v):
        return writer.save(folder/key,v)

    def lines(key,v):
        stream = b"".join(map(pack,v))
        (folder/key).write_bytes(stream)
        return sha(stream)

    rng = Random(17)
    data = [[[rng.randrange(4) for _ in range(4)] for _ in range(2)] for _ in range(720)]
    plan,dev,test = allocation(data)
    months = [dict(records=10860,month=i+1) for i in range(12)]
    months[-1]["records"] += 5
    population = dict(records=dict(kept=130325),unambiguous=720,months=months)
    assignment = dict(selected=720,used=8640,candidates=720,insufficient_after_conflicts=0,
                      articles=130325,outlets=720,screened=8640,same_day=0,conflicts=0,
                      discarded=0,across_conflicts=0,within_conflicts=0)
    flow = put("flow.json",dict(pin=methods(),population=population,assignment=assignment,plan=plan))
    stages = [{k:put(k+str(g)+".json",d[k]) for k in ("train","approval")}
              for g,d in enumerate(dev,1)]
    split = put("split.lock",dict(flow=flow,release=stages,held=put("held.json",test)))
    put("collection.json",dict(census=[32580]*3+[32585],errors=[],repetitions=[],
          events=dict(start=16,success=16,count=4,collection=1,assigned=1,membership=12),
          checkpoints=[dict(pin=methods()),dict(seal=split,advance=True)]))
    requests,attempts,events = [],[],[]
    stamp = "2026-01-01T00:00:00+00:00"

    def record(event,**fields):
        events.append(dict(event=event,**fields))

    def fake(jobs):
        finished,returned = [],[]
        for name,text,_,_ in jobs:
            digest = sha(text.encode())
            attempts.append(dict(event="reserved",name=name,prompt_digest=digest,utc=stamp))
            invalid = name in ("start-2","round-1-1-paired")
            usage = dict(input_tokens=13,output_tokens=8,total_tokens=21,cached_input_tokens=2,
                         reasoning_output_tokens=3)
            if name=="start-2":
                usage = dict.fromkeys(usage)
            row = dict(case=name,request=digest,requested="gpt-6.3-astra",effort="ultra",
                      status="invalid_expression" if invalid else "valid",
                      rule=None if invalid else dict(offer="x",restore="d"),
                      usage=usage,receipt_digest=sha(name.encode()),observed_model=False,
                      observed_effort=False,issues=[],reconnections=0,seconds=0,cost_usd=None)
            finished.append(dict(event=row["status"],name=name,digest=sha(pack(row)),utc=stamp))
            returned.append(row)
        attempts.extend(finished)
        requests.extend(returned)
        return returned

    programs = writer.run(lambda g,kind:dev[g-1][kind],fake,record)
    lock = dict(methods=writer.pin(),split=split,policies=put("policies.json",programs),
                requests=lines("requests.jsonl",requests),attempts=lines("attempts.jsonl",attempts),
                releases=lines("releases.jsonl",events))
    return put("programs.lock",lock)


class RoundTrip(TestCase):
    def setUp(self):
        d = TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.path = Path(d.name)
        self.signature = simulate(self.path)

    def test_counts_and_evidence_before_opening_targets(self):
        (self.path/"held.json").rename(self.path/"hidden")
        policies,plan,dev,seal,metrics = replay.authenticate(self.path,self.signature)
        summary = metrics["usage"]["all"]
        self.assertEqual(summary["valid"],37)
        self.assertIsNone(summary["usage"]["total_tokens"])
        self.assertEqual(summary["known_usage"]["total_tokens"],38*21)
        self.assertEqual(summary["missing_usage"]["total_tokens"],1)
        self.assertEqual([len(p["updates"]) for p in policies],[4]*9)
        self.assertEqual(plan["groups"],20)

    def test_tamper_caught_before_scoring(self):
        path = self.path/"requests.jsonl"
        path.write_bytes(path.read_bytes()+b" ")
        with patch.object(replay,"evaluate",side_effect=AssertionError),self.assertRaises(ValueError):
            replay.score(self.path,self.signature)

    def test_no_success_with_losses_or_missing_slots(self):
        template = {k:dict(results={m:dict(passed=True) for m in ("own","recent")})
                    for k in ("title","access")}
        self.assertTrue(replay.conclusion(template,39))
        self.assertFalse(replay.conclusion(template,38))
        template["access"]["results"]["recent"]["passed"] = False
        self.assertFalse(replay.conclusion(template,39))


if __name__=="__main__":
    main()
