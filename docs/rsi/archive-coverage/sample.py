"""Calendar and acceptance gates for the archive cohort."""
from collections import Counter

from library import original, HERE, CATALOG, ENGINE
import pilot
from access import pack, sha

TRAIN = (2001,2003,2005)
REVIEW = (2002,2004,2006)
TEST = 2007
YEARS = tuple(sorted(TRAIN+REVIEW+(TEST,)))
SUPPORT, SCORE = 12,24
BASE = original("sample")
paired, exposure = BASE.paired, BASE.exposure


def pin():
    other = ("diagnosis.py","correction.py","independent.py","CORRECTION.md","DIAGNOSIS.md")
    public = {k:sha((CATALOG/k).read_bytes()) for k in other}
    return sha(pack(dict(acquisition=pilot.pin(), extra=public,
                         approval=sha((ENGINE/"approval_learning.py").read_bytes()),
                         entry=sha((HERE/"study.py").read_bytes()))))


def capacity(stages, checks):
    trains = [v for v in stages if v["year"] in TRAIN]
    stats = [exposure(v["rows"],v["year"]) for v in trains]
    rows = [r for v in trains for r in v["rows"]]
    movement = Counter((t>0,z>0) for _,t,z in pilot.evidence(rows))
    matrix = [[movement[i,j] for j in (False,True)] for i in (False,True)]
    gates = dict(samples=all(v["usable"] for v in checks), transitions=min(map(min,matrix))>=6,
                 displacement=2*sum(s["changed"] for s in stats)>=len(rows),
                 both_stages=all(5*sum(s[k] for s in stats)>=len(rows) for k in ("trial_flip","audit_flip")),
                 effective=all(s["totals_changed"] for s in stats))
    return dict(advance=all(gates.values()), checks=gates, training=stats, transitions=matrix)
