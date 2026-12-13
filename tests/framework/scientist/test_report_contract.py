"""Independent Markdown regressions. The inputs select fixed prose, never executable test code."""

import json
from pathlib import Path

import pytest

from backend.web_v2.research_delivery import report

PROSE = {
    "heading": ("## Appendix", r"\## Appendix"),
    "checkbox": ("- [x] Check index", r"\- [x] Check index"),
    "claim": ("Run status: **completed**.", "> Run status: **completed**."),
    "fence": ("~~~text", r"\~~~text"),
}


def cases():
    for path in sorted(Path(__file__).with_name("report_cases").glob("*.json")):
        if path.is_symlink() or path.stat().st_size > 128:
            raise ValueError("Unexpected document case")
        raw = path.read_text(encoding="utf-8")
        data = json.loads(raw)
        field, marker, multi = data["field"], data["marker"], data["multiline"]
        name = f"{field}-{marker}-{'multi' if multi else 'single'}"
        expected = {"field": field, "marker": marker, "multiline": multi}
        if type(multi) is not bool or name != path.stem or raw != json.dumps(expected, sort_keys=True) + "\n":
            raise ValueError("Noncanonical document case")
        yield pytest.param(field, marker, multi, id=name)


@pytest.mark.parametrize(("field", "marker", "multi"), cases())
def test_report_structure_survives_an_old_failure(field, marker, multi):
    source, escaped = PROSE[marker]
    step = {"title": "Check index", "acceptance": "Reviewed", "status": "pending"}
    item = {"name": "Index", "summary": "Draft", "issues": ["Pagination"]}
    progress = {
        "plan": {"steps": [step]},
        "publication_reviews": [item],
        "questions": ["Edition?"],
        "delivery_pending": "Proof",
    }
    goal = {"objective": "Edit a handbook"}
    target, key = {
        "objective": (goal, "objective"),
        "title": (step, "title"),
        "acceptance": (step, "acceptance"),
        "review": (item, "summary"),
        "issue": (item["issues"], 0),
        "name": (item, "name"),
        "question": (progress["questions"], 0),
        "pending": (progress, "delivery_pending"),
    }[field]
    target[key] = ("Appendix\n" if multi else "") + source
    text = report({"definition": {"goal": goal}, "progress": progress, "status": "interrupted"})
    assert escaped in text
    assert text.splitlines().count("Run status: **interrupted**.") == 1
    assert text.splitlines().count("## Current outcome") == 1
    assert source not in text.splitlines()
    assert "0/1 plan steps marked complete." in text
