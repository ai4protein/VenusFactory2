"""Post-check description of the failed training screen. No new menus, votes or calls."""
from collections import Counter
import sys

from literature_http import HERE, document, home, need, pack, put, read, sha
import prepare_training as pt
from decision_trace import Episode, p
from teaching import Scores, fit_articles, offers, common, lessons
from casebooks import first_wave
import read_casebooks as audit

CAP = "d678bcef825e3d4ac0f1d38a3e2c3cf365eb5908b060657c4eb4fe5eb408feee"
EXPECTED = "0c0343c0aba7bdfed57c97ad6f193572ebb169322825c7a87cc8502b4a6dacbf"
FILE = HERE / "return_counts.json"


def conditions(row, hits):
    """Count rejected, blocked and chosen returns on one existing factual menu."""
    path = ["turn"]
    if row.ranks[2] is None:
        need(row.install_score[2] is None and row.action != 2)
        return path + ["no_return"]
    path.append("eligible")
    keep, new, back = row.ranks
    classification = ("loss" if hits[back] < hits[keep] else "gain" if hits[back] > hits[keep] else "tie")
    path.append(classification)
    value = row.install_score[2]
    if value > 0:
        path.append("positive")
        state = "chosen" if row.action == 2 else "higher_install" if row.install_score[1] > value else "equal_install"
        need(row.action == 2 or (row.action == 1 and row.install_score[1] >= value))
    else:
        need(row.action != 2)
        state = "zero" if value == 0 else "negative"
    decision = ("chosen" if row.action == 2 else "declined")
    path.extend([state, state + "_" + classification])
    if decision == "declined":
        path.append("declined")
    direct = row.observation.now[2] - row.observation.now[0]
    sign = "higher" if direct > 0 else "lower" if direct < 0 else "equal"
    path.extend(["immediate_" + sign, decision + "_immediate_" + sign])
    return path


def describe(scores, programs):
    counts = Counter()
    pairs = [set() for _ in scores.wave]
    by_round = [Counter() for _ in range(5)]
    by_block = []
    for b in range(12):
        menu = offers(programs, b)
        block = Counter()
        for idx in range(24):
            sheets, hits = scores.one(menu, idx)
            steps = Episode(menu, sheets).run("fixed", p.INITIAL, details=True)[1]
            for s in steps:
                flags = conditions(s, hits)
                counts.update(flags)
                block.update(flags)
                pairs[idx].update(flags)
                by_round[s.turn - 1].update(flags)
        by_block.append(block)
    need(counts["turn"] == counts["eligible"] + counts["no_return"] == 1440)
    need(counts["eligible"] == counts["negative"] + counts["zero"] + counts["positive"])
    need(counts["positive"] == counts["chosen"] + counts["higher_install"] + counts["equal_install"])
    need(counts["chosen"] == counts["chosen_loss"] + counts["chosen_tie"] + counts["chosen_gain"])
    need(counts["eligible"] == counts["chosen"] + counts["declined"])
    labels = ("no_return", "eligible", "gain", "tie", "loss", "positive", "negative", "zero",
              "chosen", "declined", "higher_install", "equal_install", "chosen_loss", "chosen_gain", "chosen_tie")
    totals = {}
    for key in labels:
        units = [j for j in range(24) if key in pairs[j]]
        totals[key] = [counts[key], len(units), len({scores.wave[j][0] for j in units})]
    return dict(counts=counts, units=totals, rounds=by_round, orders=by_block)


def run(mode):
    need(mode in ("--record", "--check"))
    record = document(pt.CAPACITY, CAP)
    need(record["eligible"] is False and record["unmet"] == ["harmful_return"])
    need(record["seal"] == EXPECTED)
    need(all(not (HERE / name).exists() for name in ("selectors.lock", "comparisons.json", "editing.lock",
         "messages_one.lock", "messages_two.lock", "support.lock", "target.lock")))
    for name in ("messages_one.json", "messages_two.json", "observations.json", "endpoints.json"):
        need(not (home() / name).exists())
    x, y, groups = pt.matrices(document(pt.LABELS, EXPECTED)["plan"])
    study = lessons(groups, x, y)
    scores = Scores(fit_articles(study["fit"]), study["first"])
    programs = common([p.Polynomial.parse("rank", k) for k in record["controls"]["formulas"]])
    _, history = first_wave(programs, scores)
    need(pack(history) == pack(record["teaching"]))
    mirrored = audit.verify_first(audit.History(x, y), record["controls"], groups, history)
    report = describe(scores, programs)
    for key, role in (("loss", "worse_return"), ("gain", "better_return"), ("chosen_loss", "harmful_return")):
        need(report["units"][key][1:] == history["opportunities"][role])
    direct = [(msg[0], msg[-1][-4]) for bank in mirrored for (_, t, opt), msg, regret in bank if opt == 2]
    need(len(direct) == report["counts"]["eligible"])
    for tag, sign in (("loss", -1000), ("tie", 0), ("gain", 1000)):
        need(sum(label == sign for decision, label in direct) == report["counts"][tag])
        need(direct.count((2, sign)) == report["counts"]["chosen_" + tag])
    result = dict(training=CAP, source=sha(read(HERE / "return_counts.py")), calls=0, **report)
    print("training turns", report["counts"])
    print("units", report["units"])
    print("return counts", put(FILE, pack(result), mode == "--record"))


if __name__ == "__main__":
    need(len(sys.argv) == 2)
    run(sys.argv[1])
