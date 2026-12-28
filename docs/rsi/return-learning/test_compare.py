"""Synthetic cross-implementation checks. No live samples or model calls."""
from itertools import product
from unittest import TestCase, main
from random import Random
from compare import Program, DEFAULT, FIXED, cases, shuffle, preview, elect, review


class Both(TestCase):
    def test_conditional_history(self):
        programs = [DEFAULT,Program(dict(offer=["add","r",["div","x",7]],
                  restore=["add",["sub","wrong","miss"],["div","d",["add",0.3,"n"]]])),
                  Program(dict(offer=["ifpos",["sub","x","y"],"x","c"],
                   restore=["add","m",["sub","rate",["max","bias","t"]]]))]
        data = tuple(product(range(4),repeat=4))
        for mode in FIXED:
            for p in programs:
                for n in (0,6,32):
                    out = cases(p,data[::7][:n],data,mode)
                    self.assertEqual(len(out),256)
                    # z cannot change anything from proposal to the signed decision.
                    for j in range(0,256,4):
                        for key in ("r","c","q","score","prediction","restore","b","d"):
                            self.assertEqual(len({r[key] for r in out[j:j+4]}),1)

    def test_shuffle_and_approval_veto(self):
        rng = Random(333)
        data = tuple(tuple(rng.randrange(4) for j in range(4)) for i in range(36))
        fake = shuffle(data,260530)
        self.assertNotEqual(fake,data)
        self.assertEqual([r[:3] for r in fake],[r[:3] for r in data])
        self.assertEqual(sorted((r[0],r[3]) for r in fake),sorted((r[0],r[3]) for r in data))
        self.assertNotEqual(preview(DEFAULT,data),preview(DEFAULT,fake))
        parent = Program(dict(offer=0,restore=0))
        history = (parent,DEFAULT)
        self.assertEqual(elect(history,None,data[:24])[0],history)
        self.assertEqual(elect((DEFAULT,),DEFAULT,data[:24])[1]["choice"],"hold")
        self.assertEqual(elect(history,parent,data[:24])[1]["choice"],
                         "return" if review(parent,data[:24])<review(DEFAULT,data[:24]) else "hold")


if __name__=="__main__":
    main()
