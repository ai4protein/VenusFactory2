"""Seal predictions on each shorter history before releasing target outcomes."""
from concurrent.futures import ProcessPoolExecutor
from contextlib import nullcontext
from hashlib import sha256
from itertools import islice, product
from math import prod
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from source import AREA, SUBJECTS, encoded, require, sha, read
from study_runtime import editions as e
import alert_aggregate as totals
import alert_evaluate as main
import alert_paths as paths
import alert_protocol as protocol
import routing


METHOD = "c9eb9da17e4456a8678390f55a474f6992c6a744f0019c6956ea413f55271c6e"
FILES = ("METHOD.md", "prefix_forecasts.py", "prefix_totals.py", "budget_curves.py", "test_prefix.py")
SEALED = HERE/"prefix.lock"
COUNTS = HERE/"counts.lock"
LEVELS = tuple(range(5))
INNER = (1, 2, 3)
HEADINGS = tuple(f"{m}{k}" for k in INNER for m in ("D", "K"))
PATTERNS = tuple(tuple(product((0, 1), repeat=k)) for k in LEVELS)


def methods():
    require(HERE == AREA/"observations")
    e.read(HERE/"METHOD.md", METHOD)
    return e.ledger(HERE/file for file in FILES)


def integrate(values, rates):
    """Compare exact product weighting with recursive marginalization."""
    k = len(rates)
    require(k in LEVELS and len(values) == 2**k)
    require(all(e.integer(x, 10, 990) for x in (*values, *rates)))
    weights = (prod(r if bit else 1000-r for bit, r in zip(z, rates, strict=True)) for z in PATTERNS[k])
    numerator = sum(v*w for v, w in zip(values, weights, strict=True))
    direct = e.averaged(numerator, 1000**k)
    layer, scale = list(values), 1
    for r in reversed(rates):
        layer = [(1000-r)*a+r*b for a, b in zip(layer[::2], layer[1::2], strict=True)]
        scale *= 1000
    require(layer == [numerator] and direct == (layer[0]+scale//2)//scale)
    return direct


def shorter(pair, past, flags, target):
    """Earlier records outside past are unavailable to either interpreter."""
    writer, peer = pair
    k = len(flags)
    require(k in LEVELS and len(past) == k and flags in PATTERNS[k])
    q = paths.feedback.q.forecast
    oracle = paths.second.oracle
    actual = q(writer, tuple(zip(past, flags, strict=True)), target)
    inputs = oracle.view(past+(target,)*(5-k))
    cold = q(writer, (), target)
    values = []
    for z in PATTERNS[k]:
        predicted = q(writer, tuple(zip(past, z, strict=True)), target)
        first, adjusted, _, _ = oracle.predict(inputs, z+(0,)*(4-k), peer)
        require((first[k], adjusted[k]) == (cold, predicted), "inconsistent prefix prediction")
        values.append(predicted)
    require(actual == values[PATTERNS[k].index(flags)])
    rates = [c.grouped for c in past]
    require(rates == [r[2] for r in inputs[:k]])
    return (actual, integrate(values, rates)), values


def series(pair, cases, flags, prior):
    """Retain all patterns for the digest and reconcile both ends with replay."""
    require(len(cases) == 5 and len(flags) == 4)
    forecasts = prior["forecasts"]
    pairs, patterns = [], []
    for k in LEVELS:
        pred, values = shorter(pair, cases[:k], flags[:k], cases[4])
        pairs.append(pred)
        patterns.extend(values)
    require(pairs[0] == (forecasts["C"],)*2 and pairs[4] == (forecasts["D"], forecasts["K"]))
    require(len(patterns) == 31 and patterns[-16:] == prior["patterns"])
    return [x for k in INNER for x in pairs[k]], patterns


def interpreters(authors):
    histories, alternate = paths.histories(authors)
    require(sorted(histories) == sorted(alternate) == list(totals.CASES))
    return [(paths.feedback.current(histories[h]), paths.second.fallback(alternate[h])) for h in totals.CASES]


def one(arguments):
    pairs, cases, flags, programs = arguments
    require(sorted(programs) == list(totals.CASES))
    outputs = [series(pair, cases, flags, programs[name])
               for pair, name in zip(pairs, totals.CASES, strict=True)]
    return [row for row, _ in outputs], sha(encoded(outputs))


def generate(root, proof, cohort, pairs, width):
    """Check the ordered primary file once more and seal all ranges in one stream."""
    require(type(width) is int and 1 <= width <= 6)
    forecast_file = root/"forecasts.jsonl"
    earlier = main.ledger.previous.stream(forecast_file)
    work = zip(cohort, earlier, strict=True)
    runner = ProcessPoolExecutor(max_workers=width) if width > 1 else nullcontext()
    source, digest, rows = sha256(), sha256(), []
    with runner as pool:
        execute = map if pool is None else pool.map
        while batch := list(islice(work, 12)):
            tasks = []
            for item, (row, raw) in batch:
                require((row["subject"], row["index"], row["period"]) == (item.field, item.number, item.period))
                source.update(raw)
                ep = item.episode
                tasks.append((pairs, tuple(ep.cases), tuple(ep.known), row["programs"]))
            for (item, _), (values, pin) in zip(batch, execute(one, tasks), strict=True):
                digest.update(encoded([item.field, item.number, item.period, pin]))
                rows.append(values)
    require(len(rows) == len(cohort) and len(rows) == sum(proof["by_field"][f]["targets"] for f in SUBJECTS))
    require(source.hexdigest() == proof["digest"] and forecast_file.stat().st_size == proof["bytes"])
    return rows, digest.hexdigest()


def recreate(root, replay, width):
    binding, limits, proof = main.certified(replay)
    settings, authors, ranges = main.verified(read(main.PREDICTED)["evaluation"])
    require((settings, ranges) == (binding, limits))
    cohort, opening = main.cases(root, binding, limits)
    rows, pin = generate(root, proof, cohort, interpreters(authors), width)
    lock = dict(replay=replay, methods=methods(), targets=binding["targets"], digest=pin,
                histories=len(rows)*len(totals.CASES), patterns=len(rows)*len(totals.CASES)*31)
    return lock, rows, (proof, binding, cohort, opening)


def seal(fence, replay, width, create):
    if create:
        for file in (SEALED, COUNTS, main.SCORED, *main.paths().values()):
            require(not file.exists() and not file.is_symlink(), "later stage already present")
    lock = recreate(fence.root, replay, width)[0]
    return protocol.save(SEALED, lock, create)


def guard(grade=False):
    fence = main.Boundary(protocol.home(), "score" if grade else "replay")
    sys.addaudithook(fence)
    require(fence.root/"targets.local" not in fence.files)
    return fence


if __name__ == "__main__":
    mode, width, key = sys.argv[1:]
    require(__debug__ and mode in ("--check", "--record") and width in tuple("123456"))
    print("prefix", seal(guard(), routing.digest(key), int(width), mode == "--record"))
