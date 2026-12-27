"""Run chronological development with separate verifier and scorer processes."""
from pathlib import Path
import subprocess
import sys
from datetime import datetime,timezone

import trajectory as tr
import writing as w
from tally import ROOT, wire, digest, need, protect


def check(vault,g):
    done = vault/f"verified-{g}.json"
    stamp = tr.read(vault/f"closed-{g}.json")
    need(tr.read(done)==wire(dict(stamp=digest(stamp))),"acceptance drift")
    return digest(stamp)


def workers(vault,g):
    # The verifier sees the sealed files. The scoring worker takes only the
    # projected current split, without importing data from the writer process.
    for worker in ("release.py","evaluation.py"):
        cmd = [sys.executable,"-B","-W","error","-u",str(ROOT/worker),str(vault),str(g)]
        subprocess.run(cmd,check=True,cwd=ROOT)


def run(vault,end,live):
    need(vault.is_dir() and not vault.is_symlink() and 1<=end<=5,"run scope")
    for g in range(1,end+1):
        receipt = vault/f"verified-{g}.json"
        if live and receipt.is_file():
            check(vault,g)
            continue
        if g>1:
            check(vault,g-1)
        _,_,stamp,calls = tr.advance(vault,g-1,next_live=live)
        print("Program set",g,stamp["calls"],calls["usage"]["total_tokens"],flush=True)
        if live:
            workers(vault,g)
        else:
            need(receipt.is_file(),"no prior run")
        # Repeat from original protected bytes, including baseline selection.
        workers(vault,g)
        tr.advance(vault,g)
        result = dict(stamp=digest(tr.read(vault/f"closed-{g}.json")))
        if live:
            protect(receipt,wire(result))
        print("Verified",g,check(vault,g),flush=True)
    tr.advance(vault,end)


if __name__=="__main__":
    need(len(sys.argv)==4 and sys.argv[1] in ("--run","--replay") and
         sys.argv[3] in ("1","2","3","4","5"),"arguments")
    vault = Path(sys.argv[2])
    try:
        run(vault,int(sys.argv[3]),sys.argv[1]=="--run")
    except Exception as exc:
        if vault.is_dir() and not vault.is_symlink():
            with (vault/"interruptions.jsonl").open("ab") as f:
                f.write(wire(dict(utc=datetime.now(timezone.utc).isoformat(),kind=type(exc).__name__,
                                  mode=sys.argv[1],through=sys.argv[3])))
        raise
