"""Commit the field rules and recover the disjoint sample from the sealed index."""
import sys

from archive_client import HERE, document, home, need, pack, put, read, sha
import fetch_metadata as source
import prior_pool as history
import screen_records as screen
import split_journals as groups
import audit_journals as replay
import metadata_fields as fields

PAST = "117140ac06a8e11215179173954e5b3018f7f6b87118e7f1540266029440a572"
ORIGINAL = "02ea166ef5af4431d135748fdb486c7c65942e2b1f05c62cb9321f4f1b9424f5"
LOCK = HERE / "sampling_keywords.lock"
ADDITIONS = ("KEYWORDS.md", "test_keyword_entries.py", "matrix_review.py")
TABLE = HERE / "sampling.json"
FILES = ("PAIRING.md", "split_journals.py", "audit_journals.py", "test_split_journals.py",
         "text_fields.py", "test_text_fields.py", "screen_records.py", "test_screen_records.py",
         "metadata_fields.py", "test_metadata_fields.py", "FIELDS.md", "study_sample.py", "test_study_sample.py")


def old():
    return history.old(PAST)


def specification(key):
    prior = document(history.TABLE, PAST)
    need(read(history.LOCK, prior["plan"]) == history.plan())
    info = document(source.STATUS, key)
    need(info["eligible"] is True)
    opening = document(source.LOCK, info["plan"])
    sample = source.frame(opening["enumeration"])
    need(read(source.LOCK) == source.spec(opening["enumeration"], sample))
    need(info["located"] + info["missing"] == info["requested"] == len(sample))
    original = document(HERE / "sampling.lock", ORIGINAL)
    need(original["previous"] == PAST and original["complete"] == key)
    need(original["removal_order"] == list(screen.STEPS))
    files = {f: sha(read(HERE / f)) for f in FILES}
    need(files.keys() == original["sources"].keys())
    changed = {name for name in files if files[name] != original["sources"][name]}
    need(changed == {"metadata_fields.py", "study_sample.py"})
    additions = {name: sha(read(HERE / name)) for name in ADDITIONS}
    return pack(dict(previous=PAST, complete=key, sources=files, additions=additions,
                     removal_order=screen.STEPS, original=ORIGINAL))


def assemble(rows, previous, aliases, received):
    checked = screen.classify(rows, previous, aliases)
    counts = screen.summary(checked, received)
    roster, status = groups.allocate(checked, previous)
    need(counts["total"]["first"]["eligible"] == status["pairing"]["eligible"])
    need(len(roster) == sum(row["pairs"] for row in status["roles"].values()))
    private = dict(records=checked, roster=roster)
    replay.validate(private, previous, status)
    return private, dict(flow=counts, sample=status)


def assess(key):
    completed = document(LOCK, key)["complete"]
    need(read(LOCK) == specification(completed))
    inventory = old()
    stage, reader = history.previous.prior.screen_index.setup()
    rows = [fields.describe(item, k, d, reader) for k, d, item in source.verified(completed)]
    summary = document(source.STATUS, completed)
    need(len(rows) == summary["located"])
    print("read metadata", len(rows), flush=True)
    aliases, counts = history.previous.prior.historical.history(rows, stage, reader)
    print("historical inventory checked", flush=True)
    private, result = assemble(rows, inventory, aliases, summary["received"])
    payload = pack(private)
    return payload, dict(plan=key, history=counts, private=sha(payload), **result)


def run(args):
    need(len(args) == 2 and args[0] in ("--plan", "--record", "--check"))
    name = home() / "allocation.json"
    if args[0] != "--check":
        need(not TABLE.exists() and not name.exists())
    if args[0] == "--plan":
        print("sample lock", put(LOCK, specification(args[1])))
        return
    create = args[0] == "--record"
    payload, report = assess(args[1])
    put(name, payload, create)
    print("assessment", report["sample"], flush=True)
    print("first exclusions", report["flow"]["total"]["first"])
    print("sampling", put(TABLE, pack(report), create))


if __name__ == "__main__":
    run(sys.argv[1:])
