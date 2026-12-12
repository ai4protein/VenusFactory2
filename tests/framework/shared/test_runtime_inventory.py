"""One offline compatibility check per declared harness and free provider/protocol.

No credentials, process launch, registration or request is involved.
"""

import json
from pathlib import Path

import pytest
from packaging.version import Version

ROOT = Path(__file__).resolve().parents[3]
PINS = json.loads((ROOT / "configs/harness/versions.json").read_text())
CONFIG = json.loads((ROOT / "configs/harness/free_execution_catalog.json").read_text())
ENABLED = [row for row in CONFIG["models"] if row.get("enabled", True)]
ROUTES = sorted({(row["binding"]["provider"], protocol) for row in ENABLED for protocol in row["protocols"]})


@pytest.mark.parametrize("harness", sorted(PINS))
def test_pinned_runtime_has_a_catalogue_entry(harness):
    assert Version(PINS[harness])
    assert any(harness in [name.removeprefix("expert-") for name in names] for names in CONFIG["harnesses"].values())


@pytest.mark.parametrize("mode", ["science_agent", "science_expert"])
def test_defaults_resolve_to_a_single_enabled_entry(mode):
    names = CONFIG["harnesses"][mode]
    default = CONFIG["defaults"][mode]
    assert names and len(names) == len(set(names))
    assert all(name.removeprefix("expert-") in PINS for name in names)
    assert default["harness"] in names
    assert sum(row["id"] == default["model_id"] for row in ENABLED) == 1


@pytest.mark.parametrize(("provider", "protocol"), ROUTES)
def test_free_catalogue_has_explicit_zero_pricing(provider, protocol):
    selected = [row for row in ENABLED if row["binding"]["provider"] == provider and protocol in row["protocols"]]
    assert selected
    for row in selected:
        for field in ("input_per_million", "output_per_million"):
            price = row["pricing"][field]
            assert type(price) in (int, float) and price == 0


def test_catalogue_has_no_duplicate_or_unclassified_routes():
    assert ROUTES
    assert len({row["id"] for row in ENABLED}) == len(ENABLED)
    for row in ENABLED:
        protocols = row["protocols"]
        assert protocols and len(set(protocols)) == len(protocols)
        assert row["binding"]["provider"] and row["binding"]["protocol"] in protocols
