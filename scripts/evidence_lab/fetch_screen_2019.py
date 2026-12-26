"""Retrieve or verify the 2019 CLEF content judgments and Sheffield runs.

Only file bytes are checked. No judgments are matched to the ranking data.
"""
from __future__ import annotations

import argparse
from http.client import HTTPException
from pathlib import Path

from .fetch_screen_external import CLEF, _ensure


TEST = f"{CLEF}/2019-TAR/Task2/Testing"
SHEFFIELD = f"{CLEF}/2019-TAR/participant-runs/Runs/University%20of%20Sheffield"
JUDGMENTS = (
    (f"{TEST}/DTA/qrels/full.test.dta.content.2019.qrels",
     1007193, "14dbf58e74e554c3a4e3f132c07abc83bb0efe7e24ca654cde4d270ad49194b3"),
    (f"{TEST}/Intervention/qrels/full.test.intervention.content.2019.qrels",
     1427864, "c38bfe760c25196f48b34fd23819e78263fd9cabd559ee0f706ce06de134ee81"),
    (f"{TEST}/Prognosis/qrels/full.test.prognosis.content.2019.qrels",
     111111, "1cf78afaf208f57090ed753462d8c3a0e1e3786d13fb83ec0e39aba5384ad866"),
    (f"{TEST}/Qualitative/qrels/full.test.qualitative.content.2019.qrels",
     215721, "6b6155deb7965b89c8be37175fe253fdea66baf35eed1d57c79101f38fa17dbb"),
)
# Capitalization and separators differ by group in the original submission.
RANKINGS = (
    (f"{SHEFFIELD}/DTA/DTA_sheffield-baseline",
     1610920, "efbbeecfc1db880d347c73838d21891c40fa337768c664cf978971deb3d0bd70"),
    (f"{SHEFFIELD}/DTA/DTA_sheffield-Chi-Squared",
     1703268, "3fab4548ffdaaaaea5b38d65cd9573bfba130a3c67cbfeb37787ca48968b41eb"),
    (f"{SHEFFIELD}/DTA/DTA_sheffield-Log_Likelihood",
     1796771, "f1ab08c1aa8899a00304f8b6577a49d5ca391586414bd85a4c5e3c4a753ad378"),
    (f"{SHEFFIELD}/DTA/DTA_sheffield-Odds_Ratio",
     1675550, "e27fe1c9f61db0c2202ff70fe064a049e5b23de71e9e97695b2ed9e87bc6dfba"),
    (f"{SHEFFIELD}/Intervention/Intervention_sheffield-baseline",
     2207070, "ee968c64c33aca59478d1bd1b36fbb82314ed57952d43339c181dc17a58b9c70"),
    (f"{SHEFFIELD}/Intervention/Intervention_sheffield-Chi_Squared",
     2336402, "db00c0903144895727d846955da6e3db6661ea809bdf05d313a7308e23813895"),
    (f"{SHEFFIELD}/Intervention/Intervention_sheffield-Log_likelihood",
     2469357, "6ae4f0eed3eb768fdc6a4712982396ae5250ccbbdd5c23c92bbfc58c5ae74987"),
    (f"{SHEFFIELD}/Intervention/Intervention_sheffield-Odds_Ratio",
     2301543, "b69862bbadfb26c267e6f455578efc9c32975e298ecad7b6f3eddbb5cb865e84"),
)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("old", type=Path, help="Directory containing prior inputs and the four 2019 qrels")
    parser.add_argument("new", type=Path, help="Separate directory for eight 2019 Sheffield runs")
    parser.add_argument("--verify-only", action="store_true", help="Do not write or contact the network")
    args = parser.parse_args(argv)
    locations = ((args.old, JUDGMENTS), (args.new, RANKINGS))
    if args.old.resolve() == args.new.resolve():
        parser.error("Supply distinct directories for judgments and rankings")
    for folder, _ in locations:
        if folder.is_symlink() or (folder.exists() and not folder.is_dir()):
            parser.error("Expected ordinary input directories")
    failed = False
    for folder, sources in locations:
        if not args.verify_only:
            folder.mkdir(parents=True, exist_ok=True)
        for url, size, digest in sources:
            name = url.rsplit("/", 1)[-1]
            try:
                status = _ensure(folder / name, url, size, digest, args.verify_only)
            except (HTTPException, OSError, ValueError) as exc:
                print(f"FAILED {name} ({exc})")
                failed = True
            else:
                print(f"{status} {name} {size} {digest}")
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
