"""Learn the Scientist Markdown editor's preflight plan from independent exports.

Only document structure enters this module. It cannot call tools, read project
files, edit the stored task, or affect which scientific results are reported.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass

from .report_proof import FIELDS, MARKERS, Fragment, Rule

WINDOW = 3


def planned(rules, part):
    return any(r.applies(part.field, part.multiline, part.hints) for r in rules)


def measure(rules, parts):
    retry = False
    scans = 0
    for p in parts:
        preflight = planned(rules, p)
        retry |= bool(p.errors) and not preflight
        scans += int(preflight)
    return int(retry), scans


def scan_count(rules, parts):
    # Mandatory proof plus one extra scan on a preflight OR a corrected fragment.
    return len(parts) + sum(bool(p.errors) or planned(rules, p) for p in parts)


@dataclass(frozen=True)
class Candidate:
    rule: Rule
    after: int
    replaces: Rule | None = None


class LessonBook:
    """A single session's append-only sequence of report drafts and revisions."""

    def __init__(self):
        self.versions = [()]
        self.version = 0
        self.seen = set()
        self.timeline = []
        self.decisions = []
        self.examples = []
        self.pending = None
        self.panel = []
        self.blocked = set()
        self.regressions = set()
        self.false_alarms = set()
        self.development_failures = set()

    @property
    def rules(self):
        return self.versions[self.version]

    def _narrow(self):
        # Repeated false alarms can trigger a replacement, not just an
        # extra guard. Only development observations are used to fit it.
        options = []
        for old in self.rules:
            if "*" not in (old.field, old.layout):
                continue
            count = sum(
                any(not p.errors and old.applies(p.field, p.multiline, p.hints) for p in parts)
                for parts in self.examples
            )
            if count < 2:
                continue
            fields = FIELDS if old.field == "*" else (old.field,)
            layouts = ("single", "multi") if old.layout == "*" else (old.layout,)
            for field in (old.field, *fields):
                for layout in (old.layout, *layouts):
                    rule = Rule(old.marker, field, layout)
                    if rule in self.rules or (old, rule) in self.blocked:
                        continue
                    trial = tuple(rule if r == old else r for r in self.rules)
                    if any(not planned(trial, p) for p in self.development_failures if planned(self.rules, p)):
                        continue
                    savings = sum(measure(self.rules, row)[1] - measure(trial, row)[1] for row in self.examples)
                    if savings:
                        options.append((-savings, rule, old))
        if options:
            _, replacement, old = min(options)
            self.pending = Candidate(replacement, len(self.timeline), old)
            self.examples = []

    def _propose(self):
        # Synthesize predicates from actual missed edits. An overly broad
        # predicate rejected for unnecessary work must specialize next time.
        choices = Counter()
        for parts in self.examples:
            available = set()
            for part in parts:
                if planned(self.rules, part):
                    continue
                layout = "multi" if part.multiline else "single"
                for marker in part.errors:
                    if marker in part.hints:
                        for scope in ("*", part.field):
                            for shape in ("*", layout):
                                available.add(Rule(marker, scope, shape))
            choices.update(available)
        # A new, broader guard cannot silently reintroduce a rejected false alarm.
        viable = [r for r, n in choices.items() if n >= 2 and not any(planned((r,), p) for p in self.false_alarms)]
        if not viable:
            self._narrow()
            return

        def rank(rule):
            trial = (*self.rules, rule)
            scores = [measure(trial, parts) for parts in self.examples]
            misses = sum(m for m, _ in scores)
            work = sum(w for _, w in scores)
            return misses, work, -choices[rule], rule

        self.pending = Candidate(min(viable, key=rank), len(self.timeline))
        self.examples = []

    def _decide(self):
        proposal = self.pending
        updated = tuple(r for r in self.rules if r != proposal.replaces) + (proposal.rule,)
        gains = waste = lost = saved = 0
        for parts in self.panel:
            before, _ = measure(self.rules, parts)
            after, _ = measure(updated, parts)
            saved += scan_count(self.rules, parts) - scan_count(updated, parts)
            gains += int(after < before)
            lost += int(after > before)
            waste += sum(not p.errors and not planned(self.rules, p) and planned(updated, p) for p in parts)
        # Preserve every previous early fix, even after an explicit restore.
        broken = sum(not planned(updated, p) for p in self.regressions if planned(self.rules, p))
        if lost or broken:
            self.blocked.add((proposal.replaces, proposal.rule))
            reason = "regression"
        elif saved < 0:
            self.false_alarms.update(
                p
                for row in self.panel
                for p in row
                if not p.errors and not planned(self.rules, p) and planned(updated, p)
            )
            reason = "excess_preflight"
        elif not gains and not saved:
            reason = "no_gain"
        else:
            reason = "accepted"
        parent = self.version
        if reason == "accepted":
            self.versions.append(updated)
            self.version = len(self.versions) - 1
        self.decisions.append(
            {
                "rule": asdict(proposal.rule),
                "replaces": asdict(proposal.replaces) if proposal.replaces else None,
                "saved_scans": saved,
                "broken": broken,
                "frozen_after": proposal.after,
                "end": len(self.timeline),
                "parent": parent,
                "version": self.version,
                "reason": reason,
                "saved_revisions": gains,
                "lost": lost,
                "unnecessary_preflights": waste,
                "prior_failure_patterns": len(self.regressions),
            }
        )
        self.pending = None
        self.panel = []

    def observe(self, key, parts):
        if key in self.seen:
            raise ValueError("Duplicate report task")
        self.seen.add(key)
        retry, scans = measure(self.rules, parts)
        self.timeline.append(
            {
                "version": self.version,
                "revisions": retry,
                "preflights": scans,
                "scans": scan_count(self.rules, parts),
                "without_preflight": int(any(p.errors for p in parts)),
                "fields": len(parts),
            }
        )
        if self.pending is None:
            self.development_failures.update(p for p in parts if p.errors)
            self.examples.append(parts)
            self.examples = self.examples[-12:]
            self._propose()
        else:
            self.panel.append(parts)
            if len(self.panel) == WINDOW:
                self._decide()
        self.regressions.update(p for p in parts if p.errors)

    def restore(self, index):
        if type(index) is not int or index == self.version or not 0 <= index < len(self.versions):
            raise ValueError("Unknown or active report version")
        self.decisions.append(
            {
                "reason": "restored",
                "parent": self.version,
                "version": index,
                "end": len(self.timeline),
                "abandoned": asdict(self.pending) if self.pending else None,
            }
        )
        self.version = index
        self.examples = []
        self.panel = []
        self.pending = None
        self.blocked.clear()

    def summary(self):
        return {
            "version": self.version,
            "versions": len(self.versions),
            "tasks": len(self.seen),
            "rules": [asdict(rule) for rule in self.rules],
            "candidate": asdict(self.pending) if self.pending else None,
            "panel_size": len(self.panel),
            "history": self.decisions,
            "timeline": self.timeline,
            "failure_patterns": [asdict(p) for p in sorted(self.regressions, key=repr)],
            "rejected_false_alarms": [asdict(p) for p in sorted(self.false_alarms, key=repr)],
        }


def decode(parts):
    """Parse only the closed vocabulary of structural features, never free text."""
    if not isinstance(parts, list) or not 1 <= len(parts) <= 1024:
        raise ValueError("Invalid report observation")
    for entry in parts:
        if not isinstance(entry, list) or len(entry) != 4:
            raise ValueError("Invalid report field")
        field, multiline, hints, errors = entry
        if field not in FIELDS or type(multiline) is not bool:
            raise ValueError("Unknown report field")
        for values in (hints, errors):
            if not isinstance(values, list) or not all(v in MARKERS for v in values) or len(set(values)) != len(values):
                raise ValueError("Unknown Markdown feature")
        if not set(errors).issubset(hints):
            raise ValueError("Inconsistent document structure")
        yield Fragment(field, multiline, tuple(hints), tuple(errors))
