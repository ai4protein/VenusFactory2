"""Quick Tools must consume the private output, never the public receipt path."""

import hashlib
import json

import pytest
from fastapi import HTTPException

from backend.web_v2 import quick_tools_api as quick


@pytest.fixture
def output(tmp_path, monkeypatch):
    root = tmp_path / "results"
    root.mkdir()
    monkeypatch.setattr(quick, "_WEB_V2_RESULTS_ROOT", root)
    monkeypatch.setattr(quick, "_result_dir", lambda *args: root)
    monkeypatch.setattr(quick, "create_run_manifest", lambda **kwargs: None)
    monkeypatch.setattr(quick, "to_web_v2_public_path", lambda p: "/results/" + p.name)
    monkeypatch.setattr(quick, "build_web_v2_download_url", lambda p: "/download/" + p.name)
    return root


@pytest.mark.parametrize("kind", ["rsa", "sasa", "secondary_structure"])
def test_structure_records_are_staged_from_expected_output(output, kind):
    records = {"12": {"value": 0.3}}
    raw = output / "raw.json"
    raw.write_text(json.dumps({"H": records} if kind == "sasa" else records))
    payload = {"status": "success", "file_info": {"file_path": "public/raw.json"}}
    result = quick._finalize_tool_output(payload, raw, "run", kind, chain="H")
    assert result["rows"] == [{"chain": "H", "residue": "12", "value": 0.3}]
    info = result["file_info"]
    assert info["download_url"] == "/download/" + info["file_name"]
    assert (output / info["file_name"]).read_bytes() == raw.read_bytes()


@pytest.mark.parametrize("kind", ["protein_function", "residue_function"])
def test_receipt_describes_final_csv_bytes(output, kind, monkeypatch):
    raw = output / "raw.csv"
    raw.write_text("id,label\n1,0\n")
    other = output / "other.csv"
    other.write_text("unrelated")
    payload = {"status": "success", "file_info": {"file_path": str(other), "sha256": "old"}}
    monkeypatch.setattr(quick, "_apply_protein_function_label_mapping",
                        lambda payload, path, task: path.write_text("id,label\n1,name\n"))
    task = "test" if kind == "protein_function" else None
    info = quick._finalize_tool_output(payload, raw, "run", kind, task=task)["file_info"]
    final = (output / info["file_name"]).read_bytes()
    assert final == raw.read_bytes() and other.read_text() == "unrelated"
    assert info["sha256"] == hashlib.sha256(final).hexdigest()
    assert info["file_size"] == len(final)


def test_missing_or_out_of_scope_output_cannot_be_replaced_with_receipt(output):
    unrelated = output.parent / "other.csv"
    unrelated.write_text("unrelated")
    link = output / "alias.csv"
    link.symlink_to(unrelated)
    empty = output / "empty.csv"
    empty.touch()
    for source in (output / "absent.csv", link, empty, unrelated):
        with pytest.raises(HTTPException):
            quick._finalize_tool_output({"file_info": {"file_path": str(unrelated)}}, source, "run", "physchem")
    error = {"status": "error", "error": {"message": "invalid upload"}}
    assert quick._finalize_tool_output(error, empty, "run", "physchem") is error


@pytest.mark.parametrize("adapter, expected", [
    ("structure-property", "cpu"),
    ("structure-evolution", "gpu"),
    ("residue", "gpu"),
    ("function", "gpu"),
])
def test_structure_properties_do_not_reserve_the_gpu(adapter, expected):
    from backend.web_v2.model_platform import Platform
    from types import SimpleNamespace

    stub = SimpleNamespace(model=lambda owner, model_id: {"adapter": adapter})
    assert Platform.resource_for(stub, "owner", "predict", {"model_id": "card"}) == expected
