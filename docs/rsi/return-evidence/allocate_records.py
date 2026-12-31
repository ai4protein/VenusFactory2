"""Run the frozen allocator in a fresh process with both screen readers identified."""
from pathlib import Path
import sys
from archive_client import HERE, document, need, read, sha, pack, put
import study_sample as sample

PIN = "60027d00d8fe73d964904989518efe7327517c5e40eb6a0470912bfa9cf50e18"
OLDER = "8016920e48508946a9ac44d5aa03ee8680d1fad34f5cd112370c53b4d3e44398"


def separate():
    """Retain references to both modules. Require each reader to verify its own snapshot."""
    current = sample.screen
    state = document(sample.LOCK, PIN)
    need(Path(current.__file__).resolve() == HERE / "screen_records.py")
    read(HERE / "screen_records.py", state["sources"]["screen_records.py"])
    need(current.CHECKS is sample.fields.CHECKS)
    need(sys.modules.get("screen_records") is current and "identity_scan" not in sys.modules)
    # The new reader is already bound to sample.screen. Free only its short
    # import name so that the historical package can load its own reader.
    del sys.modules["screen_records"]
    stage, _ = sample.history.previous.prior.screen_index.setup()
    scan = stage.scan
    old = scan.previous_screen
    need(old is sys.modules.get("screen_records") and old is not current)
    need(Path(old.__file__).resolve() == scan.PREVIOUS / "screen_records.py")
    read(scan.PREVIOUS / "screen_records.py", OLDER)
    need(scan.read(scan.PLAN) == scan.pack(scan.method()) and scan.sha(scan.read(scan.PLAN)) == stage.corpus.SWEEP)
    need(current is sample.screen and current.CHECKS is sample.fields.CHECKS)
    return stage


LOCK = HERE / "imports.lock"


def contract():
    # Run only in a dedicated process. The historical reader also enforces
    # its original restrictions on article and assessment access.
    stage = separate()
    sources = {k: sha(read(HERE / k)) for k in ("IMPORTS.md", "allocate_records.py")}
    return pack(dict(sampling=PIN, historical=stage.corpus.SWEEP, previous_screen=OLDER,
                     current_screen=sha(read(HERE / "screen_records.py")), sources=sources))


def run(args):
    need(len(args) == 2 and args[0] in ("--plan", "--record", "--check", "--confirm"))
    operation, value = args
    if operation != "--check" and operation != "--confirm":
        need(not sample.TABLE.exists() and not (sample.home() / "allocation.json").exists())
    body = contract()
    if operation == "--plan":
        need(value == PIN)
        print("inventory plan", put(LOCK, body))
        return
    need(read(LOCK, value) == body)
    print("verified both readers", PIN, value, flush=True)
    if operation != "--confirm":
        sample.run([operation, PIN])


if __name__ == "__main__":
    run(sys.argv[1:])
