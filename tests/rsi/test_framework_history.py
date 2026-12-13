"""All observations are synthetic. No scientific or product task runs here."""

from types import SimpleNamespace

import pytest
from scripts.rsi.evaluation import framework_history as fw


def observed():
    obs = fw.Observation({})
    obs.checks = {f"{mode}/test": fw.digest(mode) for mode in fw.MODES}
    obs.results = dict.fromkeys(obs.checks, "passed")
    return obs


def run(obs, parent=None, exit_code=0):
    report, proposal = fw.evaluate(parent or fw.catalog(None, observed().checks), obs, exit_code)
    report.update(schema=fw.SCHEMA, environment={"harness_pins": {"fixture": "1"}}, revision="a" * 40)
    report["digest"] = fw.digest(report)
    return report, proposal


def test_only_passing_additive_navigation_checks_can_extend_history():
    obs = observed()
    parent = fw.catalog(None, obs.checks.copy())
    obs.checks["scientist/tests/framework/scientist/test_scientist_review.py::test_previous"] = fw.digest("review")
    obs.results = dict.fromkeys(obs.checks, "passed")
    record, proposal = run(obs, parent=parent)
    record["revision_source"] = "checkout"
    record.pop("digest")
    record["digest"] = fw.digest(record)
    assert fw.review_extension(parent, record, proposal, record["revision"]) == proposal
    with pytest.raises(ValueError):
        fw.review_extension(parent, record, proposal, "b" * 40)
    with pytest.raises(ValueError):
        fw.review_extension(parent, record, {**proposal, "version": 12}, record["revision"])
    for key, value in [
        ("revision_source", "archive-declared"),
        ("pytest_exit", 1),
        ("results", {**record["results"], "scientist/test": "missing"}),
        ("catalog_digest", "0" * 64),
        ("delta", {}),
    ]:
        changed = {k: v for k, v in record.items() if k != "digest"}
        changed[key] = value
        changed["digest"] = fw.digest(changed)
        with pytest.raises(ValueError):
            fw.review_extension(parent, changed, proposal, record["revision"])


@pytest.mark.parametrize("case", ["unrelated", "changed", "removed"])
def test_review_extension_never_rewrites_or_drops_checks(case):
    obs = observed()
    parent = fw.catalog(None, obs.checks.copy())
    if case == "changed":
        obs.checks["shared/test"] = fw.digest("revised")
    if case == "removed":
        del obs.checks["agent/test"]
    new_key = (
        "agent/unrelated" if case == "unrelated" else "agent/tests/framework/agent/test_agent_review.py::test_next"
    )
    obs.checks[new_key] = fw.digest("new")
    obs.results = dict.fromkeys(obs.checks, "passed")
    record, proposal = run(obs, parent=parent)
    record["revision_source"] = "checkout"
    record.pop("digest")
    record["digest"] = fw.digest(record)
    with pytest.raises(ValueError):
        fw.review_extension(parent, record, proposal, record["revision"])


def test_registry_loads_and_all_modes_are_pinned():
    active = fw.load_history(fw.REGISTRY)
    assert active and set(fw.MODES) == {key.split("/")[0] for key in active["checks"]}


def test_long_parameter_ids_still_match_the_reviewed_catalogue(tmp_path):
    import os
    import subprocess
    import sys

    # Exercise the installed pytest collector without importing the tool stack.
    (tmp_path / "test_ids.py").write_text(
        'import pytest\n@pytest.mark.parametrize("key", ["x" * 100_000])\ndef test_name(key): pass\n',
        encoding="utf-8",
    )
    options = ["--rootdir=.", "--collect-only", "-q", "-p", "no:cacheprovider", *fw.PARAMETER_ID_OPTIONS]
    result = subprocess.run(
        [sys.executable, "-m", "pytest", *options, "test_ids.py"],
        cwd=tmp_path,
        env={**os.environ, "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1", "PYTEST_ADDOPTS": ""},
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    )
    node = next(line for line in result.stdout.splitlines() if line.startswith("test_ids.py::test_name["))
    suffix = fw.identity(node).split("--")[-1]
    checks = fw.read(fw.REGISTRY / "v0002.json")["checks"]
    assert any(
        key.startswith("agent/tests/mcp/test_discovery_budget.py::") and key.endswith("--" + suffix) for key in checks
    )


def test_append_only_and_no_overwrite(tmp_path):
    base = fw.catalog(None, observed().checks)
    first = tmp_path / "v0001.json"
    fw.save(first, base)
    with pytest.raises(FileExistsError):
        fw.save(first, base)
    obs = observed()
    obs.checks["shared/new"] = fw.digest(1)
    obs.results["shared/new"] = "passed"
    report, extension = run(obs, base)
    assert report["status"] == "review"
    assert fw.load_history(tmp_path) == base
    fw.save(tmp_path / "v0002.json", extension)
    assert fw.load_history(tmp_path) == extension
    assert run(obs, extension)[0]["status"] == "passed"
    first.write_text(first.read_text().replace(fw.digest("agent"), "a" * 64))
    with pytest.raises(ValueError, match="lineage"):
        fw.load_history(tmp_path)


