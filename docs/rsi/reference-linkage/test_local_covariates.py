import random
import unittest

import coding
from local_covariates import score
from test_reading import review,sample


class Equivalence(unittest.TestCase):
    def test_article(self):
        raw=coding.reading.read_article(review(),sample())
        _,obj=coding.project(raw)
        panel=list(range(12))
        model=coding.fields.Library([ref["words"] for ref in raw["references"][:12]],raw["citing"])
        for k,item in enumerate(raw["anchors"]):
            self.assertEqual(model.score(item["pre"],item["post"]),score(obj,panel,k))

    def test_random(self):
        rng=random.Random(230107)
        lex=["book","books","entry","entries","apple","tall","window","catalog","artist","actors",
             "history","chronology","chronologies","ox","children","glass","passes","longstreet",
             "coast","coasts","canal","canals","street","participant","magazine","river","canopy"]
        for _ in range(48):
            raw=coding.reading.read_article(review(35),sample())
            raw["citing"]=rng.choices(lex,k=4)
            for ref in raw["references"]:
                ref["words"]=rng.choices(lex,k=rng.randint(3,60))
            for i,item in enumerate(raw["anchors"]):
                n=rng.randint(0,26)
                m=rng.randint(max(0,6-n),12)
                item.update(pre=rng.choices(lex,k=n),post=rng.choices(lex,k=m))
            _,obj=coding.project(raw)
            for j in range(5):
                panel=rng.sample(range(35),12)
                model=coding.fields.Library([raw["references"][k]["words"] for k in panel],raw["citing"])
                item=raw["anchors"][j]
                expected=model.score(item["pre"],item["post"])
                self.assertEqual(expected,score(obj,panel,j))

    def test_exclusions(self):
        _,obj=coding.summary(review(),sample())
        for panel,i in ((list(range(12)),99),([1]*12,0),(list(range(11))+[-1],0)):
            with self.assertRaises(ValueError):
                score(obj,panel,i)
