"""Check all reported year and pairing counts against the authenticated private roster."""
from collections import Counter
from literature_http import HERE, document, home, need, read, sha
import check_allocation as verify

SAMPLE = "ce3a21a17bc918d1afb81e9bc96325aa840388f976ecbac17411bec97b5b65e8"
ARCHIVE = "94ee02b274cf26f71d35e45a94184133bdfa6fab6dd2d7de25f4d26e17198a7d"
ORDER = "91f6b31a5deefb8c6b4a78dc8147770f1f8f53076f355b2e82f8e6abe54e7a92"
YEARS = list(range(2016, 2026))
EXPECTED = {
    "keyword": ([4, 3, 6, 14, 19, 16, 27, 41, 41, 45], [90, 42, 84], 8, 4),
    "title": ([4, 4, 4, 14, 21, 24, 33, 38, 23, 51], [82, 32, 102], 10, 1),
}


def review(data, manifest):
    summary = verify.validate(data, verify.sample_articles.old(), manifest["sample"])
    need(summary["order_digest"] == ORDER and summary["pairs"] == 495 and not summary["unmatched"])
    articles = {r["key"]: r for r in data["records"]}
    need(len(articles) == 8000)
    first = {k: n for k, n in manifest["flow"]["total"]["first"].items() if n}
    need(first == dict(notice=179, no_title=67, keywords=2240, short=232, web=3, catalogue=1299,
                       second_input=1093, additional=809, citation_references=30, eligible=2048))
    need(Counter(r["reason"] for r in articles.values()) == first)
    need(sum(len(r["reasons"]) > 1 for r in articles.values()) == 3149)
    need(sum("web" in r["reasons"] for r in articles.values()) == 12)
    need(Counter(r["year"] for r in articles.values()) == dict.fromkeys(YEARS, 800))
    counts = Counter(r["year"] for r in articles.values() if r["reason"] == "eligible")
    need([counts[k] for k in YEARS] == [48, 34, 45, 110, 210, 213, 243, 326, 357, 462])
    for name, expected in EXPECTED.items():
        cohort = [r for r in data["roster"] if r["role"] == name]
        dates = Counter(articles[r["target"]]["year"] for r in cohort)
        outcome = [dates[y] for y in YEARS]
        counts = [0, 0, 0]
        same = subset = 0
        for r in cohort:
            left, right = [articles[r[k]] for k in ("support", "target")]
            a, b = left["year"], right["year"]
            counts[1 + (b > a) - (b < a)] += 1
            if set(left["people"]).intersection(right["people"]):
                same += 1
                subset += int(not r["omit"])
        need((outcome, counts, same, subset) == expected)
        need(len(cohort) == sum(outcome) == 216)
    return summary


def run():
    document(HERE / "recovered.json", ARCHIVE)
    manifest = document(HERE / "sampling.json", SAMPLE)
    info = review(document(home() / "allocation.json", manifest["private"]), manifest)
    need(document(HERE / "allocation.lock") == dict(sample=SAMPLE, code={name: sha(read(HERE / name)) for name in
         ("read_positions.py", "check_allocation.py", "test_check_allocation.py")}, **info))
    print("article counts checked", info["pairs"], info["counts"], info["order_digest"])


if __name__ == "__main__":
    run()
