"""Document grouping boundaries and the two-stage freeze for bibliographic transfer."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from scripts.evidence_lab import evaluate_operator_biblio as study
from test_evaluate_feedback_operator import answer, development
from test_operator_fork_scores import inputs as packets


class Eligibility(TestCase):
    def test_source_tails_and_collisions(self):
        u = study.sources
        names={str(i):f"identifier {i}" for i in range(1,6*180+1)}
        sources={s:{str(i+180*j) for i in range(1,181)} for j,s in enumerate(u.ORDER)}
        meta,training,groups=u.partition(sources,names)
        self.assertEqual(meta["groups"],6)
        self.assertEqual(meta["training"],162)
        self.assertEqual(len(set(training).union(*groups)),1062)
        self.assertEqual(meta["group_sources"],list(u.ORDER))
        self.assertTrue(all(row["remainder"]==3 for row in meta["sources"].values()))
        names["1"]=names["2"]
        with self.assertRaises(ValueError):
            u.partition(sources,names)
        names["1"]="one"
        sources["MOUSE"].add("181")
        with self.assertRaises(ValueError):
            u.partition(sources,names)

    def test_precedence(self):
        u=study.sources
        names=dict(a="collision",b="collision",c="",d="old",e="kept")
        earlier=[{u.titles._title_hash("collision")},set(),{u.titles._title_hash("old")}]
        keep,log=u.screen(list("abcdef"),names,earlier)
        self.assertEqual(keep,dict(e="kept"))
        self.assertEqual(log["omitted"]["a"],["historical_title","duplicate_title"])
        self.assertEqual(log["omitted"]["c"],["empty_title"])
        self.assertEqual(log["omitted"]["d"],["upclass_title"])
        self.assertEqual(log["omitted"]["f"],["not_returned"])


class Transfer(TestCase):
    def test_both_experiments(self):
        with TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
            root=Path(tmp)
            x=root/"primary"
            y=x/"forks"
            z=x/"replication"
            y.mkdir(parents=True)
            z.mkdir()
            with (patch.object(study,"BASE",z),patch.object(study.primary,"BASE",x),
                  patch.object(study.primary,"ROOT",root),patch.object(study.run,"BASE",x),
                  patch.object(study.forks,"BASE",y),patch.object(study.companion,"BASE",y),
                  patch.object(study.run,"inputs",return_value={}),
                  patch.object(study.run.episodes,"development",side_effect=development),
                  patch.object(study,"inputs",return_value={"study":"untouched"})):
                meta=dict(groups=300,group_sources=["MOUSE"]*300)
                rows=[dict(topic=i,reviews=[[[0]*16 for _ in range(3)] for _ in range(10)])
                      for i in range(1,301)]
                history=study.run.collect(answer,workers=2)["histories"]
                (x/"frozen.json").write_bytes(b"{}")
                with (patch.object(study.sources,"prepare",return_value=(meta, [], [], {}, {})),
                      patch.object(study.ranking,"rank",return_value=rows) as rank,
                      patch.object(study.independent,"verify",return_value={"test":True}),
                      patch.object(study.primary,"prepare",return_value=history),
                      patch.object(study.forks,"collect",return_value=packets()[0])):
                    study.seal(root)
                    self.assertFalse(rank.called)
                    with self.assertRaises((ValueError,FileNotFoundError)):
                        study.check_record(True)
                    for key in ("methods","locked"):
                        (y/(key+".json")).write_bytes(b"{}")
                    refs=study.primary.files([y/"methods.json",y/"locked.json"])
                    study.companion.record("frozen",refs,True)
                    study.check_record(True)
                    self.assertFalse(rank.called)
                    study.evaluate(root,True)
                    study.evaluate()
                    rank.assert_called_once()
                    self.assertFalse(study.read("summary")["criteria"]["support"])
                    self.assertFalse(study.read("fork_summary")["criteria"]["generation_benefit"])
                    self.assertEqual(study.read("fork_summary")["checks"]["verified_losses"],60000)
                    with self.assertRaises(ValueError):
                        study.evaluate(root,True)
                    (z/"inventory.json").write_bytes(b"{}")
                    with self.assertRaises(ValueError):
                        study.evaluate()
