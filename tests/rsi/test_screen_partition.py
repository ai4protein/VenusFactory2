"""Synthetic identifier fixtures only. Never load the screening outcomes."""
from collections import Counter
import csv
from itertools import combinations
import json

import pytest

from scripts.evidence_lab.screen_partition import families, partition


def review(raw, name, ids, publication=None, data=None):
    folder = raw / name
    folder.mkdir()
    meta = {"key": name, "publication": {"doi": publication}, "data": {"doi": data}}
    (folder / "metadata.json").write_text(json.dumps(meta), encoding="utf-8")
    with (folder / "labels.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["unrelated", "openalex_id", "label_included"])
        for work in ids:
            writer.writerow(["", work, "not read"])


def test_name_doi_and_candidate_links_form_one_component(tmp_path):
    # A multilink chain whose smallest member is encountered last on disk.
    review(tmp_path, "van_Two_2023", ["W1"])
    review(tmp_path, "van_One_2024b", ["W2"])
    review(tmp_path, "van_One_2020", ["W3"], publication="https://doi.org/10.1/ABC")
    review(tmp_path, "N_2022", ["W4"], publication="10.1/abc", data="10.2/XYZ")
    review(tmp_path, "B_2022", [f"W{i}" for i in range(10, 15)], data="doi:10.2/xyz")
    review(tmp_path, "A_2024", ["https://openalex.org/w10", *[f"W{i}" for i in range(20, 29)]])
    # 1/5 joins, whereas 1/9 does not. Equal DOI strings in different fields
    # are not a link and missing values must not link unrelated reviews.
    review(tmp_path, "X_2024", ["W21", *[f"W{i}" for i in range(30, 38)]], data="10.1/abc")
    result = families(tmp_path)
    assert result["van_Two_2023"] == "van_Two_2023"
    assert result["X_2024"] == "X_2024"
    assert [k for k in result if result[k] == "A_2024"] == [
        "A_2024", "B_2022", "N_2022", "van_One_2020", "van_One_2024b"
    ]


def test_fixed_order_holdout_rounding_role_rotation_and_input_order():
    # 23 families leave 13 development groups, so the last one wraps to G1.
    pools = {f"r{i:02}": [f"W{i+1}"] for i in range(23)}
    mapping = {k: k for k in pools}
    mapping.update({"cohort": "r08", "extra": "r08", "not-eligible": "not-eligible"})
    pools.update({"cohort": ["W701"], "extra": ["W702"]})
    result = partition(pools, mapping)
    order = ["r08", "r03", "r11", "r04", "r06", "r22", "r13", "r16", "r00", "r19", "r07", "r14", "r15"]
    roles = [f"g{i}-{role}" for i in range(1, 5) for role in ("gate", "audit", "feedback")]
    assert [result[k]["group"] for k in order] == [*roles, "g1-gate"]
    assert Counter(r["group"] for r in result.values())["test"] == 10
    assert result["cohort"] == result["extra"] == result["r08"]
    assert set(result) == set(pools)
    assert partition(dict(reversed(pools.items())), dict(reversed(mapping.items()))) == result


def test_remove_every_cross_family_occurrence_even_within_one_group():
    pools = {
        "one": ["W7", "W5", "W1", "W2"],
        "two": ["W5", "W7", "W3"],
        "three": ["w7", "W1", "W8"],
        "four": ["W8", "W7"],
    }
    mapping = {"one": "a", "two": "a", "three": "b", "four": "c", "ineligible": "d"}
    result = partition(pools, mapping)
    assert result["one"]["drop"] == ["W1", "W7"]
    assert result["two"]["drop"] == ["W7"]
    assert result["three"]["drop"] == ["W1", "W8", "w7"]
    assert result["four"]["drop"] == ["W7", "W8"]
    assert result["one"]["family"] == "a"  # The namesake need not qualify.
    assert result["one"]["group"] == result["two"]["group"]
    assert set(result) == set(pools)  # Keep even the emptied reviews for auditing.
    assert sum(r["group"] == "test" for r in result.values()) >= 2
    remaining = {name: set(works) - set(result[name]["drop"]) for name, works in pools.items()}
    for a, b in combinations(pools, 2):
        if mapping[a] != mapping[b]:
            assert remaining[a].isdisjoint(remaining[b])
    assert "W5" in remaining["one"] & remaining["two"]


def test_invalid_or_incomplete_identifiers_fail_closed(tmp_path):
    assert partition({}, {}) == {}
    with pytest.raises(ValueError, match="Missing review family"):
        partition({"A": ["W1"]}, {})
    with pytest.raises(ValueError, match="Invalid OpenAlex"):
        partition({"A": [""]}, {"A": "A"})
    review(tmp_path, "A_2024", ["W1", "https://openalex.org/w1"])
    with pytest.raises(ValueError, match="repeated work"):
        families(tmp_path)
