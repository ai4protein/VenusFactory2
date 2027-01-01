"""Calculate the prespecified external contrasts after independent cost verification."""
import sys

import check_deposit_results as review
import deposit_statistics as stat
from deposit_service import HERE, need, pack, put


def evaluate(cells, data, primary, repetitions=50_000):
    means, comparisons, transfer = stat.calculate(cells, data["members"], data["contact"], trials=repetitions)
    claims = stat.evidence(transfer, primary)
    info = dict(transfer=transfer, criteria=claims)
    review.cross_check(info, data, cells, means, comparisons, primary, False, repetitions)
    return info, means, comparisons


def run(args):
    need(len(args) == 3 and args[0] in ("--record", "--check"))
    create = args[0] == "--record"
    measured, original = map(review.phases.digest, args[1:])
    if create:
        need(not review.LOCK.exists() and not any((HERE/name).exists() for name in review.FILES))
    files, data = review.phases.bundle(measured)
    primary = review.original(original)
    info, means, table = evaluate(files["cells"], data, primary)
    for name, row in info["transfer"]["analysis"].items():
        print(name, row["repetitions"], row["families"], flush=True)
    outputs = zip(review.FILES, (pack(info), means, table), strict=True)
    digests = {k: put(HERE/k, raw, create) for k, raw in outputs}
    receipt = dict(measurement=measured, primary=original, files=digests)
    print("claims", info["criteria"])
    print("transfer statistics", put(review.LOCK, pack(receipt), create))


if __name__ == "__main__":
    run(sys.argv[1:])
