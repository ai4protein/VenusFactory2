"""Fetch the six public CLEF test inputs or check their bytes entirely offline."""
from __future__ import annotations

import argparse
from hashlib import sha256
from http.client import HTTPException
import os
from pathlib import Path
import tempfile
from urllib.request import HTTPRedirectHandler, build_opener


CLEF = "https://raw.githubusercontent.com/CLEF-TAR/tar/dbc13d02bb3e2f8ebc90e62ff47f5eb591e5ca20"
RUNS = ("https://raw.githubusercontent.com/ReemBinHezam/TAR_Stopping_Point_Processes/"
        "709f8083af199e1be897dbb5e7a1e6eae835caf4/RunMultipleRankings/CLEFData/clef_runs")

# Byte counts and digests copied from external/cohorts.json inputs. No access to
# cohort outcomes, downloaded manifests or study outputs is required at runtime.
SOURCES = (
    (f"{CLEF}/2017-TAR/testing/qrels/qrel_content_test.txt",
     3879546, "cfe6a968968e3199a43b7974a29ad887a891c00113146414bdfb572fb5ba59f9"),
    (f"{RUNS}/2017/runs/Sheffield/Test_Data_Sheffield-run-1",
     8320368, "b5f850d660bd925364c988da165ec2167b322020f7734cea055d333bf474dd77"),
    (f"{RUNS}/2017/runs/Sheffield/Test_Data_Sheffield-run-2",
     8554082, "e7c1e50a2e249758b3bfd679a1680a773291e2f0cb108079c6ffb87b45fc18f8"),
    (f"{CLEF}/2018-TAR/Task2/Testing/qrels/full.test.content.2018.qrels",
     4741923, "62bd82244d368673dfb150408639393f28ffbc378ada1be7811b7c3b386fe1e6"),
    (f"{RUNS}/2018/runs/SHEF/sheffield-general_terms.task2",
     15139220, "bf2beccd081ae263e595d1a38a2dcc537994c11fceb742a7e4e29f901f2b3ab6"),
    (f"{RUNS}/2018/runs/SHEF/sheffield-query_terms.task2",
     14498007, "4d0fe321ddf2de1e9b6540a166f0ce578a24ffbb2db411b857ea4b5dce4beb2d"),
)


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError("Unexpected redirect from the pinned source")


def _checked(stream, size, digest):
    data = stream.read(size + 1)
    if len(data) != size or sha256(data).hexdigest() != digest:
        raise ValueError("Size or SHA-256 mismatch")
    return data


def _ensure(path, url, size, digest, verify_only):
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise ValueError("Expected a regular file")
    if path.exists():
        with path.open("rb") as stream:
            _checked(stream, size, digest)
        return "verified"
    if verify_only:
        raise ValueError("Missing input")

    with build_opener(_NoRedirect()).open(url, timeout=60) as response:
        if response.status != 200 or response.geturl() != url:
            raise ValueError("Unexpected response from the pinned source")
        data = _checked(response, size, digest)
    # Publish only complete, verified bytes. A concurrent writer wins without
    # having its file replaced. The private staging file is always unlinked.
    with tempfile.TemporaryDirectory(dir=path.parent) as staging:
        tmp = Path(staging) / "verified"
        tmp.write_bytes(data)
        if os.name == "nt":
            # Windows rename fails on an existing destination. POSIX rename
            # would replace the file, so link it exclusively there.
            os.rename(tmp, path)
        else:
            os.link(tmp, path)
    return "downloaded"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path, help="Directory for the six published test files")
    parser.add_argument("--verify-only", action="store_true", help="Check every file without network access or writes")
    args = parser.parse_args(argv)
    if args.raw.is_symlink() or (args.raw.exists() and not args.raw.is_dir()):
        parser.error("Expected a directory, not a link or file")
    if not args.verify_only:
        args.raw.mkdir(parents=True, exist_ok=True)
    failed = False
    for url, size, digest in SOURCES:
        name = url.rsplit("/", 1)[-1]
        try:
            status = _ensure(args.raw / name, url, size, digest, args.verify_only)
        except (HTTPException, OSError, ValueError) as exc:
            print(f"FAILED {name} ({exc})")
            failed = True
        else:
            print(f"{status} {name} {size} {digest}")
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
