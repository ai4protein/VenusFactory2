"""Check the credit intervention at the scale of the two assessments using artificial observations only."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from availability import home, need, pack, sha
import access_error_cost as cost
import access_error_memory as memory
import check_error_cost as check
import practice_coverage as practice


def exercise(sizes):
    data, fits = practice.examples(sizes)
    responses = practice.simulated(949)
    regular = memory.forward.library(responses)
    independent = memory.replay.programs(responses)
    requests = {}
    actions, costs = {}, []
    with TemporaryDirectory(dir=home(), prefix="mock-credit-") as directory:
        folder = Path(directory).resolve()/"fiction"
        archive, _ = practice.generate(folder, data, fits, responses, True)
        with patch("access_archive.directory", return_value=folder):
            for name in practice.TASKS:
                profile = data["references"][name]
                proofs = []
                for j, (item, facts) in enumerate(practice.stream(name, data, archive)):
                    first = memory.primary(fits[name], item, facts, regular)
                    second = memory.peer.alternative(profile, item, facts, independent)
                    need(pack(first) == pack(second))
                    proofs.append(sha(pack(first)))
                    if (j+1) % 25 == 0:
                        print("checked", name, j+1, flush=True)
                requests[name] = proofs
            labels = practice.later(sizes)
            for name in practice.TASKS:
                profile = data["references"][name]
                files, _ = practice.measurements.tabulate(practice.stream(name, data, archive), labels[name], profile)
                table = cost.columns(files["cells"], sizes[name])
                summary = cost.Summary()
                actions[name] = files["actions"]
                pairs = practice.stream(name, data, archive)
                for (item, facts), truth, pin in zip(pairs, labels[name], requests[name], strict=True):
                    events = memory.peer.alternative(profile, item, facts, independent)
                    need(sha(pack(events)) == pin)
                    summary.include(facts, events, item["known"], truth, table)
                costs.extend(summary.emit(name))
    body = cost.report(cost.KEYS+cost.COUNTS+cost.COSTS, costs)
    n = check.check(body, actions, {name: sizes[name] for name in practice.TASKS})
    need(n == 1248)
    print("artificial choices and costs", n, sha(pack(requests)+body), flush=True)


if __name__ == "__main__":
    need(sys.argv[1:] in (["--full"], ["--small"]))
    exercise(practice.COUNTS if sys.argv[1] == "--full" else dict(practice.COUNTS, supplements=3, text=3))
