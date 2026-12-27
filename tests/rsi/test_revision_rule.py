"""Isolated decisions with synthetic feedback, no agent credentials or network."""
from dataclasses import FrozenInstanceError, replace
import json
import unittest
from unittest.mock import patch

from agent.scientist.evidence_lab import revision_rule as rule
from agent.scientist.evidence_lab import matched_votes as m


def proposal(key, a=2, b=1):
    return rule.Offer(key, key+"-source", key+"-proposal", tuple(key+str(i) for i in range(6)),
                      (a, a), (b, b))


def program(**overrides):
    fields = json.loads(rule.CONDITIONAL)
    fields.update(overrides)
    return json.dumps(fields)


def vote(case, code, history=None):
    result, = rule.ballots([case], {"agent":rule.fit(code, history)})
    return result.votes[0][1]


class RevisionRule(unittest.TestCase):
    def test_correcting_all_three_previous_error_types(self):
        code = program(trial_weight=1, keep_weight=1,
                       trial=["add","a","miss_reject"],
                       keep=["sub",["add",["add","a","b"],"miss_withdraw"],"bad_accept"])
        for act, a, b, c, after in (("R",-1,2,5,"A"),("W",1,-2,5,"A"),("A",2,1,-5,"W")):
            with self.subTest(act=act):
                earlier = proposal("old",a,b)
                later = proposal("new",a,b)
                judges = {"base":rule.fit(code,None)}
                ballots = rule.ballots([earlier],judges)
                self.assertEqual(vote(later,code),act)
                data = rule.feedback([earlier],ballots,{"old":(c,c)},"base",expected=judges["base"])
                self.assertEqual(vote(later,code,data),after)
                opposite = rule.feedback([earlier],ballots,{"old":(-c,-c)},"base",expected=judges["base"])
                self.assertEqual(vote(later,code,opposite),act)
                self.assertEqual(vote(later,code),act)

    def test_same_observations_different_weight_rule(self):
        history = (rule.Feedback(proposal("old",1,-2),"W",(60,60)),)
        case = proposal("t",1,0)
        observed = program(trial="n", keep="miss_withdraw")
        self.assertEqual(vote(case,observed,history),"W")
        self.assertEqual(vote(case,program(trial="n",keep="miss_withdraw",keep_weight=1),history),"A")
        self.assertEqual(vote(case,program(trial="n",trial_weight=-1),history),"R")

    def test_empty_feedback_is_not_zero(self):
        item = rule.Feedback(proposal("a",0,0),"R",(0,0))
        test = proposal("b")
        code = program(trial="observed",keep="ess",keep_weight=1)
        self.assertEqual(vote(test,code),"R")
        self.assertEqual(vote(test,code,(item,)),"A")
        with self.assertRaises(ValueError):
            rule.fit(code,())

    def test_rounds_do_not_include_their_terminal_outcome(self):
        case = proposal("t")
        agent = rule.fit(rule.CONDITIONAL,None)
        ballots = rule.ballots([case],{"test":agent})
        a,b = [m.release(ballots,{"t":(c,c)})["t"]["test"] for c in (1,-1)]
        self.assertEqual(a["action"],b["action"])
        self.assertNotEqual(a["wrong"],b["wrong"])
        for changed in (replace(case,key="s"),replace(case,a=(7,11)),replace(case,source="other"),
                        replace(case,proposal="changed"),replace(case,journals=case.journals[::-1])):
            with self.assertRaises(ValueError):
                rule.feedback([changed],ballots,{"t":(3,1)},"test",expected=agent)
        with self.assertRaises(ValueError):
            rule.feedback([case],ballots,{"t":(3,1)},"other",expected=agent)

    def test_vote_cannot_be_relabeled_when_releasing_history(self):
        case = proposal("old")
        original = rule.fit(rule.POOLED,None)
        plain = m.Ballot(case.key,case.a,case.b,(("a","R"),))
        with self.assertRaises(ValueError):
            rule.feedback([case],[plain],{case.key:(3,1)},"a",expected=original)
        with self.assertRaises(ValueError):
            rule.Decision(case.key,case.a,case.b,plain.votes,proposal("changed"))
        votes = rule.ballots([case],{"a":rule.fit(rule.POOLED,None)})
        final = [3,1]
        history = rule.feedback([case],votes,{case.key:final},"a",expected=original)
        swapped = replace(votes[0],votes=(("a","R"),))
        with self.assertRaisesRegex(ValueError,"expected rule"):
            rule.feedback([case],[swapped],{case.key:final},"a",expected=original)
        final[0] = 999
        self.assertEqual(history[0].c,(3,1))

    def test_no_continuation_on_refusal(self):
        with patch.object(rule,"_decision",wraps=rule._decision) as decision:
            self.assertEqual(vote(proposal("r",-8,20),rule.CONDITIONAL),"R")
            self.assertEqual([c.args[0] for c in decision.call_args_list],["trial"])

    def test_illegal_variables_and_untrusted_code(self):
        for bad in [program(trial="b"),program(trial_weight="b0"),
                    program(keep="c"),program(keep_weight="c_sum"),
                    program(trial_weight=["import","x"]),program(trial=True),program(keep=1e9),
                    program(trial=float("nan")),program(keep=["neg"]+["a"]*40),
                    '{"trial":0,"trial":1,"keep":1,"trial_weight":1,"keep_weight":1}',
                    program(keep=["neg",["neg",["neg",["neg",["neg",["neg",
                            ["neg",["neg",["neg",["neg","a"]]]]]]]]]]),
                    "1"*8001, "__import__('os')", "null"]:
            with self.subTest(bad=bad[:40]),self.assertRaises(ValueError):
                rule.fit(bad,None)

    def test_immutable_no_shared_journal_sources_or_keys(self):
        old = proposal("old")
        data = rule.Feedback(old,"A",(2,-2))
        judge = rule.fit(rule.CONDITIONAL,(data,))
        new = proposal("new")
        for key in ("key","source","proposal","journals"):
            with self.subTest(key=key),self.assertRaisesRegex(ValueError,"overlaps"):
                rule.ballots([replace(new,**{key:getattr(old,key)})],{"f":judge})
        with self.assertRaisesRegex(ValueError,"overlaps"):
            rule.ballots([replace(new,journals=old.journals[:1]+new.journals[1:])],{"f":judge})
        duplicate = replace(data,offer=replace(old,key="alias",journals=old.journals[::-1]))
        with self.assertRaisesRegex(ValueError,"Duplicate"):
            rule.fit(rule.CONDITIONAL,(data,duplicate))
        with self.assertRaises(ValueError):
            rule.fit(rule.CONDITIONAL,[data])
        with self.assertRaises(FrozenInstanceError):
            data.action = "W"

    def test_history_weights_stay_finite_under_rescaling(self):
        item = rule.Feedback(proposal("x"),"R",(1,2))
        for weight in (1.,1e-200,5e-324):
            code = program(trial_weight=weight, keep_weight=weight,
                           trial=["sub","ess",.9],keep=["sub","ess",.9])
            self.assertEqual(vote(proposal("y"),code,(item,)),"A")

    def test_groups_and_proposal_origins_remain_consistent(self):
        left = proposal("left")
        base = proposal("right")
        judges = {"one":rule.fit(rule.POOLED,None)}
        same = replace(base,journals=left.journals)
        self.assertEqual(len(rule.ballots([left,same],judges)),2)
        for bad in (replace(base,journals=left.journals[:1]+base.journals[1:]),
                    replace(base,journals=left.journals[::-1]),
                    replace(base,proposal=left.proposal)):
            with self.assertRaises(ValueError):
                rule.ballots([left,bad],judges)
            with self.assertRaises(ValueError):
                rule.fit(rule.CONDITIONAL,tuple(rule.Feedback(o,"R",(2,2)) for o in (left,bad)))

    def test_input_contract(self):
        a = proposal("0")
        for changes in ({"a":(1,True)}, {"b":(1,10**12)}, {"a":[1,1]},
                        {"journals":("j",)*6}, {"key":""}):
            with self.assertRaises(ValueError):
                replace(a,**changes)
        for args in (([],{"a":rule.fit(rule.POOLED,None)}),([a],{}),([a],{"a":"bad"})):
            with self.assertRaises(ValueError):
                rule.ballots(*args)

    def test_chunking_preserves_results(self):
        cases = [proposal(str(i), i%7-2, i%9-5) for i in range(261)]
        history = (rule.Feedback(proposal("x"),"A",(-44,9)),)
        judges = {"pooled":rule.fit(rule.POOLED,history),
                  "new":rule.fit(program(trial_weight=["div",1,["abs",["sub","a","a0"]]]),history)}
        actual = rule.ballots(cases,judges)
        with patch.object(rule,"BATCH",7):
            self.assertEqual(rule.ballots(cases,judges),actual)
        self.assertEqual(rule.ballots(cases[::-1],judges),actual[::-1])
