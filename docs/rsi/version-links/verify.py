"""Rebuild the public numerical study and compare against the published bytes."""
import subprocess
import sys

from reader import BASE, digest, require

COMMANDS = (
    ("check_calibration.py",),
    ("credit.py",),
    ("check_credit.py","credit.json"),
    ("support.py",),
    ("check_revision.py","revisions.json"),
    ("outcomes.py",),
    ("transfer.py",),
    ("replacement.py",),
    ("bootstrap.py",),
    ("attribution.py",),
    ("exchange.py",),
)
REQUIRED = ("credit","calibration","revision_lock","revisions","revision_results",
            "transfer_design","transfer_offers","transfer_results","replacement",
            "bootstrap","attribution","exchange","library")


def files():
    result = {}
    for key in REQUIRED:
        f = BASE/(key+".json")
        require(f.is_file() and not f.is_symlink(),"missing numerical file")
        result[key] = digest(f.read_bytes().replace(b"\r\n",b"\n"))
    return result


def main():
    before = files()
    for step in COMMANDS:
        require((BASE/step[0]).is_file() and not (BASE/step[0]).is_symlink(),"missing verifier")
        command = [sys.executable,"-B","-S",*step]
        subprocess.run(command,cwd=BASE,check=True,stdout=subprocess.DEVNULL)
        print("Verified",*step,flush=True)
    require(files()==before,"changed numerical file")
    subprocess.run([sys.executable,"-B","-S","-m","unittest","discover"],cwd=BASE,check=True)
    print("Numerical replay complete")


if __name__=="__main__":
    main()
