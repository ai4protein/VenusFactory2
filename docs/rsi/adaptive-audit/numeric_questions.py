"""Create seven separately committed sets of numeric questions. No ranker or policy."""
from collections import Counter
import os
from pathlib import Path
import re
import secrets
import sys

import pooled_assignment as a
import calendar_counts as c
import heading_review as scalar
import similarity as sim
from transport import digest, need, pack, write

ROOT, PRIVATE = c.ROOT, c.PRIVATE / "questions"
PHASES = (*a.PHASES[:-1], "support", "endpoint")
LOCK = ROOT / "pooled_questions.lock"
MANIFEST = ROOT / "sealed.json"
REVIEW = ROOT / "rebuilt.json"
SPLIT = 48
PINS = {
    "heading-link/heading_review.py": "5599a198180d2d36409306e62977f75da6c02dfa1a70efa0fc1515df15aef716",
    "citation-feedback/similarity.py": "08136c73ed6744565dfe7238cf589cdecb10024c8bb97361dc9943648b0499f8",
    "citation-feedback/transport.py": "f3b6cfd90b9a1fccb727f9cfbb5fbd6db3d09428cdf82310b58f81c13c85d4ae",
}
FILES = ("QUESTIONS.md", "numeric_questions.py", "test_questions.py", "pooled_assignment.lock")


def hex64(x):
    return isinstance(x, str) and re.fullmatch("[0-9a-f]{64}", x) is not None


def fingerprint():
    for filename, pin in PINS.items():
        need(digest(a.plain(ROOT.parent/filename).read_bytes()) == pin)
    need(Path(sim.__file__).resolve() == ROOT.parent/"citation-feedback/similarity.py")
    need(Path(scalar.__file__).resolve() == ROOT.parent/"heading-link/heading_review.py")
    return dict(files={s: digest(a.plain(ROOT/s).read_bytes()) for s in FILES}, imports=PINS,
                roles=list(PHASES), features=list(sim.FEATURES), scale=sim.SCALE, split=SPLIT)


def plan():
    need(a.read(LOCK) == fingerprint())
    return digest(pack([digest(LOCK.read_bytes()), digest(a.ROSTER.read_bytes())]))


def shuffle(seed, *keys):
    """Order the twelve independent position labels using a different domain per draw."""
    need(hex64(seed))
    hashes = [digest(pack([seed, *keys, i])) for i in range(12)]
    need(len(set(hashes)) == 12)
    return sorted(range(12), key=hashes.__getitem__)


def schedule(width):
    if width == 36:
        return {"audit": (0, 0, 12), "delay": (1, 0, 5), "held": (2, 0, 12)}
    need(width == 24)
    return {"audit": (0, 0, 7), "delay": (0, 7, 12), "held": (1, 0, 12)}


def blocks(name):
    need(name in PHASES)
    if name == "support":
        return ("audit", "delay")
    if name == "endpoint":
        return ("held",)
    return ("audit", "delay", "held")


def index_for(name, rows):
    wanted = "evaluate" if name in ("support", "endpoint") else name
    return [j for j, r in enumerate(rows) if r["stage"] == wanted]


def feature_array(titles, main, extra, reference=False):
    if reference:
        return scalar.reference(titles, main, extra)
    df = Counter(w for doc in titles for w in set(doc))
    lib = sim.Library(titles, {w for w, n in df.items() if n >= 3})
    values = lib.score(tuple(reversed(main)), tuple(extra))
    return [list(row) for row in values]


def example(panel, loc, key, seed, reference):
    j, side, i = loc
    order = shuffle(seed, key, j, side, "query")
    options = shuffle(seed, key, j, side, i, "options")
    idx = order[i]
    truth = options.index(idx)
    titles = [panel[k][0] for k in options]
    main, extra = panel[idx][1]
    features = feature_array(titles, main, extra, reference)
    return [truth, features]


def one(name, j, row, records, key, seed, reference):
    sides = row["panels"]
    layout = schedule(12 * len(sides))
    series = {}
    for block in blocks(name):
        side, start, end = layout[block]
        panel = [records[i] for i in sides[side]]
        series[block] = [example(panel, (j, side, k), key, seed, reference)
                         for k in range(start, end)]
    return series


def check_rows(name, data, width):
    layout = schedule(width)
    for row in data:
        need(set(row) == set(blocks(name)))
        for group in blocks(name):
            _, k, end = layout[group]
            need(len(row[group]) == end-k)
            for truth, matrix in row[group]:
                need(type(truth) is int and 0 <= truth < 12 and len(matrix) == 12)
                for v in matrix:
                    need(len(v) == 12 and all(type(x) is int and 0 <= x <= sim.SCALE for x in v))
                need(all(max(col) in (0, sim.SCALE) for col in zip(*matrix, strict=True)))


def shard(name, seq):
    need(name in PHASES and type(seq) is int and 0 <= seq < 8)
    return f"questions_{name}_{seq:02}.json"


def build(roster, mapped, name, seed, key, reference):
    width = roster["design"]["papers"]
    index = index_for(name, roster["rows"])
    need(0 < len(index) <= SPLIT * 8)
    for seq, left in enumerate(range(0, len(index), SPLIT)):
        ids = index[left:left+SPLIT]
        data = [one(name, i, roster["rows"][i], mapped, key, seed, reference) for i in ids]
        check_rows(name, data, width)
        yield shard(name, seq), dict(method=key, name=name, ids=ids, rows=data, draw=seed)


