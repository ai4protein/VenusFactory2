"""End-to-end synthetic checks of release artifacts, including failed slots."""
from unittest import TestCase
from rounds import sha,pack
import json
from test_protocol import sample
import assess
import evolve
import late_credit
import transitions


class Accounting(TestCase):
    def test_later_panel(self):
        events = []

        def send(jobs):
            receipts = []
            for name,body,_,parse in jobs:
                g = int(name[-1])
                status = "failed_delivery" if name.endswith("reassigned-2") else "valid"
                decision = ("install","keep","restore","keep")[g-1]
                candidate = parse(dict(mix=str(g),gate="u",move=decision,prediction="refusal"))
                receipts.append(dict(case=name,request=sha(body.encode()),effort="ultra",
                                     requested="gpt-6.3-astra",status=status,
                                     rule=candidate if status=="valid" else None))
            return receipts

        original, new = sample(423),sample(9876)
        frozen = json.loads(pack(evolve.run(original,send,events.append)))
        result,_ = assess.assess(frozen,original,new)
        change = transitions.profile(frozen,new,result)
        for arm in ("linked","reassigned","uninformed"):
            for i,entry in enumerate(change["summary"][arm]):
                self.assertAlmostEqual(entry["mixture"]+entry["gate"],entry["change"])
                self.assertAlmostEqual(entry["change"],result["trajectory"][arm][i+1]
                                       -result["trajectory"][arm][i])
        credit = late_credit.summarize(frozen,events,result)
        self.assertEqual(credit["linked"]["early"]["exposure"]["informed_valid"],9)
        self.assertEqual(credit["uninformed"]["early"]["exposure"]["withheld"],9)
        self.assertEqual(credit["reassigned"]["early"]["status"]["failed_delivery"],3)
        self.assertEqual(credit["linked"]["steps"]["4"]["exposure"]["no_later_wave"],3)
        events[9]["review"]["choice"]="keep"
        with self.assertRaises(ValueError):
            late_credit.summarize(frozen,events,result)
