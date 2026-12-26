"""Synthetic fixtures only. These tests never locate or read a real retrieval collection."""
from pathlib import Path

import pytest

from scripts.evidence_lab import screen_2019_corpus as study


def judgments(file, pools):
    with file.open("w", encoding="utf8", newline="\n") as stream:
        for topic, records in pools.items():
            for pmid, label in records.items():
                stream.write(f"{topic} 0 {pmid} {label}\n")


def fake_inputs(tmp_path):
    old, new = tmp_path / "old", tmp_path / "new"
    old.mkdir()
    new.mkdir()
    judgments(old / study.OLD[2017], {"oldA": dict.fromkeys([*range(1, 10), 1001], 0)})
    judgments(old / study.OLD[2018], {"oldB": dict.fromkeys(range(100, 160), 0)})
    (old / study.EXCLUDED).write_text("01000\n1000\n")
    pools = {
        "DTA": {"d": {w: int(1004 <= w <= 1007) for w in range(1000, 1104)},
                "small": dict.fromkeys(range(5000, 5099), 1)},
        "Intervention": {"i": {w: int(2000 <= w <= 2003) for w in [1002, *range(2000, 2100)]},
                         "rare": dict.fromkeys(range(6000, 6100), 0)},
        "Prognosis": {"p": dict.fromkeys([1003, *range(3000, 3100)], 1)},
        "Qualitative": {"q": dict.fromkeys(range(4000, 4100), 1)},
    }
    for domain, topics in pools.items():
        judgments(old / study.QRELS[domain], topics)
        for k, name in enumerate(study.RUNS.get(domain, {}).values()):
            with (new / name).open("w", encoding="utf8", newline="\n") as stream:
                for topic, records in topics.items():
                    order = sorted(records, reverse=(k % 2 == 0))
                    # Invert line order deliberately. Numeric ranks control selection.
                    for rank, pmid in reversed(list(enumerate(order, k % 2))):
                        stream.write(f"{topic} Q0 {pmid} {rank} 0.0 example\n")
    return old, new


def test_full_synthetic_selection_and_accounting(tmp_path):
    old, new = fake_inputs(tmp_path)
    # A file from the wrong judgment level must never be used.
    (old / "full.test.dta.abs.2019.qrels").write_text("invalid\n")
    out = study.corpus(old, new)
    assert len(out["inputs"]) == 15
    assert all(len(info["sha256"]) == 64 for info in out["inputs"].values())
    assert out["inputs"][study.EXCLUDED]["duplicates"] == 1
    assert out["inputs"][study.EXCLUDED]["leading_zero_pmids"] == 1
    expected = dict(n=100, positives=4, budget=20, parent=0, **{"Chi-Squared": 4, "Log_Likelihood": 0, "Odds_Ratio": 4})
    assert out["rows"] == [dict(expected, topic="d", family="d", domain="DTA"),
                           dict(expected, topic="i", family="i", domain="Intervention")]
    assert out["removed_pairs"] == dict(old_component=0, old_pmid=1, synergy=1, shared_2019=4, ineligible_topic=399)
    assert out["excluded_topics_by_reason"] == dict(out_of_scope_domain=2, under_100=1, under_four_inclusions=1)
    assert out["multiple_topic_pmids"] == 2
    assert study.corpus(old, new) == out


def test_transitive_components_use_all_years_and_exact_twenty_percent():
    nodes = {
        (2017, "test", "x"): dict.fromkeys(range(1, 11)),
        (2018, "test", "y"): dict.fromkeys(range(9, 19)),
        (2019, "Prognosis", "y"): dict.fromkeys(range(101, 111)),
        (2019, "DTA", "b"): dict.fromkeys(range(109, 119)),
        (2019, "Intervention", "a"): dict.fromkeys(range(117, 127)),
        (2019, "DTA", "other"): dict.fromkeys(range(126, 136)),
    }
    groups, edges = study._components(nodes)
    assert len(edges) == 4
    assert groups[2019, "DTA", "b"] == groups[2019, "Intervention", "a"] == ("a", True)
    assert groups[2019, "DTA", "other"] == ("other", False)


def test_matching_old_topic_excludes_whole_pool_before_pmid_filter(tmp_path):
    old, new = fake_inputs(tmp_path)
    judgments(old / study.OLD[2018], {"d": dict.fromkeys(range(50, 80), 0)})
    report = study.corpus(old, new)
    assert [row["topic"] for row in report["rows"]] == ["i"]
    assert report["removed_pairs"]["old_component"] == 104
    # A shared item in an already excluded topic must still leave the other pool.
    assert report["rows"][0]["n"] == 100


@pytest.mark.parametrize("role", study.COLUMNS)
def test_missing_rank_in_ineligible_pool_still_fails(tmp_path, role):
    old, new = fake_inputs(tmp_path)
    path = new / study.RUNS["Intervention"][role]
    lines = path.read_text().splitlines()
    assert lines[-1].startswith("rare ")
    path.write_text("\n".join(lines[:-1]))
    with pytest.raises(ValueError, match="missing 1"):
        study.corpus(old, new)


@pytest.mark.parametrize("replacement,message", [
    ("x Q0 1 2 0 test", "Duplicate ranked PMID"),
    ("x Q0 2 1 0 test", "Duplicate rank"),
    ("x Q0 2 3 0 test", "Nonconsecutive"),
    ("x Q0 2 2 NaN test", "Invalid score"),
    ("x Q0 9 2 0 test", "Unjudged"),
])
def test_invalid_ranking(tmp_path: Path, replacement, message):
    source = tmp_path / "fake"
    source.write_text("x Q0 1 1 0 test\n" + replacement + "\n")
    with pytest.raises(ValueError, match=message):
        study._ranking(source, {"x": {1: 0, 2: 1}}, {})


def test_repeated_binary_judgments(tmp_path):
    source = tmp_path / "fake"
    source.write_text("x 0 01 1\nx 0 1 1\n")
    info = {}
    assert study._judgments(source, info) == {"x": {1: 1}}
    assert info["fake"]["repeated_identical_judgments"] == 1
    source.write_text("x 0 01 1\nx 0 1 0\n")
    with pytest.raises(ValueError, match="Conflicting"):
        study._judgments(source, {})
