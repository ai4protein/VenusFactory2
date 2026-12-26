"""Plot the locked attribution estimates and the recorded one-step alternatives."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

BASE = Path(__file__).resolve().parents[2] / "docs/rsi/attribution-study"
NAMES = dict(truth="Linked outcomes", sham="Shuffled outcomes", state="Current rule", empirical="Empirical")
COLORS = dict(truth="#00796D", sham="#C56623", state="#485E7B", empirical="#9461A1")
INK = "#192F43"


def draw(destination):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import MaxNLocator
    from matplotlib.lines import Line2D
    matplotlib.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8, "text.color": INK,
                                "axes.labelcolor": INK, "axes.edgecolor": "#8495A1", "axes.linewidth": .7,
                                "axes.spines.top": False, "axes.spines.right": False, "xtick.color": INK,
                                "ytick.color": INK, "xtick.major.size": 3, "ytick.major.size": 3, "pdf.fonttype": 42})
    main, upgrades, secondary = [json.loads((BASE/k).read_bytes()) for k in
                                 ("results.json", "upgrades.json", "sensitivity.json")]
    fig = plt.figure(figsize=(8.35, 7.55))
    fig.text(.078, .95, "Does matching feedback to proposals improve later decisions?",
             fontsize=13.5, weight="bold")
    fig.text(.078, .913, f'{main["panel"]["clusters"]} held-out triples of question families   ·   '
             f'{main["panel"]["proposals"]} ranking changes   ·   Six paired paths', color="#435564", fontsize=9)
    left, right, w, h = .092, .578, .34, .243
    a, b, c, d = [fig.add_axes([x, y, w, h]) for y in [.585, .185] for x in [left, right]]
    for ax, letter, title in zip((a, b, c, d), "abcd",
                                 ("Regret after each update", "Feedback comparisons at G4",
                                  "Value of proposed rule changes", "Outcomes of upgrade decisions")):
        ax.text(-.13, 1.125, letter, transform=ax.transAxes, weight="bold", fontsize=12)
        ax.text(0, 1.125, title, transform=ax.transAxes, weight="bold", fontsize=9.7)
        ax.set_axisbelow(True)
    for ax in (a, c):
        ax.yaxis.set_major_locator(MaxNLocator(5, min_n_ticks=3))
        ax.grid(axis="y", lw=.55, color="#DFE5E9")

    for (arm, label), marker, style in zip(NAMES.items(), "os^D", ("-", "--", ":", "-.")):
        a.plot(range(5), [v["regret_pp"] for v in main["arms"][arm]],
               label=label, color=COLORS[arm], ms=4.5, marker=marker, mfc="white",
               markeredgewidth=1.1, lw=1.6, ls=style, zorder=5 if arm == "truth" else 3)
    a.set_xticks(range(5), [f"G{i}" for i in range(5)])
    a.set_ylabel("Mean regret (percentage points)")
    a.legend(loc="upper center", bbox_to_anchor=(.5, -.13), ncol=2, columnspacing=1.1,
             frameon=False, handlelength=2.1, fontsize=7.2)
    b.spines[["left", "right", "top"]].set_visible(False)
    b.axvline(0, color="#82909C", lw=.9, ls="--")
    for i, (key, label) in enumerate([("sham", "Shuffled outcomes"), ("state", "Current rule"),
                                       ("empirical", "Empirical"), ("initial", "Initial rule")]):
        contrast = main["contrasts"][key]
        sensitivity = secondary["purged_results"]["contrasts"][key]["pp"]
        lo, hi = contrast["adjusted"]
        b.plot([lo, hi], [i, i], color=COLORS["truth"], lw=1.3)
        b.plot(contrast["pp"], i, "o", ms=4.8, color=COLORS["truth"])
        b.plot(sensitivity, i+.13, "D", ms=4, color=INK, mfc="white")
        b.text(0, i-.2, label, va="bottom", transform=b.get_yaxis_transform())
        b.text(1., i-.2, f'{contrast["pp"]:+.3f}', va="bottom", ha="right",
               transform=b.get_yaxis_transform(), weight="bold")
    b.set_yticks([])
    b.set_ylim(3.52, -.74)
    b.xaxis.set_major_locator(MaxNLocator(5))
    b.set_xlabel("Regret reduction with linked outcomes (pp)")
    b.legend(handles=[Line2D([], [], marker="D", color=INK, markersize=4, mfc="white", ls="",
                             label="After removing overlapping articles")],
             frameon=False, loc="upper center", bbox_to_anchor=(.5, -.215), fontsize=7.2)

    rows = upgrades["arms"]["truth"]["stages"]
    c.axhline(0, lw=.85, color="#9AA9B5")
    for j, (metric, label, color) in enumerate([("proposed_pp", "All proposals", "#9AA9B5"),
                                               ("admitted_pp", "As retained", COLORS["truth"])]):
        c.bar([k + (j-.5)*.35 for k in range(4)], [r[metric] for r in rows],
              width=.31, label=label, color=color)
    c.set_ylabel("Gain over the parent (pp)")
    c.set_xticks(range(4), [f"G{i}" for i in range(1, 5)])
    c.legend(loc="upper center", bbox_to_anchor=(.5, -.13), ncol=2, columnspacing=1.2,
             frameon=False, handlelength=1.3, fontsize=7.4)

    d.axis("off")
    d.text(0, 1., "Rule decisions in the linked arm", transform=d.transAxes, fontsize=8,
           color="#4F6170", va="top")
    keys = ["beneficial_accept", "false_accept", "false_reject", "false_rollback", "other"]
    labels = ["Useful acceptance", "Harmful acceptance", "Missed by rejection", "Missed by rollback", "Tie or failed slot"]
    for j in range(4):
        d.text(.565+.124*j, .827, f"G{j+1}", size=7.8, ha="center", transform=d.transAxes)
    for i, (k, label) in enumerate(zip(keys, labels)):
        y = .704-.158*i
        d.text(0, y, label, fontsize=7.7, transform=d.transAxes, va="center")
        for j, r in enumerate(rows):
            value = r["outcomes"].get(k, 0)
            if k == "other":
                value = sum(v for key, v in r["outcomes"].items() if key not in keys and not key.startswith("correct"))
            color = COLORS["truth"] if i == 0 else "#6A7984" if i == 4 else "#CE763E"
            x = .565+.124*j
            d.add_patch(plt.Rectangle((x-.057, y-.071), .114, .142, transform=d.transAxes,
                                      fc=color, ec="none", alpha=.055+.128*value))
            d.text(x, y, str(value), size=8.3, color=INK if value < 5 else "white", weight="bold",
                   transform=d.transAxes, va="center", ha="center")
    fig.text(.078, .065, "Intervals adjust for six comparisons. Positive values in b favour linked feedback. "
             "Each triple contributes one outcome family.", fontsize=7.4)
    fig.text(.078, .044, "Panels c and d use one-step alternatives along the recorded path. Correct refusals are omitted from d. "
             "One pp is one percentage point.", fontsize=7.4)
    destination.mkdir(exist_ok=True, parents=True)
    for ext in ("pdf", "png"):
        fig.savefig(destination/("attribution."+ext), dpi=260, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    draw(parser.parse_args().output)
