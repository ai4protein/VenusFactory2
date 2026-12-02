"""The public MCP path contract must work with each harness' virtual root."""
import os

import pytest

from agent.harness.research_workspace import ResearchWorkspace
from agent.harness.session_boundary import prepare_tool_arguments, relative_workspace_arguments


@pytest.mark.asyncio
async def test_virtual_file_roundtrip_uses_anchored_session_access(tmp_path):
    workspace = tmp_path/"work"
    service = ResearchWorkspace(workspace, tmp_path/"control", {"steps":[]})
    tools = {tool.name:tool for tool in service.workspace_tools()}
    async def invoke(name, **arguments):
        tool = tools[name]
        return await tool.ainvoke(prepare_tool_arguments(
            name, tool, arguments, workspace))
    content = '{"path":"/workspace/example","value":7}'
    written = await invoke("write_session_file", path="/workspace/results/a.json", content=content)
    assert written["path"] == "results/a.json"
    read = await invoke("read_session_file", path="/workspace/results/a.json")
    assert read["text"] == content
    assert (workspace/"results/a.json").read_text() == content
    edited = await invoke("edit_session_file", path="/workspace/results/a.json",
                          old_text='"value":7', new_text='"value":8', expected_sha256=read["sha256"])
    assert edited["path"] == "results/a.json"
    assert (workspace/"results/a.json").read_text() == content.replace('"value":7', '"value":8')


@pytest.mark.parametrize("path", [
    "/etc/passwd", "/workspace-other/data.txt", "/workspace/../secret.txt",
    "/workspace/.env", "/workspace/results/../../secret", "/workspace/",
    "/workspace//etc/passwd", "C:/data.txt", r"/workspace/..\secret",
])
def test_virtual_paths_do_not_expand_authority(path):
    with pytest.raises(ValueError):
        relative_workspace_arguments({"path":path})


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["symlink","hardlink"])
async def test_virtual_path_still_rejects_linked_files(tmp_path, kind):
    workspace = tmp_path/"work"
    service = ResearchWorkspace(workspace, tmp_path/"control", {"steps":[]})
    external = tmp_path/"private"
    external.write_text("private data")
    if kind == "symlink":
        (workspace/"linked").symlink_to(external)
    else:
        os.link(external,workspace/"linked")
    args=relative_workspace_arguments({"path":"/workspace/linked"})
    with pytest.raises((ValueError,OSError)):
        await service.read_research_file(**args)


def test_only_declared_file_arguments_are_normalized():
    inputs={"source":"/workspace/model.py","files":["/workspace/weights.bin"],
            "evaluation_file":"/workspace/eval.json","proposal_file":"",
            "content":'open("/workspace/raw.csv")',
            "test_inputs":[{"path":"/workspace/literal-input"}],
            "description":"/workspace is a virtual directory"}
    result=relative_workspace_arguments(inputs)
    assert result["source"]=="model.py" and result["files"]==["weights.bin"]
    assert result["evaluation_file"]=="eval.json" and result["proposal_file"]==""
    for key in ("content","test_inputs","description"):
        assert result[key]==inputs[key]
    assert inputs["source"]=="/workspace/model.py"


def test_project_relative_receipts_roundtrip_as_virtual_paths():
    import json
    from pathlib import Path

    import agent.harness.session_boundary as boundary
    project=Path(boundary.__file__).resolve().parents[3]
    workspace=project/"runtime/local/files/backend.web_v2/sessions/owned/2026/11/06"
    relative=workspace.relative_to(project).as_posix()
    preview=json.dumps({"path":"literal", "value":7}, indent=2)
    raw=json.dumps({"file_info":{"file_path":relative+"/results/a.json"}, "preview":preview})
    result=json.loads(boundary.public_value(raw,workspace))
    assert result["file_info"]["file_path"]=="/workspace/results/a.json"
    assert result["preview"]==preview
    assert boundary.public_value(relative+"-other/file",workspace)==relative+"-other/file"
    assert boundary.public_value(str(workspace/"results/a.json"),workspace)=="/workspace/results/a.json"

