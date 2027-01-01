"""Explain one recorded Scientist review. All input comes from the published numerical files."""
import argparse
import json
import sys

import audit_coverage as audit

sys.path.insert(0, str(audit.LATER))
sys.path.insert(0, str(audit.ROOT/"src"))
sys.path.insert(0, str(audit.LATER.parent/"deposit-coverage"))
import deposit_transfer as transfer
import access_trace as explain
from availability import document, need, read
import check_public_access as source

TASKS = {"supplements": "Europe PMC supplement flag given an indexed full text",
         "text": "Europe PMC full-text flag",
         "link": "Crossref link marked for text mining"}


def journal(task):
    if task == "link":
        stat = document(transfer.HERE/"statistics.lock", audit.DEPOSIT)
        need(stat["primary"] == audit.STATISTICS)
        measured = document(transfer.TALLY, stat["measurement"])
        data, fit, rows, receipts, labels = transfer.released(measured["release"])
        cells = read(transfer.TABLE["cells"], measured["files"]["cells"])
        return data["support"], labels, fit.describe(), rows, receipts, cells
    stats = document(audit.LATER/"statistics.lock", audit.STATISTICS)
    measured, data, truth, rows, archive, _ = explain.costs.evidence(stats["measured"])
    current, seals, labels = source.study.evaluated(measured["release"])
    need(current == data and seals == archive and labels == truth)
    cells = read(audit.LATER/f"cells_{task}.csv", measured["tasks"][task]["files"]["cells"])
    return data["tasks"][task], truth[task], data["references"][task], rows, archive["records"][task], cells


def first(samples, labels, reference, rows, receipts, arm, generation, view, issue):
    """Use journal, block and step order. Check each entire path before consulting costs."""
    programs = explain.replay.programs(rows)
    for i, (sample, later, receipt) in enumerate(zip(samples, labels, receipts, strict=True)):
        known = sample["known"]
        book = explain.replay.reconstruct(reference, sample["x"], known, i, programs)
        raw = explain.pack(book)
        need(receipt["numerical"] == explain.sha(raw) and len(raw) == receipt["bytes"])
        need(i == receipt["index"] and receipt["rows"] == len(book["results"]) == 180)
        selected = [r for r in book["results"] if r["arm"] == arm and r["generation"] == generation]
        need([r["block"] for r in selected] == list(range(12)))
        for item in selected:
            result = explain.costs.track(item[view], known, later)
            for number, (choice, losses) in enumerate(result, 1):
                if issue in explain.costs.note(choice, losses)[0]:
                    return i, item["block"], number
    return None


def main(args=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", choices=TASKS)
    parser.add_argument("--journal", type=int, help="Journal position from the corresponding cells table.")
    parser.add_argument("--block", type=int, choices=range(12), help="Shared draft, numbered 0 to 11.")
    parser.add_argument("--arm", choices=("paired", "displaced", "withheld"), default="paired")
    parser.add_argument("--generation", type=int, choices=range(1, 6), default=5)
    parser.add_argument("--review", choices=("active", "common"), default="active",
                        help="Review the actual sequence or advise on the fixed menus.")
    parser.add_argument("--find", choices=explain.ERRORS,
                        help="Find the first error by journal, block and step. Omit the two position arguments.")
    parser.add_argument("--json", action="store_true", help="Include each signal, term and credit calculation.")
    opts = parser.parse_args(args)
    if opts.find and (opts.journal is not None or opts.block is not None):
        parser.error("--find chooses the positions. Omit --journal and --block.")
    if opts.journal is not None and opts.journal < 0:
        parser.error("--journal must be nonnegative")
    sys.addaudithook(source.restrict)
    samples, labels, ref, rows, receipts, table = journal(opts.task)
    i, b, step = opts.journal or 0, opts.block or 0, None
    if opts.find:
        found = first(samples, labels, ref, rows, receipts, opts.arm, opts.generation, opts.review, opts.find)
        if found is None:
            result = dict(task=opts.task, generation=opts.generation, arm=opts.arm,
                          review=opts.review, requested=opts.find, match=None)
            print(json.dumps(result, sort_keys=True) if opts.json else "No matching event for "+opts.find)
            return
        i, b, step = found
    if i >= len(samples):
        parser.error(f"--journal must be between 0 and {len(samples)-1} for {opts.task}")
    match = explain.selected(table, i, b, opts.arm, opts.generation)
    result = explain.trace(samples[i], labels[i], ref, rows, receipts[i], match, opts.review)
    if opts.find:
        need(opts.find in result["steps"][step-1]["after"]["mistakes"])
        result.update(requested=opts.find, match=step)
    if opts.json:
        print(json.dumps(dict(task=opts.task, **result), sort_keys=True, indent=2))
    else:
        print(TASKS[opts.task])
        if opts.find:
            print(f"First {opts.find} at step {step}")
        print(explain.render(result))


if __name__ == "__main__":
    main()
