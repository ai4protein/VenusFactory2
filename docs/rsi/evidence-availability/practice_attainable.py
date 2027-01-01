"""Exercise both prescoring calculations at the planned dimensions on simulated paths."""
import sys

import numpy as np

from availability import need, pack, sha
import access_attainable as limits
import access_recompute as replay
import practice_coverage as practice


def example(name, data, rules):
    parameters = data["references"][name]
    for i, example in enumerate(data["tasks"][name]):
        path = replay.reconstruct(parameters, example["x"], example["known"], i, rules)
        yield example, path


def run(sizes, repeats):
    sample, _ = practice.examples(sizes)
    panel = replay.programs(practice.simulated(949))
    for name, seed in limits.stats.SEEDS.items():
        # Feed both estimators in lockstep so exactly one path per journal need be generated.
        groups = example(name, sample, panel)
        tensors, cells = [], []
        for i, (source, facts) in enumerate(groups):
            item = dict(facts, index=0)
            fields, array = limits.coefficients([(source, item)])
            keys, other = limits.peer.enumerate_costs([(source, item)])
            need(fields == keys)
            tensors.append(array)
            cells.append(other)
            if (i+1) % 24 == 0:
                print(name, i+1, flush=True)
        primary = np.concatenate(tensors, axis=2)
        direct = np.concatenate(cells, axis=2)
        low, high = limits.point_bounds(primary)
        joint = direct.sum(axis=1)
        need(np.array_equal(low, joint.min(axis=2).sum(axis=1)))
        need(np.array_equal(high, joint.max(axis=2).sum(axis=1)))
        need(np.array_equal(primary[..., :1]+primary[..., 1:] @ limits.peer.BITS.T, direct))
        draws = limits.maximum_draws(primary, seed, repeats)
        independent = limits.peer.maximum_draws(direct, seed, repeats)
        need(np.array_equal(draws, independent))
        print("artificial", name, sizes[name], repeats, sha(pack([low.tolist(), high.tolist()])+
                                                         draws.astype("<i8").tobytes()), flush=True)


if __name__ == "__main__":
    need(sys.argv[1:] in (["--small"], ["--full"]))
    if sys.argv[1] == "--full":
        run(practice.COUNTS, 50000)
    else:
        run(dict(practice.COUNTS, supplements=2, text=3), 1031)
