#!/usr/bin/env python3
"""Check canonical source boundaries without importing models or starting services."""
import ast
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OLD_MODULES = ('tools', 'src.tools', 'tool_runtime', 'web_v2', 'src.tool_runtime', 'src.web_v2', 'web', 'src.web', 'gradio', 'archive', 'mcp_tools.runtimes', 'mcp_tools.tool_runtime', 'mcp_tools.tools.train', 'mcp_tools.tools.mutation', 'mcp_tools.tools.denovo', 'mcp_tools.tools.external', 'mcp_tools.tools.evolved', 'mcp_tools.tools.admet', 'mcp_tools.runtime_config', 'mcp_tools.model_identity')


def harness_worker_import_errors(path, tree, root):
    """Keep shared boundaries and worker adapters independent of entry points."""
    relative = path.relative_to(root)
    if relative.parent.as_posix() != "src/agent/harness":
        return []
    protected = path.stem in {
        "events", "session_boundary", "installation", "adapters", "kimi_adapter",
        "kimi_web_client", "kimi_web_events", "kimi_web_sandbox",
    } or (path.stem.endswith("_worker") and path.stem != "web_worker")
    if not protected:
        return []
    errors = []
    for node in ast.walk(tree):
        names = []
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                package = ["agent", "harness"][: 3 - node.level]
                base = ".".join([*package, *([base] if base else [])])
            names = [base, *(base + "." + alias.name for alias in node.names)]
        for name in names:
            name = name.removeprefix("src.")
            if name.startswith("agent.harness.") and name.split(".")[2].endswith("_worker"):
                errors.append(
                    f"{relative}:{node.lineno}: shared contracts and worker adapters must not import "
                    "worker entry points; use harness.events or harness.session_boundary"
                )
                break
    return errors


def dataset_config_errors(root):
    """Every advertised training preset must ship a readable repository config."""
    registry_path = root / "src/constant.json"
    try:
        registry = json.loads(registry_path.read_text(encoding="utf-8"))["dataset_configs"]
    except (OSError, ValueError, KeyError, TypeError):
        return ["src/constant.json: cannot read dataset preset registry"]
    if not isinstance(registry, dict):
        return ["src/constant.json: dataset_configs must be an object"]
    errors = []
    for name, relative in registry.items():
        prefix = f"src/constant.json: dataset_configs.{name}: "
        if not isinstance(relative, str) or not relative:
            errors.append(prefix + "expected a repository-relative JSON path")
            continue
        path = root / relative
        if Path(relative).is_absolute() or not path.resolve().is_relative_to(root.resolve()):
            errors.append(prefix + "configuration must be inside the repository")
            continue
        if path.suffix != ".json" or not path.is_file():
            errors.append(prefix + f"missing configuration: {relative}")
            continue
        try:
            config = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            errors.append(prefix + f"unreadable JSON configuration: {relative}")
            continue
        if not isinstance(config, dict):
            errors.append(prefix + f"configuration must be a JSON object: {relative}")
    return errors


def docker_packaging_errors(root):
    """Check build boundaries without reading private files or requiring Docker."""
    try:
        lines = (root / ".dockerignore").read_text(encoding="utf-8").splitlines()
        dockerfile = (root / "docker/Dockerfile").read_text(encoding="utf-8")
    except OSError as exc:
        return [f"Missing Docker packaging input: {exc.filename}"]

    errors = []
    rules = [line.strip() for line in lines if line.strip() and not line.startswith("#")]
    protected = {
        "**/.env", "**/.env.*", "**/*.env", "**/*.pem", "**/*.key", "**/.npmrc",
        "**/.webui_secret_key", "**/*.signing-key", "**/*.db", "**/*.db-*",
        "**/*.sqlite", "**/*.sqlite-*", "**/*.sqlite3", "**/*.sqlite3-*",
        "data/chat_sessions*", "data/*.*", "data/*/*", "configs/model_runtimes.json",
        "configs/**/*.local.json", "configs/**/*.lock", "**/model-config.yaml", "runtime/",
        "research_runs/", "img/*", "img/agent_role/*",
        "ckpt/*", "mcp_tools/models/factory/training/data/weight/",
    }
    for pattern in sorted(protected.difference(rules)):
        errors.append(f".dockerignore: missing local state exclusion {pattern}")
    # Docker applies exceptions in order. Keep the few published inputs explicit.
    public = {
        "!.env.example", "!configs/job_queue.example.env", "!ckpt/README.md", "!ckpt/manifest.json",
        "!docs/manual/", "!docs/wiki/", "!docs/README.md", "!data/README.md", "!data/*/*_HF.json",
        "!data/YourOwnDataset/.keep", "!img/agent_role/", "!img/agent_role/*.png",
    }
    exceptions = {rule for rule in rules if rule.startswith("!")}
    for pattern in sorted(public ^ exceptions):
        errors.append(f".dockerignore: review public input exception {pattern}")
    before_stage = re.split(r"(?im)^\s*FROM\s+", dockerfile, maxsplit=1)[0]
    if not re.search(r"(?im)^\s*ARG\s+BASE_IMAGE=\S+", before_stage):
        errors.append("docker/Dockerfile: define BASE_IMAGE before the first FROM")
    if not re.search(r"(?im)^\s*COPY\s+img/agent_role/\s+\./img/agent_role/\s*$", dockerfile):
        errors.append("docker/Dockerfile: include only the published role icons from img/")
    return errors


