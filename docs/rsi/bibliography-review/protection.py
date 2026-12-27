"""Verify one pair of projections in memory before independent scoring."""
from datetime import datetime, timedelta
from hashlib import sha256
import json
import re

from direction import address, valid
from review_index import DEVELOPMENT
from tally import digest, need, wire


# Pin the measurement protocol without importing the collection pipeline.
PLAN = "51a0a5593a0633af9a43f6a4c46349d1d1a2b7472f06b5fdabd9219babb9fe14"
RECEIPT = set("plan request year count attempt utc response size status shown protected "
              "missing duplicates self_links".split())


def fingerprint(value):
    return type(value) is str and re.fullmatch("[0-9a-f]{64}", value) is not None


def unpack(blob):
    try:
        obj = json.loads(blob)
        need(wire(obj) == blob, "noncanonical projection")
    except (ValueError, RecursionError):
        # Keep decoder details, including offending bytes, out of public reports.
        raise ValueError("invalid projection encoding") from None
    return obj


def check_receipt(r, ids, shown, sealed):
    need(type(r) is dict and set(r) == RECEIPT, "success receipt")
    need(type(ids) is list and all(map(valid, ids)), "request identifiers")
    need(r["plan"] == PLAN and r["request"] == digest(address(ids).encode("ascii")),
         "measurement or request")
    need(all(type(r[k]) is int for k in ("year", "count", "status", "attempt", "missing",
                                         "duplicates", "self_links", "size")), "receipt types")
    need(r["year"] in DEVELOPMENT and r["count"] == len(ids) and r["status"] == 200
         and 1 <= r["attempt"] <= 4 and 0 <= r["missing"] < len(ids), "batch status")
    # Raw response bytes and removed links cannot be recovered from projections.
    need(fingerprint(r["response"]) and 0 < r["size"] <= 16777216
         and 0 <= r["duplicates"] <= r["size"]
         and 0 <= r["self_links"] <= len(ids)-r["missing"], "response metadata")
    need(type(r["utc"]) is str, "time")
    try:
        stamp = datetime.fromisoformat(r["utc"])
    except ValueError:
        raise ValueError("receipt time") from None
    need(stamp.utcoffset() == timedelta(0) and stamp.isoformat() == r["utc"], "receipt time")
    need(type(shown) is bytes and type(sealed) is bytes and digest(shown) == r["shown"]
         and digest(sealed) == r["protected"], "projection commitment")


def check_identity(row, number, year):
    need(type(row) is dict and valid(row.get("number")) and row["number"] == number,
         "batch order")
    fields = {"number", "status", "seeds"}
    status = row.get("status")
    if status == "absent":
        need(set(row) == fields, "absent fields")
        return
    need(set(row) == fields | {"year", "title", "doi"}, "identity fields")
    y = row["year"]
    need(y is None or type(y) is int, "publication year")
    need(all(row[k] is None or fingerprint(row[k]) for k in ("title", "doi")),
         "identity fingerprint")
    if y is None:
        need(status == "unknown_year", "year status")
    elif y != year:
        need(status == "different_year", "year mismatch")
    elif row["title"] is None:
        need(status == "missing_title", "title status")
    else:
        need(status in ("unknown_links", "covered"), "link status")


def check_split(number, seeds, held, mask, batch):
    excluded, probes = mask
    for items in (seeds, held):
        need(type(items) is list and all(map(valid, items)) and items == sorted(set(items)),
             "reference sequence")
    need(set(seeds).isdisjoint(held), "reference overlap")
    all_items = seeds + held
    need(all(i not in batch and i not in excluded and digest(str(i).encode("ascii")) not in probes
             for i in all_items), "excluded reference")

    def priority(item):
        raw = f"seed-split-v1/{number}/{item}".encode("ascii")
        return sha256(raw).digest(), item

    ranked = sorted(all_items, key=priority)
    half = len(ranked)//2
    need(seeds == sorted(ranked[:half]) and held == sorted(ranked[half:]), "seed split")


def verify(visible_blob, sealed_blob, receipt, ids, mask, seen_nonces):
    """Return frozen targets, or None for exclusions. Commit the nonce only on success.

    The caller supplies the locked annual ID order, checks its year against the
    receipt and maintains a single nonce set over all batches.
    """
    check_receipt(receipt, ids, visible_blob, sealed_blob)
    need(type(mask) is tuple and len(mask) == 2 and type(seen_nonces) is set
         and all(type(s) in (set, frozenset) and s is not seen_nonces for s in mask)
         and all(map(valid, mask[0])) and all(map(fingerprint, mask[1])), "exclusion mask")
    rows, sealed = unpack(visible_blob), unpack(sealed_blob)
    need(type(sealed) is dict and set(sealed) == {"nonce", "hold"}, "sealed fields")
    nonce, targets = sealed["nonce"], sealed["hold"]
    need(fingerprint(nonce) and nonce not in seen_nonces, "batch nonce")
    need(type(rows) is list and type(targets) is list and len(rows) == len(ids) == len(targets),
         "batch cardinality")
    batch = set(ids)
    answer = {}
    missing = 0
    for number, row, held in zip(ids, rows, targets, strict=True):
        check_identity(row, number, receipt["year"])
        seeds = row["seeds"]
        if row["status"] == "covered":
            check_split(number, seeds, held, mask, batch)
            answer[number] = frozenset(held)
        else:
            need(seeds is None and held is None, "excluded record")
            answer[number] = None
            missing += int(row["status"] == "absent")
    need(missing == receipt["missing"], "missing count")
    seen_nonces.add(nonce)
    return answer
