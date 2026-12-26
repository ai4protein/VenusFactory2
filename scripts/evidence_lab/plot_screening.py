"""Plot the screening study from locked summary statistics. Matplotlib is optional."""
import argparse
import json
from pathlib import Path


def plot(base, destination):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import MaxNLocator

    data = json.loads((base / "results.json").read_bytes())
    colors = {"feedback": "#006F72", "masked": "#C45628", "fixed": "#4F5A8D"}
    names = {"feedback": "History + rule update", "masked": "History masked", "fixed": "Fixed rule"}
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8.5, "axes.spines.top": False,
                         "axes.spines.right": False, "pdf.fonttype": 42, "axes.edgecolor": "#7A858B",
                         "axes.labelcolor": "#263342", "text.color": "#182739", "xtick.color": "#495661",
                         "ytick.color": "#495661"})
    fig, axes = plt.subplots(2, 2, figsize=(9.0, 6.6))
    fig.subplots_adjust(top=.825, bottom=.105, left=.08, right=.97, hspace=.63, wspace=.33)
    fig.text(.055,.95,"Does a better search also improve the next decision?", weight="bold", fontsize=14.4)
    fig.text(.055,.912,f'{data["n"]} held-out reviews in {len(data["families"])} families   /   '
             'Six paired paths   /   20% screening budget', color="#465666", fontsize=9)
    for ax, (letter, title, metric, unit) in zip(axes[0], (
            ("a", "Retained ranking", "active", "Mean recall (%)"),
            ("b", "Decision rule on common proposals", "regret", "Mean regret (pp)"))):
        ax.set_title(f"{letter}    {title}", loc="left", fontsize=10.5, weight="bold", pad=10)
        for (arm, color), marker, offset in zip(colors.items(), ("o", "s", "^"), (-.05, 0, .05)):
            points = data["trajectories"][metric][arm]
            ax.plot([i+offset for i in range(5)], [p["pp"] for p in points],
                    color=color, lw=1.55, marker=marker, ms=4.5, mfc="white", mew=1.4, label=names[arm])
        if metric == "active":
            ref = data["reference"][data["selected"]]["recall"]*100
            ax.axhline(ref, ls="--", color="#72808B", lw=1.0, label="Development choice")
        ax.set_xticks(range(5), [f"G{i}" for i in range(5)])
        ax.set_ylabel(unit)
        ax.yaxis.set_major_locator(MaxNLocator(5))
        ax.grid(axis="y", color="#E7EBEE", linewidth=.7)
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=4, bbox_to_anchor=(.52, .519),
               frameon=False, fontsize=8.2, handlelength=2.35)
    for ax, letter, metric, title in ((axes[1, 0], "c", "active", "G4 recall difference"),
                                      (axes[1, 1], "d", "regret", "G4 reduction in regret")):
        ax.set_title(f"{letter}    {title}", loc="left", fontsize=10.5, weight="bold", pad=10)
        labels = [("G0","G0"), ("masked","History masked")]
        if metric == "active":
            labels.extend([("fixed","Fixed rule"), ("reference","Development choice")])
        ax.axvline(0, color="#798692", lw=1.0, ls="--")
        for i, (key, label) in enumerate(labels):
            row = data["contrasts"][metric+"_vs_"+key]
            lo, hi = row["simultaneous"]
            ax.plot([lo, hi], [i, i], lw=1.35, color=colors["feedback"])
            ax.plot(row["pp"], i, "o", color=colors["feedback"], ms=5)
            ax.text(.0, i-.21, label, transform=ax.get_yaxis_transform(), va="bottom", fontsize=8)
            ax.text(1., i-.21, f'{row["pp"]:+.3f}', transform=ax.get_yaxis_transform(),
                    ha="right", va="bottom", weight="bold", fontsize=8)
        ax.set_ylim(len(labels)-.47, -.65)
        ax.set_yticks([])
        ax.spines["left"].set_visible(False)
        ax.xaxis.set_major_locator(MaxNLocator(5))
        ax.set_xlabel("Difference (percentage points)")
    fig.text(.055,.014,"Intervals adjust for six contrasts using family and chain jackknives. "
             "Positive differences favour the history arm.", fontsize=8, color="#465666")
    destination.mkdir(parents=True, exist_ok=True)
    for ext in ("png", "pdf"):
        fig.savefig(destination / ("screening." + ext), dpi=220, facecolor="white")
    plt.close(fig)


def transfer(base, destination):
    """Plot paired changes against the incumbent, independent of admission."""
    import matplotlib.pyplot as plt
    rows = [x for x in json.loads((base / "diagnostic.json").read_bytes())
            if x["arm"] == "feedback" and x["generation"] == 3 and "unseen" in x]
    rows.sort(key=lambda x: x["chain"])
    if len(rows) != 6:
        raise ValueError("The six recorded comparisons are required")
    fig, ax = plt.subplots(figsize=(8.6, 4.3))
    fig.subplots_adjust(left=.215, right=.965, bottom=.21, top=.745)
    fig.text(.04, .91, "Five of six changes declined in G3 helped on held-out reviews",
             fontsize=13.8, weight="bold")
    fig.text(.04, .844, "Each line compares the same proposed ranking with its parent on two sets of review families.",
             fontsize=9.5, color="#414D5B")
    ax.axvline(0, color="#60717C", lw=1., ls=(0, (3, 3)))
    for i, row in enumerate(rows):
        a, b = row["future"]*100, row["unseen"]*100
        ax.plot([a,b], [i,i], color="#9BAFBB", lw=2.3, zorder=1)
        for key, value, color, marker in (("Development feedback (2 families)", a, "#AA4924", "o"),
                                          ("Held-out sample (25 families)", b, "#00666D", "s")):
            ax.scatter(value, i, color=color, s=39, zorder=2, label=key if not i else None)
            ax.annotate(f"{value:+.2f}" if value != 0 else "0.00", (value, i),
                        xytext=(-8 if value < (a+b)/2 else 8, 0), textcoords="offset points",
                        ha="right" if value < (a+b)/2 else "left", va="center", color=color, weight="bold")
    ax.set_xlim(-13.75,5.3)
    ax.set_ylim(len(rows)-.52,-.57)
    ax.set_yticks(range(len(rows)), [f'Path {r["chain"]}    ' +
                  {"reject":"Reject", "rollback":"Roll back", "accept":"Accept"}[r["action"]] for r in rows])
    ax.set_xticks([-12,-9,-6,-3,0,3])
    ax.set_xlabel("Change in mean recall relative to the parent (percentage points)")
    ax.tick_params(axis="y", length=0, pad=9)
    ax.spines["left"].set_visible(False)
    ax.legend(ncol=2, loc="upper center", bbox_to_anchor=(.385,-.242), frameon=False, fontsize=9)
    for ext in ("png", "pdf"):
        fig.savefig(destination / ("third_generation." + ext), dpi=200, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("destination", type=Path)
    study = Path(__file__).resolve().parents[2] / "docs/rsi/screening-study"
    folder = p.parse_args().destination
    plot(study, folder)
    transfer(study, folder)