def misplaced_tests(root):
    """Keep first-party Python tests in component directories under tests/."""
    misplaced = [path for path in (root / 'tests').glob('*.py')
                 if path.name.startswith('test_') or path.name.endswith('_test.py')]
    for name in ('backend', 'mcp_tools', 'src'):
        for path in (root / name).rglob('*.py'):
            parts = path.relative_to(root).parts
            if 'vendor' in parts or any(part.startswith('_legacy') for part in parts):
                continue
            if path.name.startswith('test_') or path.name.endswith('_test.py'):
                misplaced.append(path)
    return [f'{p.relative_to(root)}: place this test in tests/<component>/'
            for p in sorted(misplaced)]


def exact_entry(path):
    """Match directory entries by spelling even on case-insensitive hosts."""
    return path.parent.is_dir() and any(entry.name == path.name for entry in path.parent.iterdir())


def check(root=ROOT):
    errors = dataset_config_errors(root) + misplaced_tests(root) + docker_packaging_errors(root)
    for name in ('config', 'script', 'Scripts', 'epitope_miner', 'insulin_variants', 'src/tools', 'src/tool_runtime', 'src/web_v2', 'src/web', 'src/webui.py', 'src/frpc_hub.py', 'Scripts_notebook.ipynb', 'install_config.json', 'mcp_tools/runtimes', 'mcp_tools/tool_runtime', 'mcp_tools/tools/train', 'mcp_tools/tools/mutation', 'mcp_tools/tools/denovo', 'mcp_tools/tools/external', 'mcp_tools/tools/evolved', 'third_party', 'requirements-sandbox-cube.txt', 'requirements-sandbox-e2b.txt'):
        path = root / name
        if exact_entry(path):
            errors.append('Relocate duplicate, legacy or generated root content: ' + name)
    for path in (root / 'scripts/examples').rglob('*.sh'):
        text = path.read_text(encoding='utf-8')
        if 'src/tools/' in text or 'script/tools/' in text or '-m tools.' in text:
            errors.append(str(path.relative_to(root)) + ': stale tool entry point')
        for module in re.findall(r'\bpython\s+-m\s+([\w.]+)', text):
            target = root.joinpath(*module.split('.'))
            if not target.with_suffix('.py').is_file() and not (target / '__main__.py').is_file():
                errors.append(f'{path.relative_to(root)}: missing Python entry point {module}')
    for area in ('backend', 'mcp_tools', 'src/agent', 'scripts', 'tests', '.install'):
        for path in (root / area).rglob('*.py'):
            # Frozen historical audit capsules are hash-verified evidence, not live workers.
            if '__pycache__' in path.parts or 'vendor' in path.parts or any(p.startswith('_legacy') for p in path.parts):
                continue
            try:
                tree = ast.parse(path.read_text(encoding='utf-8'))
            except (SyntaxError, UnicodeError) as exc:
                errors.append(str(path.relative_to(root)) + ': ' + str(exc))
                continue
            errors.extend(harness_worker_import_errors(path, tree, root))
            for node in ast.walk(tree):
                names = ([node.module] if isinstance(node, ast.ImportFrom) and not node.level
                         else [a.name for a in node.names] if isinstance(node, ast.Import) else [])
                if any(name and any(name == old or name.startswith(old + '.') for old in OLD_MODULES) for name in names):
                    errors.append(f'{path.relative_to(root)}:{node.lineno}: use a canonical backend/mcp_tools import')
    example = root / 'configs/model_runtimes.example.json'
    data = json.loads(example.read_text(encoding='utf-8'))
    for name, entry in data.items():
        if entry.get('enabled') is not False:
            errors.append('Runtime templates must start disabled: ' + name)
        for key in ('python', 'root', 'executable', 'weights', 'installation', 'config', 'filters', 'advanced', 'model_dir', 'confidence_model_dir', 'cache', 'structure_weights'):
            if entry.get(key) and Path(entry[key]).is_absolute():
                errors.append('Template paths must be repository-relative: ' + name + '.' + key)
    return errors


if __name__ == '__main__':
    issues = check()
    if issues:
        raise SystemExit('\n'.join(issues))
    print('Canonical packages, configuration layout and relative runtime templates: OK')
