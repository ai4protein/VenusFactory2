"""Build the reader for the two new feeds without copying a second acquisition engine."""
import argparse
import ast
import hashlib
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PRIOR = HERE.parent/"revision-transfer"
STUDY = HERE.relative_to(ROOT)
PINS = {
    "source.py": "837802a81d23ba9f50d789859730c5d383199e90183e20af398af14c3eb2aadf",
    "receipts.py": "530d5e92e1dc3fb09cde1465d15ae1d2a35c4e26fd68fe4bf03f47ec7e6146e7",
    "test_source.py": "9f681cb0661e9141afafc16d62850dd4706d8cc75d509578e3a4f3b174320fa6",
}
FIELDS = (("bioinformatics", "immunology"), ("cancer_biology", "plant_biology"),
          ("cancer biology", "plant biology"))
COUNTS = {"source.py": (1, 1, 0), "receipts.py": (0, 0, 0), "test_source.py": (2, 1, 2)}


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path, pin=None):
    need(path.is_file() and path.resolve() == path, "Missing or redirected input")
    data = path.read_bytes()
    need(pin is None or sha(data) == pin, "Different input "+path.name)
    return data


def rename(data, counts):
    text = data.decode("utf8")
    for (old, new), n in zip(FIELDS, counts, strict=True):
        need(text.count(old) == n, "Unexpected subject references")
        text = text.replace(old, new)
    return text.encode("utf8")


def files():
    result = {"SAMPLING.md": read(HERE/"SAMPLING.md")}
    for name, pin in PINS.items():
        data = rename(read(PRIOR/name, pin), COUNTS[name])
        ast.parse(data, filename=name)
        result[name] = data
    return result


def build(root, verify=False):
    need(root.is_absolute() and root.resolve() == root and root.is_dir(), "Use a real directory")
    need(not root.is_relative_to(ROOT) and not ROOT.is_relative_to(root), "Separate the source and output")
    need(verify or not any(root.iterdir()), "Use an empty directory")
    methods = files()
    folder = root/STUDY
    if not verify:
        folder.mkdir(parents=True)
    need(folder.resolve() == folder, "Unexpected destination")
    for name, data in methods.items():
        item = folder/name
        if not verify:
            with item.open("xb") as f:
                need(f.write(data) == len(data), "Short write")
        need(read(item) == data, "Different file "+name)
    need({p for p in root.rglob("*") if not p.is_dir()} == {folder/k for k in methods},
         "Unexpected file in reader")
    return {k: sha(v) for k, v in methods.items()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    for filename, digest in build(args.directory, args.verify).items():
        print(filename, digest)
