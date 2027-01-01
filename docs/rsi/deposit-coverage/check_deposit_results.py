"""Independent public checks for transfer. Uses Python alone unless asked to resample."""
import sys

import deposit_transfer as phases
import verify_deposit_statistics as review
import verify_access_statistics as earlier
from deposit_service import HERE, document, need, read

FILES = ("statistics.json", "means.csv", "comparisons.csv")
LOCK = HERE/"statistics.lock"


def original(key):
    measured, joint = earlier.inspect(key, False)
    _, _, _, _, _, plan = phases.verify.evidence(measured)
    need(plan == document(phases.primary.PLAN, document(phases.FIT)["original"]))
    return joint


def cross_check(info, data, cells, means, comparisons, primary, repeat, count=50_000):
    members = data["members"]
    result = review.confirm(cells, members, data["contact"], means, comparisons, info["transfer"],
                            repeat=repeat, count=count)
    external = {key: primary[key] and result[key] for key in review.REQUIRED}
    need(info["criteria"] == dict(primary=primary, sufficient_members=len(set(members)) >= 20,
                                  external=external))
    return external


def audit(digest, paths=False, repeat=False):
    seal = document(LOCK, digest)
    need(set(seal["files"]) == set(FILES))
    profile = document(HERE/FILES[0], seal["files"][FILES[0]])
    files, source = phases.bundle(seal["measurement"], paths)
    match = original(seal["primary"])
    means, comparisons = [read(HERE/k, seal["files"][k]) for k in FILES[1:]]
    passed = cross_check(profile, source, files["cells"], means, comparisons, match, repeat)
    print("external decision criteria", passed)
    return seal["measurement"], seal["primary"], passed


def run(args):
    need(1 <= len(args) <= 3 and len(set(args)) == len(args))
    key = phases.digest(args[0])
    need(set(args[1:]) <= {"--paths", "--resample", "--stopped"})
    if "--resample" in args:
        import numpy as np
        np.random.Generator(np.random.PCG64(1)).integers(2, size=1)
    sys.addaudithook(phases.checks.restrict)
    if "--stopped" in args:
        need(len(args) == 2)
        _, _, _, _, adequate = phases.verified_fit(key)
        need(not adequate and not any(f.exists() for f in (LOCK, phases.OBSERVED, phases.X, phases.Y)))
        print("fitting class minimum not met", document(phases.FIT, key)["classes"])
        return
    print("public assessment", audit(key, "--paths" in args, "--resample" in args))


if __name__ == "__main__":
    run(sys.argv[1:])
