from unittest import TestCase
from random import Random

from folds import AUDIT, DEN, M, features, profile, project


class FoldAudit(TestCase):
    def test_omitted_labels_never_change_their_own_selection_features(self):
        rng = Random(74390)
        def pred():
            return tuple(tuple(rng.randrange(6*M+1) for _ in range(48)) for _ in range(3))

        for _ in range(8):
            old, new = pred(), pred()
            truth = [[rng.randrange(2) for _ in range(4)] for _ in range(2)]
            full, folds, costs = features(old, new, truth)
            for k in range(4):
                for endpoint in (0, 1):
                    changed = [row.copy() for row in truth]
                    changed[endpoint][k] ^= 1
                    _, altered, _ = features(old, new, changed)
                    self.assertEqual(folds[k], altered[k])
                    self.assertEqual(folds[k][6:], full[6:])
            action = profile(AUDIT, [(full, folds, costs)])
            self.assertEqual(action.actions, (AUDIT.choose(full),))
            self.assertEqual(action.folds, tuple(costs[AUDIT.choose(x)][k] for k, x in enumerate(folds)))

    def test_single_correct_action(self):
        p = ((6*M,)*48, (0,)*48, (3*M,)*48)
        row = features(p, p, [[0]*4, [0]*4])
        self.assertEqual(row[0][:6], (M, 750000, 0, 0, M, M))
        self.assertEqual(row[2][0], (DEN//4,)*4)
        self.assertEqual(profile(AUDIT, [row]*2).folds, (0,)*4)

    def test_never_accept_terminal_labels(self):
        with self.assertRaises(ValueError):
            project([([0]*20, [0]*20)]*2, None, None, None)
