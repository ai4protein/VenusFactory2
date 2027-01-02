"""Verify complete pagination and attempt order without looking at any later outcomes."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path
import re
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import receipts
import screen
from source import AREA, periods, url, sha, read, encoded, require, check_directory


def time(value):
    t = datetime.fromisoformat(value)
    require(t.utcoffset() == timedelta(0))
    return t


def timeline(events):
    numbers = Counter()
    errors = []
    previous = None
    gaps = []
    for name, entry in events:
        start, end = (time(entry[k]) for k in ("started", "ended"))
        require(start <= end and (previous is None or previous <= start))
        if previous is not None:
            gap = (start-before)//timedelta(microseconds=1)
            require(gap >= 2_000_000, "request starts closer than specified")
            gaps.append(gap)
        before, previous = start, end
        label = entry["status"]
        require(label in ("ok", "network", "schema", "status"))
        numbers[label] += 1
        if label != "ok":
            problem = dict(file=name, status=label, started=entry["started"], ended=entry["ended"])
            if label == "status":
                require(type(entry["http"]) is int)
                problem["http"] = entry["http"]
            else:
                require(re.fullmatch("[A-Za-z_]{1,60}", entry["reason"]))
                problem["reason"] = entry["reason"]
            errors.append(problem)
    require(gaps)
    return dict(count=len(events), statuses=dict(numbers), incomplete=errors,
                first=events[0][1]["started"], last=events[-1][1]["ended"], minimum_us=min(gaps))


def audit(folder):
    check_directory(folder)
    whole = read(folder/"complete.json")
    require(whole == receipts.collect(folder, screen.SAMPLING))
    source = {k: sha((AREA/k).read_bytes()) for k in ("SAMPLING.md", "receipts.py", "source.py")}
    observed = defaultdict(list)
    for file in sorted(folder.iterdir()):
        if "-try" in file.name:
            require(re.fullmatch("part-[0-9]{2}-[0-9]{4}-try[0-9]{2,3}[.]json", file.name))
            observed[file.name.split("-try")[0]].append(file)
    logs, index = [], []
    for i, (span, table) in enumerate(zip(periods(), whole["periods"], strict=True)):
        require(list(span) == table["span"])
        cursor, attempts = 0, 0
        for filename, sig in table["pages"]:
            stem = f"part-{i:02d}-{cursor:04d}"
            require(filename == stem+".json")
            packet = read(folder/filename, sig)
            successful = 0
            tries = observed.pop(stem)
            for j, file in enumerate(tries, 1):
                require(file.name == f"{stem}-try{j:02d}.json")
                data = read(file)
                require(data["code"] == source and data["endpoint"] == url(span, cursor))
                if data["status"] == "ok":
                    require(j == len(tries) and file.name == packet["receipt"])
                    require(sha(encoded(data)) == packet["pin"] and data["columns"] == sha(encoded(packet["page"])))
                    require(re.fullmatch("[0-9a-f]{64}", data["digest"]))
                    successful += 1
                attempts += 1
                logs.append((file.name, data))
            require(successful == 1)
            cursor += packet["page"]["n"]
        require(cursor == table["count"])
        index.append(dict(span=span, versions=cursor, pages=len(table["pages"]), attempts=attempts))
    require(not observed and len(index) == 44)
    progress = timeline(logs)
    require(progress["statuses"]["ok"] == sum(row["pages"] for row in index))
    return dict(groups=index, versions=sum(row["versions"] for row in index), timing=progress,
                manifest=sha(encoded(whole)), receipts=sha(encoded(logs)), source=source)


if __name__ == "__main__":
    require(len(sys.argv) == 3 and sys.argv[1] in ("--record", "--check"))
    directory = Path(sys.argv[2])
    check_directory(directory)
    result = audit(directory/"pages")
    file = directory/"collection.json"
    if sys.argv[1] == "--record":
        receipts.put(file, result)
    require(encoded(read(file)) == encoded(result))
    print("validated", sha(encoded(result)))
