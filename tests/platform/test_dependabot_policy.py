"""Regression checks for scheduled version updates and independent security groups."""
from pathlib import Path

import yaml


CONFIG = Path(__file__).resolve().parents[2] / ".github" / "dependabot.yml"


def test_weekly_version_updates_fit_three_slots():
    config = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    assert config["version"] == 2
    expected = {
        "pip": {"/", "/requirements", "/requirements/optional"},
        "npm": {"/frontend"},
        "github-actions": {"/"},
    }
    assert len(config["updates"]) == len(expected)
    for rule in config["updates"]:
        ecosystem = rule["package-ecosystem"]
        directories = rule.get("directories") or [rule["directory"]]
        assert set(directories) == expected.pop(ecosystem)
        assert rule["schedule"]["interval"] == "weekly"
        assert rule["open-pull-requests-limit"] == 1
        groups = [
            group for group in rule["groups"].values()
            if group.get("applies-to", "version-updates") == "version-updates"
        ]
        assert len(groups) == 1
        group = groups[0]
        assert group["patterns"] == ["*"] and "exclude-patterns" not in group
        assert "update-types" not in group
        assert "group-by" not in group


def test_security_updates_keep_their_own_groups():
    rules = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))["updates"]
    security = {
        name: group for rule in rules for name, group in rule["groups"].items()
        if group.get("applies-to") == "security-updates"
    }
    assert {"model-runtime-security", "service-security", "frontend-security"} <= security.keys()
    assert all("group-by" not in group for group in security.values())
    assert security["frontend-security"]["patterns"] == ["*"]
    assert security["service-security"]["patterns"] == ["*"]
    runtime = security["model-runtime-security"]["patterns"]
    assert "torch*" in runtime
    assert set(security["service-security"]["exclude-patterns"]) == set(runtime)