@pytest.mark.parametrize("kind", ["empty", "drop", "gap", "duplicate"])
def test_catalogue_rejects_inconsistent_changes(tmp_path, kind):
    base = fw.catalog(None, observed().checks)
    fw.save(tmp_path / "v0001.json", base)
    checks = dict(base["checks"])
    if kind == "drop":
        del checks["scientist/test"]
    if kind == "duplicate":
        (tmp_path / "v0002.json").write_text('{"checks":{}, "checks":{}}')
    else:
        fw.save(tmp_path / ("v0003.json" if kind == "gap" else "v0002.json"), fw.catalog(base, checks))
    with pytest.raises(ValueError):
        fw.load_history(tmp_path)


def test_deleted_failure_stays_in_denominator_and_cannot_be_replaced():
    base = observed()
    base.results["agent/test"] = "failed"
    obs = observed()
    for data in (obs.checks, obs.results):
        data["agent/easy"] = data.pop("agent/test")
    current, proposal = run(obs)
    assert current["results"]["agent/test"] == "missing"
    assert proposal is None and current["status"] == "blocked"
    diff = fw.compare(run(base, exit_code=1)[0], current)
    assert not diff["fixed"] and diff["unobserved"] == ["agent/test"]
    assert diff["panel_changes"]["added"] == ["agent/easy"]


@pytest.mark.parametrize("state", ["failed", "skipped", "error", "missing"])
def test_non_pass_blocks_review_and_survives_comparison(state):
    obs = observed()
    obs.results["researcher/test"] = state
    report, extension = run(obs)
    assert report["status"] == "blocked" and not extension
    assert fw.compare(run(observed())[0], report)["regressions"] == ["researcher/test"]
    assert (fw.compare(report, run(observed())[0])["fixed"] != []) == (state == "failed")


def test_reworded_check_has_no_paired_gain():
    obs = observed()
    obs.checks["agent/test"] = "f" * 64
    previous = observed()
    previous.results["agent/test"] = "failed"
    old, _ = run(previous, exit_code=1)
    new, extension = run(obs)
    diff = fw.compare(old, new)
    assert extension and diff["panel_changes"]["revised"] == ["agent/test"]
    assert diff["matching_checks"] == 3 and not diff["fixed"]
    assert not diff["same_panel_and_environment"]


def test_environment_drift_and_mutated_results_are_distinct():
    a, _ = run(observed())
    b, _ = run(observed())
    b["environment"]["harness_pins"]["fixture"] = "2"
    with pytest.raises(ValueError, match="modified"):
        fw.compare(a, b)
    del b["digest"]
    b["digest"] = fw.digest(b)
    diff = fw.compare(a, b)
    assert diff["environment_changes"] == ["harness_pins"] and not diff["same_panel_and_environment"]


@pytest.mark.parametrize("phase,expected", [("setup", "error"), ("call", "failed"), ("teardown", "error")])
def test_retries_cannot_hide_failure_and_parameters_are_opaque(phase, expected, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    path = tmp_path / "sample.py"
    path.write_text("pass")
    obs = fw.Observation({"sample.py": "agent"})
    item = SimpleNamespace(nodeid="sample.py::test_x[private input]")
    obs.pytest_collection_finish(SimpleNamespace(items=[item]))
    report = SimpleNamespace(nodeid=item.nodeid, when=phase, failed=True, passed=False, skipped=False)
    obs.pytest_runtest_logreport(report)
    report.failed, report.passed = False, True
    obs.pytest_runtest_logreport(report)
    assert "private" not in str(obs.results)
    assert list(obs.results.values()) == [expected]
    assert obs.errors
    with pytest.raises(ValueError, match="incomplete"):
        fw.compare(run(observed())[0], run(obs)[0])


def test_unexpected_pytest_exit_and_duplicate_ids_block_scoring():
    obs = observed()
    assert run(obs, exit_code=2)[0]["status"] == "blocked"
    obs.errors.append("duplicate case")
    assert run(obs)[0]["status"] == "blocked"


def test_different_fixture_is_a_different_contract(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    path = tmp_path / "example.py"
    path.write_text("pass")
    first = fw.source_fingerprint(path)
    (tmp_path / "conftest.py").write_text("pass")
    assert fw.source_fingerprint(path) != first


def test_changed_environment_keeps_raw_transitions_but_no_fix_credit():
    first = observed()
    first.results["agent/test"] = "failed"
    old, _ = run(first, exit_code=1)
    new, _ = run(observed())
    assert fw.compare(old, new)["fixed"] == ["agent/test"]
    new["environment"]["harness_pins"]["fixture"] = "2"
    del new["digest"]
    new["digest"] = fw.digest(new)
    diff = fw.compare(old, new)
    assert diff["comparison_limits"] == ["environment_changed"]
    assert not diff["fixed"] and diff["transitions"]["failed_to_passed"] == 1


def test_identical_review_candidates_are_not_a_reviewed_pair():
    obs = observed()
    obs.checks["agent/test"] = fw.digest("different test")
    record, _ = run(obs)
    assert record["status"] == "review"
    result = fw.compare(record, record)
    assert result["comparison_limits"] == ["unreviewed_checks"]
    assert not result["same_panel_and_environment"]


def test_shared_cases_do_not_hide_a_different_review_history():
    original, _ = run(observed())
    parent = fw.catalog(None, observed().checks)
    alternate, _ = run(observed(), parent=fw.catalog(parent, observed().checks))
    assert fw.compare(original, alternate)["comparison_limits"] == ["different_catalogues"]
