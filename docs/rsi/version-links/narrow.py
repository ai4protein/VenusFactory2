"""Fixed first recommendations and anonymous features for the narrower library."""
from operator import itemgetter

from ceilings import validate_dates
from rank import Index, METHODS, RRF_OFFSET
from reader import digest, require

LITERAL = frozenset(digest("record-link/v1/"+s)[:24] for s in ("protein", "proteins"))
VOTERS = tuple(m for m in METHODS if m != "rrf")
MAX_FUSION = len(VOTERS)/(RRF_OFFSET+1)


def _recommend(index, docs, eligible, query, literal):
    # The output limit does not alter the index's reranking and fusion windows.
    ranks = index.top(query, eligible, k=2)
    if not ranks["rrf"]:
        return None, None
    first, score = ranks["rrf"][0]
    runner = ranks["rrf"][1][1] if len(ranks["rrf"]) > 1 else 0.0
    votes = sum(bool(ranks[m]) and ranks[m][0][0] == first for m in VOTERS)
    tokens = docs[first]

    # Score this pair even if absent from a contributor's first 30. Restrict
    # eligibility only: document frequencies and title lengths stay frozen.
    direct = index.top(query, {first}, k=1)

    def similarity(method):
        return direct[method][0][1] if direct[method] else 0.0

    left, right = set(query), set(tokens)
    short, long = sorted((len(query), len(tokens)))
    # Five rounded 1/61 votes can sum to one ulp above the rounded 5/61.
    features = [float(literal), float(query == tokens), similarity("tfidf"),
                similarity("bigram"), similarity("edit"), min(1.0, score/MAX_FUSION),
                min(1.0, (score-runner)/MAX_FUSION), votes/len(VOTERS), short/long,
                len(left & right)/len(left | right)]
    require(all(0.0 <= x <= 1.0 for x in features), "invalid recommendation features")
    return first, features


def build(pairs) -> list[dict]:
    """Keep every broad query in input order, including abstentions and misses."""
    rows = list(pairs)
    validate_dates(rows)
    require(len({r["q"] for r in rows}) == len({r["doc"] for r in rows}) == len(rows),
            "not a matching")
    require(all(type(r["literal"]) is bool for r in rows), "invalid literal flag")
    docs = {r["doc"]: tuple(r["tokens"]) for r in rows if not LITERAL.isdisjoint(r["tokens"])}
    index = Index(docs)
    roster = sorted((r["available"], r["doc"]) for r in rows if r["doc"] in docs)
    eligible = set()
    proposals = {}
    for row in sorted(rows, key=itemgetter("asof")):
        while len(eligible) < len(roster) and roster[len(eligible)][0] <= row["asof"]:
            eligible.add(roster[len(eligible)][1])
        proposals[row["q"]] = _recommend(index, docs, eligible, tuple(row["query"]), row["literal"])

    # Join the reported counterpart only after freezing every recommendation.
    result = []
    for row in rows:
        first, features = proposals[row["q"]]
        available = row["doc"] in docs and row["available"] <= row["asof"]
        result.append(dict(q=row["q"], journal=row["journal"], year=row["year"],
                           literal=row["literal"], available=available, nonempty=first is not None,
                           correct=first is not None and first == row["doc"], features=features))
    return result
