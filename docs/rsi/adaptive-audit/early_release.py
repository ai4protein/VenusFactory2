"""Open only the fitting and teaching panels. Recompute the six reference priors."""
import sys

import paper_access as access
import numeric_questions as q
from rank_data import Reference, digest, need, pack
from transport import write


def checks():
    roster, committed = q.validate()
    method = committed["method"]
    size = roster["design"]["requested"] // 5
    used = set()
    for name in access.EARLY:
        rows = q.stage(name)
        need(len(rows) == size and pack(rows) == pack(access.numeric(name, method)))
        draws = {access.read(p)["draw"] for p in access.phases(name)}
        need(len(draws) == 1 and draws.isdisjoint(used))
        used.update(draws)
    ref = Reference(access.numeric("fit", method))
    return dict(inputs=access.experiment_inputs(), method=method,
                files=access.fixed(access.verify_set(access.EARLY)), size=size,
                reference=ref.export())


def exercise():
    for f in (*access.phases("support"), *access.phases("endpoint"), access.ARCHIVE):
        for location in (f, access.SHARDS / f.name):
            try:
                location.read_bytes()
            except PermissionError:
                continue
            raise ValueError("exercise failed")


def main(args):
    need(len(args) == 2 and args[0] in ("--open-teaching", "--check"))
    first = args[0] == "--open-teaching"
    files = access.phases(access.EARLY)
    inputs = [*access.COMMON, *access.EXTRA]
    outputs = []
    if first:
        inputs.extend(access.SHARDS / f.name for f in files)
        outputs = [*files, access.TRAIN]
    else:
        inputs.extend([*files, access.TRAIN])
    sys.addaudithook(access.guard(inputs, outputs))
    exercise()
    access.read(q.REVIEW, args[1])
    if first:
        access.ensure_no_late()
        access.clear((access.TRAIN, access.WRITING, access.ARCHIVE, access.AUTHOR))
        q.validate()
        access.release(access.EARLY)
    expected = checks()
    if first:
        write(access.TRAIN, expected)
    token = digest(pack(expected))
    need(access.teaching(token) == expected)
    print("teaching", expected["size"], token)


if __name__ == "__main__":
    main(sys.argv[1:])
