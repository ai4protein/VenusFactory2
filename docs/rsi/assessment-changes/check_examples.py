"""Run the simulated assessment tests from a regular environment with NumPy installed."""
import argparse
import json
import os
import re
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


HERE = Path(__file__).resolve().parent


def test_environment():
    try:
        import numpy
    except ModuleNotFoundError as error:
        if error.name != "numpy":
            raise
        raise SystemExit("Use the project Python environment with NumPy installed.") from error
    # The cold import test starts another Python with -S and checks both
    # import orders. Pass the installation through, including in a venv.
    env = os.environ.copy()
    for key in ("VF2_REVIEW_CACHE", "VF2_REVIEW_XML", "CODEX_APP_RUNTIME_CLI_PATH", "PYTHONHOME"):
        env.pop(key, None)
    env.update(PYTHONPATH=str(Path(numpy.__file__).resolve().parents[1]),
               OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1",
               PYTHONUTF8="1", PYTHON_DOTENV_DISABLED="1")
    return env


def verify_draws():
    import test_separation as demo

    bounds, report = demo.exercise(50_000)
    checked = demo.check_separation.compare(bounds, report)
    print("Simulated assessments, tests, comparisons, draws",
          report["targets"], checked, len(report["contrasts"]), bounds["draws"])
    print("Simulated bounds", demo.e.sha(demo.e.pack(bounds)))


def sources():
    """Use the inputs of the clean pre-issue rehearsal, including its earlier readers."""
    root = HERE.parents[2]
    listing = json.loads((HERE / "example_inputs.json").read_text(encoding="ascii"))
    files = {}
    for directory, names in listing.items():
        if not re.fullmatch(r"(?:docs/rsi/[\w-]+(?:/source)?|src/agent/scientist(?:/evidence_lab)?|tests/rsi)",
                            directory):
            raise ValueError("Unexpected simulation directory")
        for name in names:
            if not re.fullmatch(r"[\w.-]+\.(?:py|json|md|lock)", name):
                raise ValueError("Unexpected simulation file")
            path = root / directory / name
            if path.resolve(strict=True) != path or not path.is_file() or path in files:
                raise ValueError("Invalid simulation input")
            files[path] = path.relative_to(root)
    tests = {p for d in (HERE, HERE / "source") for p in d.glob("test_*.py")}
    if not tests.issubset(files):
        raise ValueError("Include all simulated tests in example_inputs.json")
    return files


def stage(destination):
    """Give the original reservation checks an empty output directory."""
    folder = destination / HERE.relative_to(HERE.parents[2])
    for source, name in sources().items():
        path = destination / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as out:
            out.write(source.read_bytes())
    if any(folder.glob("*_g*.lock")) or (folder / "prediction.lock").exists():
        raise ValueError("Published outputs in simulated workspace")
    return folder


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--resample", action="store_true", help="Also verify all simulated resampling bounds.")
    args = parser.parse_args()
    env = test_environment()
    python = [sys.executable, "-B", "-S", "-W", "error"]
    with TemporaryDirectory(prefix="vf2-assessment-examples-") as tmp:
        folder = stage(Path(tmp).resolve(strict=True))
        for extra in ([], ["-s", "source"]):
            subprocess.run([*python, "-m", "unittest", "discover", "-q", *extra],
                           cwd=folder, env=env, check=True)
    if args.resample:
        subprocess.run([*python, "-c", "import check_examples as c; c.verify_draws()"],
                       cwd=HERE, env=env, check=True)


if __name__ == "__main__":
    main()
