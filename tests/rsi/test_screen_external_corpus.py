"""Synthetic fixtures only. No access to archived rankings, model calls or outcomes."""
import json

import pytest

from scripts.evidence_lab import screen_external_corpus as external


def test_requires_preexisting_lock_and_protocol(tmp_path):
    with pytest.raises(ValueError, match="locked.json"):
        external.collect(tmp_path / "absent", tmp_path)
    (tmp_path / "locked.json").write_bytes(b"{}")
    with pytest.raises(ValueError, match="PROTOCOL.md"):
        external.collect(tmp_path / "absent", tmp_path)
    assert not (tmp_path / "external/cohorts.json").exists()


def test_numeric_identity_collapsed_pairs_and_conflicts(tmp_path):
    path = tmp_path / "judgments"
    files = {}
    path.write_text("CD000001 0 002 1\nCD000001 0 2 1\n")
    assert external.read_input(path, "labels", files) == {"CD000001": {2: 1}}
    assert files[path.name]["repeats"] == files[path.name]["leading_zero"] == 1
    path.write_text("CD000001 0 002 0\nCD000001 0 2 1\n")
    with pytest.raises(ValueError, match="line 2"):
        external.read_input(path, "labels", files)
    path.write_text("02\n2\n10\n")
    assert external.read_input(path, "exclude", files) == {2, 10}


def test_earliest_rank_and_wrong_source_tag(tmp_path):
    path = tmp_path / "Test_Data_Sheffield-run-1"
    line = f"CD000001 NF 3 5 0.55 {path.name}\n"
    path.write_text(line + line.replace(" 5 ", " 1 "))
    assert external.read_input(path, "rank", {}) == {"CD000001": {3: 1}}
    path.write_text(line.replace("run-1", "run-4"))
    with pytest.raises(ValueError, match="line 1"):
        external.read_input(path, "rank", {})


def test_before_filter_family_graph_includes_ineligible_bridge():
    pools = {"A": dict.fromkeys(range(1, 105), 0), "B": dict.fromkeys([1, 2, 105, 106, 500], 0),
             "C": dict.fromkeys(range(105, 209), 0)}
    for p in (pools["A"], pools["C"]):
        for w in sorted(p)[-4:]:
            p[w] = 1
    ranks = {(t, k): {w: w for w in pool} for t, pool in pools.items() for k in ("parent", "proposal")}
    result = external.summarize({"A": 2017, "B": 2018, "C": 2018}, pools, ranks, {1, 3, 4})
    assert {r["family"] for r in result["rows"]} == {"A"}
    assert [r["n"] for r in result["rows"]] == [100, 102]
    assert len(result["links"]) == 2
    first, bridge, last = result["flow"]
    assert (first["prior_only"], first["shared_only"], first["both"]) == (2, 1, 1)
    assert bridge["exclusions"] == ["under_100", "under_four_inclusions"]
    assert last["shared_only"] == 2
    components, _ = external.components({"a": dict.fromkeys(range(10)), "b": dict.fromkeys(range(8, 18))})
    assert components["a"] == components["b"]


def test_tied_rank_numeric_order_and_coverage():
    pool = {i: int(i in (2, 3, 4, 5)) for i in range(1, 105)}
    ranks = {("a", "parent"): {i: 1 for i in pool}, ("a", "proposal"): {i: 105-i for i in pool}}
    result = external.summarize({"a": 2017}, {"a": pool}, ranks, set())
    row, = result["rows"]
    assert row == {"topic": "a", "family": "a", "year": 2017, "n": 104, "budget": 20,
                   "positives": 4, "parent": 4, "proposal": 0}
    del ranks["a", "proposal"][2]
    with pytest.raises(ValueError, match="retained identifiers"):
        external.summarize({"a": 2017}, {"a": pool}, ranks, set())


def test_preserve_existing_cohort_and_omit_identifiers(tmp_path, monkeypatch):
    monkeypatch.setattr(external, "commitment", lambda _: {"lock_sha256": "synthetic"})
    dest = tmp_path / "external"
    dest.mkdir()
    (tmp_path / external.EXCLUSIONS).write_text("999999999\n")
    for year, (qrel, old, new) in external.INPUTS.items():
        topic = "CD00" + str(year)
        ids = [year * 100000 + i for i in range(100)]
        (tmp_path / qrel).write_text("".join(f"{topic} 0 {w} {int(i<4)}\n" for i, w in enumerate(ids)))
        for name in (old, new):
            flag = "NF" if year == 2017 else "0"
            tag = name.removesuffix(".task2")
            (tmp_path / name).write_text("".join(
                f"{topic} {flag} {w} {i} 0.3 {tag}\n" for i, w in enumerate(ids, 1)))
    report = external.collect(tmp_path, tmp_path)
    assert len(report["rows"]) == 2
    assert "999999999" not in json.dumps(report)
    assert external.collect(tmp_path, tmp_path) == report
    path = dest / "cohorts.json"
    path.write_bytes(b"original")
    with pytest.raises(ValueError, match="retained"):
        external.collect(tmp_path, tmp_path)
    assert path.read_bytes() == b"original"
