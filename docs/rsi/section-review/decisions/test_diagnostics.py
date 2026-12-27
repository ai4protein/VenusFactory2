import unittest
from itertools import product
import gate
import effects
from diagnostics import diagnostics
from test_gate import journal


class Credit(unittest.TestCase):
    def test_only_joint(self):
        # On W1, methods tie. W2 always favors method 1.
        # The old policy rejects all and would keep an installed candidate.
        # One new rule installs all, then corrects towards the W0 winner.
        rows=[journal((1,0,1))]*3
        line={k:gate.BASELINES["never"] for k in effects.LABELS}
        line["g3_linked"]=gate.policy("+01ooo","+01voo")
        rules=[line]*3
        table=effects.report(rows,[0,1,2],rules,[0,1,2],100)
        result=diagnostics(rows,rules,table)
        delta=result["decomposition"]["g3_linked_minus_g0"]
        self.assertEqual(delta["hybrids"]["interaction"],delta["real"])
        self.assertGreater(delta["real"],0)
        self.assertEqual(delta["hybrids"]["admit_credit"],delta["hybrids"]["restore_credit"])
        self.assertEqual(result["matched_steps"][:2],[0,0])
        self.assertAlmostEqual(result["slope_difference"],.3*result["matched_steps"][2])
