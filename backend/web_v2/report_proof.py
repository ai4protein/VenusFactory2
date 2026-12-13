"""Scientist report drafting. Predicted checks run before composition, proof is mandatory."""

from __future__ import annotations

import re
from dataclasses import dataclass

FIELDS = ("objective", "title", "acceptance", "review", "issue", "question", "pending", "name")
MARKERS = ("heading", "checkbox", "claim", "fence")
_OPEN = re.compile(r"(\x60{3,}|~{3,})(.*)")
_BOX = re.compile(r"(?:[-+*]|\d{1,9}[.)])\s+\[[ xX]\](?:\s|$)")
_CLAIM = re.compile(
    r"Run status:|Research tracker:|Research completion was not recorded|"
    r"Host assessment:|No host assessment is recorded|\d+/\d+\s+plan steps\b"
)


def _suspect(text):
    """Cheap features only. A closed code example and a broken one can look identical here."""
    return tuple(
        key
        for key, flag in zip(
            MARKERS,
            (
                "#" in text,
                "[" in text,
                ":" in text or "recorded" in text or "/" in text,
                "\x60\x60\x60" in text or "~~~" in text,
            ),
            strict=True,
        )
        if flag
    )


def _defects(text):
    """Find competing report structure in a single piece of supplied prose."""
    result = {}
    inside = None
    protected = []
    for i, raw in enumerate(text.split("\n")):
        if raw.expandtabs().startswith("    "):
            continue
        line = raw.strip()
        if inside is not None:
            token, start = inside
            if len(line) >= len(token) and set(line) == {token[0]}:
                protected.append((start, i))
                inside = None
            continue
        match = _OPEN.fullmatch(line)
        if match and not (match[1][0] == "\x60" and "\x60" in match[2]):
            inside = match[1], i
    if inside:
        result[inside[1]] = "fence"
    closed = iter(protected)
    span = next(closed, None)
    for i, raw in enumerate(text.split("\n")):
        if span and i > span[1]:
            span = next(closed, None)
        if (span and span[0] <= i <= span[1]) or raw.expandtabs().startswith("    "):
            continue
        line = raw.strip()
        if re.match(r"^#{1,6}(?:\s|$)", line):
            result[i] = "heading"
        elif _BOX.match(line):
            result[i] = "checkbox"
        elif _CLAIM.match(line):
            result[i] = "claim"
        elif inside and i > inside[1] and _OPEN.fullmatch(line):
            result[i] = "fence"
    return result


def _repair(text, defects):
    lines = text.split("\n")
    for i, kind in defects.items():
        line = lines[i]
        if kind == "claim":
            lines[i] = "> " + line
        else:
            # Escape Markdown punctuation, including the dot in ordered list markers.
            pos = len(line) - len(line.lstrip())
            if kind == "checkbox":
                while line[pos].isdigit():
                    pos += 1
            lines[i] = line[:pos] + "\\" + line[pos:]
    return "\n".join(lines)


@dataclass(frozen=True)
class Fragment:
    field: str
    multiline: bool
    hints: tuple[str, ...]
    errors: tuple[str, ...]


@dataclass(frozen=True, order=True)
class Rule:
    marker: str
    field: str = "*"
    layout: str = "*"

    def applies(self, field, multiline, hints):
        return (
            self.marker in hints
            and self.field in ("*", field)
            and self.layout in ("*", "multi" if multiline else "single")
        )


def compose(render, rules=()):
    """Render once under the frozen policy. Retry the draft if any fragment needs repair."""
    observations = []
    corrected = []
    prepared = 0
    revised_fields = 0

    def field(name, value):
        nonlocal revised_fields, prepared
        text = value.replace("\r\n", "\n").replace("\r", "\n")
        multiline = "\n" in text
        hints = _suspect(text)
        planned = any(r.applies(name, multiline, hints) for r in rules)
        # A code block cannot begin in the middle of a host-generated line.
        # Put its opening delimiter on a line of its own.
        if name in {"title", "acceptance", "issue", "question", "name"} and _OPEN.fullmatch(
            text.split("\n", 1)[0].strip()
        ):
            text = "\n" + text
        prepared += int(planned)
        draft = text
        if planned:
            problems = _defects(text)
            draft = _repair(text, problems)
        # The same proof runs on every first draft, including unflagged fragments.
        residual = _defects(draft)
        if not planned:
            problems = residual
        elif residual:
            raise ValueError("Report preflight did not resolve structural defects")
        observations.append(Fragment(name, multiline, hints, tuple(sorted(set(problems.values())))))
        revised_fields += int(bool(residual))
        corrected.append((name, value, _repair(draft, residual) if residual else draft, bool(residual)))
        return draft

    document = render(field)
    if revised_fields:
        repairs = iter(corrected)

        def revised(name, value):
            previous_name, previous_value, fixed, changed = next(repairs)
            if previous_name != name or previous_value != value:
                raise ValueError("Report inputs changed between drafts")
            # Unchanged fields already passed the same proof on identical bytes.
            if changed and _defects(fixed):
                raise ValueError("Unresolved Scientist document structure")
            return fixed

        document = render(revised)
        if next(repairs, None) is not None:
            raise ValueError("Report fields disappeared between drafts")
    return (
        document,
        observations,
        {
            "drafts": 1 + int(bool(revised_fields)),
            "preflights": prepared,
            "scans": len(observations) + prepared + revised_fields,
        },
    )
