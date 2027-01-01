"""Synthetic list exchanges, writer contrasts and altered aggregate records."""
from copy import deepcopy
from random import Random
from statistics import fmean
from types import SimpleNamespace
import unittest

import list_exchanges as activity
from test_assessment_inputs import dummy
from test_score_edits import setup

public = activity.public


def shapes():
    words = [[0] * 12 for _ in range(80)]
    for i, row in enumerate(words):
        row[3] = 1000 * int(i % 8 == 1)
        row[6] = 1000 * int(i % 8 in (3, 5, 7))
        row[8] = 250 * int(i % 4 >= 2)
    return words


class Exchanges(unittest.TestCase):
    def test_exhaustive_boundaries(self):
        words = shapes()
        groups = activity.classes(words)
        self.assertEqual([m.bit_count() for m in groups], [20] * 4)
        rng = Random(27809)
        for _ in range(25):
            masks = [sum(1 << i for i in rng.sample(range(80), 16)) for _ in range(2)]
            before = masks[0]
            for after in masks:
                for truth in (0, 2**80 - 1, before, after, rng.getrandbits(80)):
                    counts = activity.exchange(groups, before, after, truth)
                    self.assertEqual(counts, activity.count_positions(words, before, after, truth))
                    self.assertEqual(public.check_counts(counts, 16),
                                     ((truth & before).bit_count() / 16, (truth & after).bit_count() / 16))
        for col, invalid in ((3, 1), (6, -1), (8, 1200)):
            bad = shapes()
            bad[0][col] = invalid
            with self.assertRaises(ValueError):
                activity.classes(bad)

    def test_import_and_sign(self):
        config, design = setup()
        study = activity.trial.Replays(*config)
        examples, labels = dummy(n=2)
        panel = SimpleNamespace(omit=(False,), groups=(0,), parts=lambda clean: [[0]])
        frames, primary, roles, vectors, items = {}, {}, {}, {}, []
        for ref, idx in zip(public.PANELS, examples, strict=True):
            obs, _ = examples[idx]
            vectors[idx] = words = shapes()
            inputs = activity.trial.first.t.lists.Document.load(words)
            traces = study.run(obs, inputs)
            items.append((idx, traces))
            frames[ref] = ((idx,), panel)
            roles[ref] = dict(journals=1, retained_journals=1)
            writers = []
            for case in traces:
                metrics = activity.trial.graded(case, labels[idx])["values"]
                writers.append({a: {k: z / 80 for k, z in metrics[a].items()} for a in public.ORDER})
            measures = {a: {k: fmean(row[a][k] for row in writers) for k in writers[0][a]} for a in public.ORDER}
            primary[ref] = dict(means=dict(all=measures, no_shared_author=measures), writers=writers)
        data = activity.tally(frames, iter(items), vectors, labels)
        self.assertEqual(data, activity.tally(frames, iter(items), vectors, labels, True))
        public.inspect(data, primary, roles)
        rendered = public.render(data)
        public.inspect(public.read_table(rendered), primary, roles)
        self.assertEqual(len(rendered.splitlines()), 801)
        table = public.differences(primary, design)
        self.assertEqual(len(table.splitlines()), 121)
        for bad in (rendered + b"\n", rendered.replace(b"single_plain", b"single_other", 1),
                    b"\n".join(rendered.splitlines()[:-1]) + b"\n"):
            with self.assertRaises(ValueError):
                public.read_table(bad)
        changed = deepcopy(data)
        changed[next(iter(data))][0][1] += 1
        with self.assertRaises(ValueError):
            public.inspect(changed, primary, roles)
        with self.assertRaises(ValueError):
            public.differences(primary, dict(pairs=design["pairs"][1:]))


if __name__ == "__main__":
    unittest.main()