@pytest.mark.asyncio
async def test_write_rejects_read_metadata_with_actionable_fields(tmp_path):
    workspace = tmp_path/"work"
    service = ResearchWorkspace(workspace, tmp_path/"control", {"steps":[]})
    tool = next(t for t in service.workspace_tools() if t.name == "write_session_file")
    source = "# private analysis source\n" + "x = 1\n" * 4000
    bad = {"path":"src/analysis.py", "content":source, "bytes":len(source),
           "offset_bytes":0, "truncated":False}
    with pytest.raises(ValueError) as error:
        prepare_tool_arguments(tool.name, tool, bad, workspace)
    message = str(error.value)
    assert "Unexpected fields." in message
    assert "Allowed fields: content, expected_sha256, path" in message
    assert "assigned by the server" not in message
    assert source not in message and not (workspace/"src/analysis.py").exists()
    args = prepare_tool_arguments(tool.name, tool, {"path":bad["path"], "content":source},
                                  workspace)
    await tool.ainvoke(args)
    assert (workspace/"src/analysis.py").read_text() == source


def test_argument_diagnostics_do_not_echo_values_or_invalid_key_names(tmp_path):
    service = ResearchWorkspace(tmp_path/"work", tmp_path/"control", {"steps":[]})
    tool = next(t for t in service.workspace_tools() if t.name == "write_session_file")
    args = {"path":"test.txt", "content":"private", "workspace_root":"/private/account",
            "malicious\\nkey <payload>":"do not expose"}
    with pytest.raises(ValueError) as error:
        prepare_tool_arguments(tool.name, tool, args, tmp_path/"work")
    message = str(error.value)
    assert "Unexpected fields." in message
    assert "workspace_root" not in message and "malicious" not in message
    assert "assigned by the server" in message
    assert "/private/account" not in message and "payload" not in message


@pytest.mark.parametrize("name,field", [("prepare_research_dataset", "data_file"),
                                         ("prepare_research_dataset", "unlabeled_file"),
                                         ("train_research_model", "source_file")])
def test_model_data_and_source_arguments_follow_the_virtual_path_contract(tmp_path, name, field):
    service = ResearchWorkspace(tmp_path/"work", tmp_path/"control", {"steps":[]})
    tool = next(tool for tool in service.tools() if tool.name == name)
    arguments = ({"data_file":"inputs/data.csv", "target_column":"value",
                  "input_columns":["sequence"], "group_column":"protein",
                  "provenance":"Software fixture", "grouping":"Independent proteins"}
                 if name == "prepare_research_dataset" else
                 {"name":"fixture", "source_file":"src/model.py", "evaluation_file":"evaluation.json",
                  "hypothesis":"Software path contract"})
    arguments[field] = "/workspace/inputs/source.py"
    assert prepare_tool_arguments(name, tool, arguments, service.workspace)[field] == "inputs/source.py"
    for value in ("/etc/passwd", "/workspace/../other-session/data.csv", "/workspace/.env"):
        with pytest.raises(ValueError):
            prepare_tool_arguments(name, tool, {**arguments, field:value}, service.workspace)


@pytest.mark.asyncio
async def test_python_rejects_function_kwargs_and_runs_the_corrected_entrypoint(tmp_path):
    workspace = tmp_path / "work"
    service = ResearchWorkspace(workspace, tmp_path / "control", {"steps": []})
    tools = {tool.name: tool for tool in service.workspace_tools()}
    runner = tools["run_session_python"]
    with pytest.raises(ValueError, match="pass argv as an ordered array") as exc:
        prepare_tool_arguments(runner.name, runner, {"path": "src/run.py",
                               "arguments": {"file_path": "private-sample.csv"}}, workspace)
    assert "private-sample" not in str(exc.value)
    writer = tools["write_session_file"]
    source = "def size():\n    return 24\nprint(size())\n"
    await writer.ainvoke(prepare_tool_arguments(writer.name, writer, {"path":"src/run.py", "content":source}, workspace))
    result = await runner.ainvoke(prepare_tool_arguments(runner.name, runner, {"path":"src/run.py"}, workspace))
    assert result["exit_code"] == 0 and result["stdout"].strip() == "24"


