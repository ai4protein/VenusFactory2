"""Exercise the restricted writer's schema file before making a reservation."""
import json
import os
from pathlib import Path
import tempfile


def location(directory, protected):
    if not (directory.is_absolute() and directory.is_dir() and directory.resolve() == directory):
        raise ValueError("Use a real, absolute temporary directory")
    for item in protected:
        root = item.resolve()
        if directory.is_relative_to(root) or root.is_relative_to(directory):
            raise ValueError("Separate temporary files from protected inputs")


def check(gate, reader, fields, protected):
    """Use the original save routine and the same default directory as a real turn."""
    if gate.turns or gate.started or gate.allowed or gate.directory.exists() or gate.directory.is_symlink():
        raise ValueError("A preflight cannot resume a reservation")
    root = Path(os.environ["VF2_REVIEW_SCRATCH"])
    location(root, protected)
    if Path(tempfile.gettempdir()) != root or gate.tmp != root:
        raise ValueError("Different temporary directories")
    expected = dict(type="object", required=list(fields), additionalProperties=False,
                    properties={name: {"type": "string"} for name in fields})
    with tempfile.TemporaryDirectory() as raw:
        folder = Path(raw)
        if folder.parent != root or folder.resolve() != folder:
            raise ValueError("Unexpected schema directory")
        path = folder/"schema.json"
        reader._save(path, expected)
        if path.resolve() != path or not path.is_file() or set(folder.iterdir()) != {path}:
            raise ValueError("Unexpected schema file")
        received = json.loads(path.read_bytes(), object_pairs_hook=reader._unique)
        if received != expected:
            raise ValueError("Different response schema")
    if folder.exists() or gate.turns or gate.started or gate.allowed or gate.directory.exists():
        raise ValueError("The scratch test changed the reservation state")
