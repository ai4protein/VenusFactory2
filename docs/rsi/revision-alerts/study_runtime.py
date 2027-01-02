"""Resolve the earlier offline readers under their own paths, without changing the application."""
from pathlib import Path
import sys

from source import AREA, REPO, require


SERIES = AREA.parent/"assessment-changes"
COVERAGE = AREA.parent/"evidence-availability"
CODE = REPO/"src/agent/scientist/evidence_lab"
sys.path.insert(0, str(SERIES))

import editions
import independent
import reference
import feedback
import edition_oracle
import access_forecast
import verify_forecasts
from agent.scientist.evidence_lab import audit_policy, forecast_review, dated_review

for folder, parts in (
    (SERIES, (editions, independent, reference, feedback, edition_oracle)),
    (COVERAGE, (access_forecast, verify_forecasts)),
    (CODE, (audit_policy, forecast_review, dated_review)),
):
    for module in parts:
        require(Path(module.__file__).resolve().parent == folder, "wrong earlier module")
