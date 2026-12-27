"""Exchange the entry and continuation scores of installed linked checkpoints.

Rows are indexed by panel and then writing sequence. In each cell name the
first index is entry and the second is continuation. Gains are equally weighted
over eight operational forecast windows, then over sequences and panels.
"""
from fractions import Fraction as Q
import json

import lag_transfer
import loop
from reader import digest, require, save, wire


_PAIRS = ((1, 3), (3, 5), (0, 5))


def _effects(old_old, new_old, old_new, new_new):
    entry = ((new_old - old_old) + (new_new - old_new)) / 2
    keep = ((old_new - old_old) + (new_new - new_old)) / 2
    total = new_new - old_old
    interaction = (new_new - old_new) - (new_old - old_old)
    require(entry + keep == total, "contributions do not sum to the observed change")
    return dict(old_old=old_old, new_old=new_old, old_new=old_new, new_new=new_new,
                entry=entry, keep=keep, total=total, interaction=interaction)


def _swap(windows, episode, panel, programs, old_key, new_key):
    old, new = programs[old_key], programs[new_key]

    def cell(entry, keep, endpoint=None):
        # Fresh lower-level replay. Earlier forced votes belong to this hybrid.
        rule = dict(entry=entry["entry"], keep=keep["keep"])
        outcomes = loop.play(rule, episode)
        score = lag_transfer.score(windows, outcomes)
        if endpoint is not None:
            reported = panel["rules"][endpoint]["results"]["full"]
            require(wire(score) == wire(reported), "checkpoint score mismatch")
        value = Q(score["value"])
        require(value <= Q(panel["ceiling"]), "hybrid exceeds joint ceiling")
        return value

    return _effects(cell(old, old, old_key), cell(new, old), cell(old, new),
                    cell(new, new, new_key))


def _average(items):
    return {k: sum(row[k] for row in items) / len(items) for k in items[0]}


def _strings(row):
    return {k: str(v) for k, v in row.items()}


def _deletion(items):
    """Remove one entire unit at a time, including every duplicate checkpoint."""
    if len(items) < 2:
        return dict(without=[], min={}, max={})
    without = [_average(items[:i] + items[i+1:]) for i in range(len(items))]
    return dict(without=list(map(_strings, without)),
                min={k: str(min(r[k] for r in without)) for k in items[0]},
                max={k: str(max(r[k] for r in without)) for k in items[0]})


def _summarize(rows):
    panels = [_average(row) for row in rows]
    sequences = [_average(column) for column in zip(*rows, strict=True)]
    mean = _average(panels)
    require(mean == _average(sequences), "unbalanced swap design")
    signs = {k: dict(positive=sum(p[k] > 0 for p in panels),
                     zero=sum(p[k] == 0 for p in panels),
                     negative=sum(p[k] < 0 for p in panels)) for k in mean}
    return dict(rows=[list(map(_strings, row)) for row in rows],
                panels=list(map(_strings, panels)), sequences=list(map(_strings, sequences)),
                mean=_strings(mean), signs=signs,
                deletion=dict(panels=_deletion(panels), sequences=_deletion(sequences)))


def run(bank, pilot, transfer):
    """Return a linked-writing decomposition without reading or writing files."""
    require(transfer["panel_source"] == digest(wire(bank)), "panel source mismatch")
    require(transfer["pilot"] == digest(wire(pilot)), "pilot source mismatch")
    programs, paths = lag_transfer.inventory(pilot)
    require(paths == transfer["paths"], "installed paths mismatch")
    require(bool(bank["panels"]) and len(bank["panels"]) == len(transfer["panels"]),
            "unpaired panels")
    chains = [paths[f"{s}-linked"] for s in loop.SEQS]
    outcomes = {f"{a}-{b}": [] for a, b in _PAIRS}
    for item, panel in zip(bank["panels"], transfer["panels"], strict=True):
        windows = item["windows"]
        episode = lag_transfer.episode(windows)
        for a, b in _PAIRS:
            row = [_swap(windows, episode, panel, programs, chain[a], chain[b])
                   for chain in chains]
            outcomes[f"{a}-{b}"].append(row)
    return dict(transfer=digest(wire(transfer)), panels=len(bank["panels"]),
                sequences=len(chains), comparisons={k: _summarize(v) for k, v in outcomes.items()})


if __name__ == "__main__":
    sources = (json.loads((loop.BASE / name).read_bytes())
               for name in ("lag_panel.json", "pilot.json", "lag_transfer.json"))
    save(loop.BASE / "interactions.json", run(*sources))