@pytest.mark.asyncio
async def test_partial_checkpoint_lists_remaining_steps_and_does_not_complete_them(tmp_path):
    plan = {"steps": [{"id":"inspect","status":"completed"}, {"id":"compute","status":"pending"},
                      {"id":"report","status":"pending"}]}
    service = ResearchWorkspace(tmp_path/"work", tmp_path/"control", plan)
    (service.workspace/"answer.txt").write_text("An intermediate observation")
    result = await service.submit_research_checkpoint("Computation saved", ["compute"], ["answer.txt"], [])
    assert result["unclaimed_step_ids"] == ["report"]
    assert service.checkpoint["completed_steps"] == ["compute"]
    assert plan["steps"][2]["status"] == "pending"



@pytest.mark.asyncio
async def test_scientist_python_cli_round_trip_and_receipt(tmp_path):
    import json
    from agent.harness.research_execution_feedback import _key

    sandbox = tmp_path / "workspace"
    research = ResearchWorkspace(sandbox, tmp_path / "control", {"steps": []})
    tools = {tool.name: tool for tool in research.workspace_tools()}
    runner = tools["run_session_python"]
    assert "argv" in runner.args
    assert "run_session_shell" not in tools
    source = ("import json, sys\nfrom pathlib import Path\n"
              "value = Path(sys.argv[2]).read_text() if len(sys.argv) > 1 else None\n"
              "print(json.dumps([sys.argv[1:], value]))\n")
    (sandbox / "check.py").write_text(source)
    filename = "input with spaces \u6570\u636e.txt"
    (sandbox / filename).write_text("row")
    args = ["--input", filename, "--flag", "", "$HOME;echo literal"]

    async def call(fields):
        params = prepare_tool_arguments(runner.name, runner, {"path": "check.py", **fields}, sandbox)
        return await runner.ainvoke(params)

    plain = await call({})
    assert json.loads(plain["stdout"]) == [[], None]
    result = await call({"argv": args})
    assert json.loads(result["stdout"]) == [args, "row"]
    invocation = result["invocation"]
    assert json.loads((await call(invocation))["stdout"]) == [args, "row"]
    assert research.receipts[0]["arguments_sha256"] != research.receipts[1]["arguments_sha256"]
    assert research.receipts[1]["arguments_sha256"] == research.receipts[2]["arguments_sha256"]
    assert _key(runner.name, {"path": "check.py"}) == _key(runner.name, {"path": "check.py", "argv": []})
    assert _key(runner.name, invocation) != _key(runner.name, {**invocation, "argv": ["--help"]})


@pytest.mark.parametrize("argv", ["text", [1], ["bad\x00value"], [""] * 65, ["\u6d4b" * 2731]])
def test_python_cli_validates_arguments_before_execution(argv):
    from agent.harness.session_sandbox import validate_execution

    with pytest.raises(ValueError, match="argv"):
        validate_execution("python", "check.py", 120, argv=argv)


@pytest.mark.asyncio
@pytest.mark.parametrize(("script", "argv", "expected"), [
    ("tools/count.py", None, "sibling"),
    ("tools/count.py", ["sample"], "sibling"),
    ("count.py", ["root"], "root"),
])
async def test_session_python_uses_script_directory_and_workspace(tmp_path, script, argv, expected):
    import json

    workspace = tmp_path / "workspace"
    service = ResearchWorkspace(workspace, tmp_path / "control", {"steps": []})
    (workspace / "tools").mkdir()
    (workspace / "helper.py").write_text("origin = 'root'\n")
    (workspace / "tools/helper.py").write_text("origin = 'sibling'\n")
    (workspace / "shared_value.py").write_text("value = 7\n")
    (workspace / script).write_text(
        "import json, os, sys\n"
        "from helper import origin\n"
        "from shared_value import value\n"
        "roots = [entry for entry in sys.path if entry in ('/workspace', '/workspace/tools')]\n"
        "print(json.dumps([origin, value, os.getcwd(), roots, sys.argv[1:]]))\n"
    )
    tool = next(t for t in service.workspace_tools() if t.name == "run_session_python")
    fields = {"path": script}
    if argv is not None:
        fields["argv"] = argv
    result = await tool.ainvoke(prepare_tool_arguments(tool.name, tool, fields, workspace))
    roots = ["/workspace/tools", "/workspace"] if expected == "sibling" else ["/workspace"]
    assert json.loads(result["stdout"]) == [expected, 7, "/workspace", roots, argv or []]
