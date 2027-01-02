"""Run the simulated assessment tests from a regular environment with NumPy installed."""
import argparse
import os
from pathlib import Path
import subprocess
import sys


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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--resample", action="store_true", help="Also verify all simulated resampling bounds.")
    args = parser.parse_args()
    env = test_environment()
    python = [sys.executable, "-B", "-S", "-W", "error"]
    for extra in ([], ["-s", "source"]):
        subprocess.run([*python, "-m", "unittest", "discover", "-q", *extra], cwd=HERE, env=env, check=True)
    if args.resample:
        subprocess.run([*python, "-c", "import check_examples as c; c.verify_draws()"],
                       cwd=HERE, env=env, check=True)


if __name__ == "__main__":
    main()
