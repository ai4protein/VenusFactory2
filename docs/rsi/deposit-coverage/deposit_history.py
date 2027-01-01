"""Read the original journal placement without loading a forecasting engine."""
from pathlib import Path
import re
import sys

from deposit_service import STUDY
import access_admission as intake
from availability import PREVIOUS, document, home, need, order, read

need(intake.HERE == STUDY)
sys.path.insert(0, str(PREVIOUS))
try:
    import text_fields
finally:
    sys.path.pop(0)
need(Path(text_fields.__file__).resolve() == PREVIOUS/"text_fields.py")
read(PREVIOUS/"text_fields.py", intake.EARLIER["text_fields.py"])


def validate(assignment, counts):
    minimum = intake.screen.MINIMUM
    need(set(assignment) == set(counts["sizes"]) == set(minimum))
    placed, assigned = set(), set()
    for role, panels in assignment.items():
        need(len(panels) == counts["sizes"][role] >= minimum[role])
        for panel in panels:
            journal, works = panel["group"], panel["works"]
            need(journal not in placed and len(works) == len(set(works)) == 8 and assigned.isdisjoint(works))
            need(all(type(v) is str and re.fullmatch("[a-f0-9]{64}", v) for v in [journal, *works]))
            assigned.update(works)
            placed.add(journal)
    need(len(placed) == counts["journals"] and 8*len(placed) == len(assigned) == counts["articles"])


def eligibility(pin):
    material = document(intake.REPORT, pin)
    previous = document(intake.LOCK, material["plan"])
    need(read(intake.LOCK) == intake.protocol(previous["collection"]))
    counts = material["sample"]
    need(counts["sufficient"] is True and counts["missing"] == [])
    panels = document(home()/"panels.json", material["assignment"])
    validate(panels, counts)
    return panels, document(intake.pages.RESULT, previous["collection"])
