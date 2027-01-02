"""Check the entire prediction grid with artificial data before any real evaluation."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import editions as e
from editions import need
import fictional
import forecast_ledger as seal
import observation_set as intake


def simulate(path):
    need(path.resolve() == path and path.parent.is_dir() and not path.exists())
    dates,roles,initial,episodes = fictional.new_cases()
    rows = fictional.rules()
    _,_,overlap = intake.dependency(dates,roles,episodes)
    need(overlap["target_changes_opened"] == 0 and len(episodes) == 230)
    proof = seal.create(path,episodes,rows)
    need(proof["counts"]["histories"] == 41400)
    need(seal.replay(path,episodes,rows,proof) == proof)
    return dict(synthetic=True,requests=0,observed=e.sha(e.pack(initial)),sample=overlap,
                projection=proof,reread=True)


if __name__ == "__main__":
    need(__debug__ and sys.argv[1:] in (["--record"],["--check"]))
    sys.addaudithook(e.offline)
    destination = e.HERE/"forecast_simulation.json"
    if sys.argv[1] == "--record":
        need(not destination.exists())
    with TemporaryDirectory(prefix="vf2-example-",dir=e.private()) as tmp:
        report = simulate(Path(tmp).resolve()/"example.jsonl")
    raw = e.pack(report)
    if sys.argv[1] == "--record":
        e.put(destination,raw)
    need(e.read(destination) == raw)
    print("simulated grid",report["projection"]["counts"],e.sha(raw))
