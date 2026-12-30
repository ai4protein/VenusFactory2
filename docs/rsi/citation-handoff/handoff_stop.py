"""Check the fixed citation-transfer stopping decision from public counts only."""

import sys

import handoff_recheck as review
from transport import digest, need, pack

ROOT = review.ROOT
PIN = {
    "articles.json": "d458f31a5a154f7ff1845951cf5c5926a014ef4e5f26401daf414d47c75b888a",
    "identity_review.json": "eae954cf9e49336c4ecfaedf1ff8445f3f769205ff8cd342f1a6d12b7ed0cf82",
    "pairs.json": "2decadbce78792f2b04691e2d0aa7a00c50fa25e47a4c487a9d6bf88a6e23d8e",
    "years.json": "3362ee33caae3e42f75afa6882f4e58cc62d3f86f7553b9041bfb0415468ba0f",
    "years_screen.json": "58e31d2f1bd62a646495af6dbf101032515952fa600c2f74593813f60dd3329c",
}


def closed():
    for filename, checksum in PIN.items():
        path = ROOT / filename
        need(path.resolve() == path.absolute() and digest(path.read_bytes()) == checksum)
    check = review.public()
    pairs = review.pairing.public()
    need(check["advance"] is False and pairs["ready"] is False)
    need(not pairs["groups"] and pairs["donor_count"] == 0)
    need(check["counts"] == pairs["counts"] == [27, 63])
    need(tuple(review.pairing.pairs.MINIMUM) == (36, 128))
    need(check["checks"]["aliases"]["target"]["components"] == 502)
    need(pairs["retained"]["targets"] == 1530)
    margins = []
    for summary in pairs["flow"]:
        a = summary["journals"]
        total = sum(a.values())
        margins.append([total, a["insufficient_papers"], a["no_pair"], a["selected"]])
    need(margins == [[220, 178, 15, 27], [423, 334, 26, 63]])
    excluded = pairs["flow"][1]["papers"]["shared_author"]
    ceiling = margins[1][0] - margins[1][1] + excluded
    need(ceiling == 93 < review.pairing.pairs.MINIMUM[1])
    for phase in ("transfer", "successor"):
        for suffix in (".lock", "_archive.lock", "_requests.jsonl", "_attempts.jsonl"):
            p = ROOT / (phase + suffix)
            need(not p.exists() and not p.is_symlink())
    return dict(counts=pairs["counts"], ceiling=ceiling, advance=False, sources=PIN)


if __name__ == "__main__":
    sys.addaudithook(review.pairing.protected)
    need(sys.argv[1:] == ["--public"])
    result = closed()
    print("Insufficient pairs", result["counts"], "later ceiling", result["ceiling"])
    print(digest(pack(result)))