def projected(roster):
    source = a.source
    selected = {s for r in roster["rows"] for p in r["panels"] for s in p}
    kept = {}
    for i, row in source.scan(source.public()):
        if i in selected:
            year, authors, tokens, words, _ = row[-1]
            need(i not in kept and authors and 2010 <= year <= 2019)
            kept[i] = (tokens, words)
    need(selected == set(kept))
    return kept


def process(reference):
    need(not REVIEW.exists())
    roster = a.public()
    key = plan()
    if reference:
        manifest = a.read(MANIFEST)
        need(manifest["method"] == key)
        salts = {name: a.read(PRIVATE / shard(name, 0))["draw"] for name in PHASES}
    else:
        need(not PRIVATE.exists() and not MANIFEST.exists())
        a.plain(PRIVATE).mkdir()
        salts = {name: secrets.token_hex(32) for name in PHASES}
    need(len(set(salts.values())) == len(PHASES))
    kept = projected(roster)
    records = {}
    for name, seed in salts.items():
        checks = {}
        for filename, data in build(roster, kept, name, seed, key, reference):
            raw = pack(data)
            need(len(raw) < 4_000_000)
            f = a.plain(PRIVATE/filename)
            if not reference:
                write(f, data)
            need(raw == f.read_bytes())
            checks[filename] = digest(raw)
        records[name] = checks
    result = dict(method=key, sources=len(kept), commitments=records)
    if reference:
        need(pack(manifest) == pack(result))
        fact = dict(manifest=digest(pack(result)), scalar=PINS["heading-link/heading_review.py"],
                    sets=len(PHASES), verified=sum(len(v) for v in records.values()))
        write(REVIEW, fact)
    else:
        write(MANIFEST, result)
    print("reconstructed" if reference else "committed", digest(pack(result)), len(kept))


def validate():
    roster = a.public()
    fact = a.read(REVIEW)
    committed = a.read(MANIFEST)
    need(committed["method"] == plan() and fact["manifest"] == digest(pack(committed)))
    need(committed["sources"] == roster["design"]["papers"] * len(roster["rows"]))
    need(fact["sets"] == len(PHASES) and fact["scalar"] == PINS["heading-link/heading_review.py"])
    need(set(committed["commitments"]) == set(PHASES))
    count = 0
    for name in PHASES:
        files = committed["commitments"][name]
        n = len(index_for(name, roster["rows"]))
        need(set(files) == {shard(name, s) for s in range((n+SPLIT-1)//SPLIT)})
        need(all(hex64(v) for v in files.values()))
        count += len(files)
    need(count == fact["verified"])
    return roster, committed


def stage(name, private=False):
    roster, committed = validate()
    ids = index_for(name, roster["rows"])
    folder = PRIVATE if private else ROOT
    data = []
    draw = None
    for seq, (filename, pin) in enumerate(sorted(committed["commitments"][name].items())):
        need(filename == shard(name, seq))
        part = a.read(folder/filename)
        need(digest(pack(part)) == pin and part["method"] == committed["method"])
        need(part["ids"] == ids[seq*SPLIT:(seq+1)*SPLIT])
        need(part["name"] == name and len(part["rows"]) == len(part["ids"]))
        need(hex64(part["draw"]) and draw in (None, part["draw"]))
        draw = part["draw"]
        data.extend(part["rows"])
    need(len(data) == len(ids))
    check_rows(name, data, roster["design"]["papers"])
    return data


def isolate(event, args):
    if event in ("socket.connect", "socket.getaddrinfo", "subprocess.Popen", "os.system"):
        raise PermissionError("offline projection")
    if event == "open" and isinstance(args[0], (str, bytes, os.PathLike)):
        p = Path(os.path.abspath(os.fsdecode(args[0])))
        if p.name.endswith(".keys.json") and p.parent not in (c.PRIVATE/"projection", c.PRIVATE/"calendar"):
            if p.parent != a.source.folder() or p.is_symlink() or p.resolve() != p:
                raise PermissionError("unknown projection cache")
            return
        if p.is_relative_to(ROOT.parents[3]):
            allowed = (p in (c.h.PUB/"scope_log.json", c.h.TOPICS)
                       or p.is_relative_to(PRIVATE) or p.is_relative_to(c.PRIVATE / "projection")
                       or (p.parent == ROOT and (p.suffix in (".py", ".md", ".lock") or p.name in {
                           "sealed.json", "assignment.json", "capacity.json", "rebuilt.json",
                           "sample_requests.jsonl", "calendar.json", "collection.json",
                           "pilot_requests.jsonl", "pooled_capacity.json", "pooled_collection.json",
                           "eligibility.json", "insufficient.json", "extra_requests.jsonl"})) or p.is_relative_to(ROOT.parent) and p.suffix == ".py")
            if not allowed:
                raise PermissionError("not a sample input")


def main(argv):
    sys.addaudithook(isolate)
    if argv == ["--plan"]:
        need(not LOCK.exists() and not PRIVATE.exists() and not MANIFEST.exists())
        write(LOCK, fingerprint())
        print("question protocol", digest(LOCK.read_bytes()))
        return
    need(len(argv) == 2 and argv[0] in ("--seal", "--verify"))
    need(hex64(argv[1]) and argv[1] == digest(LOCK.read_bytes()))
    process(argv[0] == "--verify")


if __name__ == "__main__":
    main(sys.argv[1:])
