"""The earlier fitting period has no data in common with the prior pilot years."""
from library import CATALOG, HERE, original
from access import sha, pack

YEARS = (1998,1999,2000)
FILES = ("pilot.py","acquire.py","allocation.py","PROTOCOL.md","library.py","sample.py","volume.py")
BASE = original("pilot")
errors, support, evidence = BASE.errors, BASE.support, BASE.evidence


def pin():
    streams = {name:sha((HERE/name).read_bytes()) for name in FILES}
    for name in ("access.py","intake.py","pilot.py","sample.py","DESIGN.md","PILOT.md","RECOVERY.md"):
        streams["catalog/"+name] = sha((CATALOG/name).read_bytes())
    return sha(pack(streams))
