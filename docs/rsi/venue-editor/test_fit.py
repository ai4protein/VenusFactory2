"""Cover the complete estimator handoff with random numerical fixtures."""
from copy import deepcopy
from pathlib import Path
import random
from tempfile import TemporaryDirectory
import unittest

import fit_venues as f


def make(n, seed):
    rng = random.Random(seed)
    rows, outcomes = [], []
    for i in range(n):
        topics, values = [], []
        for t in rng.sample(range(24), rng.randint(2,11)):
            terms, grams = rng.randint(1,7), rng.randint(0,14)
            hit,roots = rng.randint(0,terms),rng.randint(0,terms)
            phrase = int(hit==terms and rng.random()<.5)
            protein = int(t%4==1)
            topics.append([str(t),terms,hit,roots,rng.randint(0,roots),grams,
                           rng.randint(0,grams),phrase,protein])
            major = rng.random()<.14+.46*hit/terms+.06*protein
            values.append([major,major and rng.random()<.75])
        rows.append(dict(journal=str(i//48),words=rng.randint(4,25),topics=topics))
        outcomes.append(values)
    return rows,outcomes


class Estimators(unittest.TestCase):
    def test_fit_predict_and_independent_check(self):
        x,y = make(432,129)
        model = f.fit(x,y)
        f.check_panel.verify_fit(x,y,model)
        wrong = deepcopy(model)
        wrong["title"]["beta"][0]+=.001
        with self.assertRaises(ValueError):
            f.check_panel.verify_fit(x,y,wrong)
        dev,labels = make(48*12,130)
        for column in (0,1):
            panel = f.build(dev,labels,model,column)
            audit = f.check_panel.verify(dev,labels,model,column,panel)
            self.assertTrue(audit["verified"])
            summary = f.support.summarize(panel)
            self.assertTrue(f.check_support.verify(panel,summary)["verified"])
            panel["quarters"]["title"][0][1][0][0]+=10
            with self.assertRaises(ValueError):
                f.check_panel.verify(dev,labels,model,column,panel)

    def test_archive_checks_rows_and_flags(self):
        rows,y = make(48,200)
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            def save(file,v):
                data = f.source.encoded(v)
                (path/file).write_bytes(data)
                return f.records.digest(data)
            save("roster.json",dict(dev=dict(records=f.records.digest(f.source.encoded(rows)))))
            save("routing.json",dict(dev=save("dev-outcomes.json",y)))
            self.assertEqual(f.labels("dev",rows,path),y)
            with self.assertRaisesRegex(ValueError,"publication order"):
                f.labels("dev",rows[::-1],path)
            y[0][0] = [False,True]
            checksum = save("dev-outcomes.json",y)
            with self.assertRaisesRegex(ValueError,"outcome order"):
                f.labels("dev",rows,path)
            save("routing.json",dict(dev=checksum))
            with self.assertRaisesRegex(ValueError,"invalid projection"):
                f.labels("dev",rows,path)


if __name__=="__main__":
    unittest.main()
