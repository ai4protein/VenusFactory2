"""Count newly displayed material errors before each proposed gate revision.

Use the feedback and proposals reconstructed by revise.verify. A displayed
error followed by a changed draft is an opportunity to learn, not proof
that the error caused the revision or that any journal installed it.
"""

import hashlib
import json


ARMS = ("matched", "reassigned", "absent")
JOURNALS = 27
THRESHOLD = 8


def _check(ok):
    if not ok:
        raise ValueError("Inconsistent reviewer exposure records")


def _index(rows):
    _check(type(rows) is list and len(rows) == 8 * len(ARMS) * 4)
    result = {}
    for row in rows:
        _check(type(row) is dict and type(row.get("case")) is str)
        case = row["case"]
        _check(case not in result)
        result[case] = row
    return result


def _counts(row, size):
    _check(type(row) is list and len(row) == size)
    _check(all(type(x) is int and 0 <= x <= JOURNALS for x in row))
    return row.copy()


def _wave(summary, arm, generation, valid_versions):
    if arm == "absent":
        _check(summary is None)
        return [0] * 3, {}
    _check(type(summary) is dict and type(summary.get("acting")) is dict)
    exposed = _counts(summary.get("exposed"), 3)
    acting = {}
    for key, counts in summary["acting"].items():
        # At Gg the last native offer was g-1. Its own gate cannot act on it.
        _check(key in valid_versions and int(key) <= generation - 2)
        n, missed, install, restore = _counts(counts, 4)
        _check(n > 0 and missed + install + restore <= n)
        _check(not restore or (generation >= 3 and key != "0"))
        acting[key] = counts.copy()
    _check(sum(v[0] for v in acting.values()) == (0 if generation == 1 else JOURNALS))
    return exposed, acting


def _totals():
    return dict(exposed=[0]*3, valid_exposed=[0]*3, changed_gate_exposed=[0]*3)


def _add(target, counts):
    for i, value in enumerate(counts):
        target[i] += value


def _block(arm, block, feedback, logs):
    waves = []
    cumulative = []
    current_draft = current_gate = 0
    valid_versions = {"0"}
    acting = {str(i): [0]*4 for i in range(5)}
    by_gate = {str(i): _totals() for i in range(5)}
    totals = _totals()
    for g in range(1, 5):
        case = f"upgrade-{block}-{arm}-{g}"
        _check(case in feedback and case in logs)
        entry, log = feedback[case], logs[case]
        _check(type(entry.get("wave")) is int and entry["wave"] == g)
        _check(type(log.get("generation")) is int and log["generation"] == g)
        _check(type(log.get("block")) is int and log["block"] == block and log.get("arm") == arm)
        _check("summary" in entry)
        cumulative.append(entry["summary"])
        raw = json.dumps(cumulative, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
        _check(hashlib.sha256(raw).hexdigest() == entry.get("displayed"))
        request = entry.get("request")
        _check(type(request) is str and len(request) == 64 and all(c in "0123456789abcdef" for c in request))
        status, changed = log.get("status"), log.get("changed_gate")
        _check(status in ("valid", "invalid_expression", "failed_delivery"))
        valid = status == "valid"
        _check(type(changed) is bool and (valid or not changed))

        # Each summary already counts distinct journals per action in its
        # disjoint wave. Only the final entry of this prompt is new.
        exposed, native = _wave(entry["summary"], arm, g, valid_versions)
        for key, counts in native.items():
            _add(acting[key], counts)
        for record in (totals, by_gate[str(current_gate)]):
            _add(record["exposed"], exposed)
            if valid:
                _add(record["valid_exposed"], exposed)
            if changed:
                _add(record["changed_gate_exposed"], exposed)
        waves.append(dict(case=case, generation=g, request=request, displayed=entry["displayed"],
                          draft_version=current_draft, gate_version=current_gate,
                          status=status, valid=valid, changed_gate=changed, exposed=exposed,
                          acting=native))
        if valid:
            valid_versions.add(str(g))
            current_draft = g
            if changed:
                current_gate = g
    return dict(block=block, waves=waves, acting=acting, by_gate=by_gate, **totals)


def summarize(feedback, proposals):
    """Describe common probes and native decisions separately.

    exposed counts first presentations per wave and error type. The valid
    and changed_gate subsets refer only to the immediately following draft.
    by_gate attributes probe errors to the preceding draft gate's last edit.
    acting maps installed version IDs to [decisions, missed, install, restore].
    Zeros in the absent arm mean no report. Reassigned errors are controls.
    A journal can recur across authors, so never pool blocks for eligibility.
    """
    _check(type(proposals) is dict)
    records = _index(feedback)
    logs = _index(proposals.get("logs"))
    arms = {}
    for arm in ARMS:
        blocks = [_block(arm, i, records, logs) for i in range(8)]
        minimum = [min(b["changed_gate_exposed"][i] for b in blocks) for i in range(3)]
        arms[arm] = dict(blocks=blocks, minimum=minimum)
    return dict(actions=["keep", "install", "restore"], arms=arms,
                eligible=[n >= THRESHOLD for n in arms["matched"]["minimum"]])
