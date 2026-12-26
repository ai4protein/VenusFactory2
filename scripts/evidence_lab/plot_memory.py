"""Generate the research review sheet from aggregate outcomes. Matplotlib is optional."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ARMS = ("record", "replay", "permuted", "state", "empirical")
NAMES = ("Recorded history", "Current-rule replay", "Permuted outcomes", "State only", "Empirical rule")
COLORS = ("#075C66", "#B44820", "#97805D", "#3C5399", "#64747E")


def sheet(path, *, rating="graded"):
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import pyplot as plt
    from matplotlib.ticker import MaxNLocator, ScalarFormatter

    def load(folder):
        return json.loads((ROOT/"docs/rsi"/folder/"results.json").read_bytes())[rating]

    expert, trial = load("decision-memory"), load("withdrawal-study")
    report = expert["results"]
    plt.rcParams.update({"font.size": 9, "font.family": "DejaVu Sans", "text.color": "#173141",
                         "axes.labelcolor": "#30495A", "axes.spines.top": False, "axes.spines.right": False,
                         "axes.edgecolor": "#B6C6CD", "pdf.fonttype": 42, "axes.titleweight": "bold",
                         "xtick.color": "#435D6A", "ytick.color": "#435D6A", "savefig.facecolor": "white"})
    fig = plt.figure(figsize=(11.4, 8.7))
    grid = fig.add_gridspec(2, 3, left=.067, right=.968, top=.811, bottom=.15, height_ratios=(1, 1.29),
                            wspace=.42, hspace=.68)
    top = [fig.add_subplot(grid[0, j]) for j in range(3)]
    bottom = grid[1, :].subgridspec(1, 2, wspace=.4)
    fig.text(.05, .939, "Does the history of mistakes improve the next decision?", size=17, weight="bold")
    label = "Half credit for partial matches" if rating == "graded" else "Full matches only"
    fig.text(.05, .9, f'{label}    /    {len(expert["triples"])} RELISH family triples    /    '
             f'{len(trial["topics"])} TREC topics    /    Six matched paths', size=10, color="#425F6B")
    line_keys = []
    for panel, title, ytitle, key in zip(
            top, ("a    Ranking decisions", "b    Retained ranking", "c    Trial and withdrawal"),
            ("RELISH regret (pp)", "RELISH top-ten credit (%)", "TREC two-period loss (pp)"),
            ("risk", "quality", "loss")):
        panel.set_title(title, loc="left", fontsize=11, pad=10)
        panel.set_ylabel(ytitle, size=9)
        panel.set_xticks(range(6), [f"G{j}" for j in range(6)])
        panel.yaxis.set_major_locator(MaxNLocator(5))
        panel.yaxis.set_major_formatter(ScalarFormatter(useOffset=False))
        panel.grid(axis="y", color="#E4EBEF", lw=.7)
        panel.set_axisbelow(True)
        for j, (arm, name, color) in enumerate(zip(ARMS, NAMES, COLORS)):
            ys = ([x["loss_pp"] for x in trial["summary"][arm]] if key == "loss" else
                  report["arms"][arm][key]["trajectory"])
            line, = panel.plot(range(6), ys, color=color, label=name, marker="os^D+"[j], ms=4.6,
                               lw=2 if j == 0 else 1.25, zorder=8-j, mfc=color if j == 0 else "white",
                               ls=("-", "--", ":", "-.", "--")[j], mew=1.2)
            if panel is top[0]:
                line_keys.append(line)
    fig.legend(handles=line_keys, loc="center left", ncol=5, frameon=False,
               bbox_to_anchor=(.043,.867), columnspacing=2.3, handlelength=2.5)

    def effects(ax, title, rows):
        ax.set_title(title, loc="left", fontsize=11, pad=13)
        ax.axvline(0, lw=1, ls="--", color="#82959D")
        x_range = max(abs(x) for _, item in rows for x in item["adjusted"]) or 1
        for i, (desc, item) in enumerate(reversed(rows)):
            y = i
            lo, hi = item["adjusted"]
            x = item["pp"]
            tone = "#075C66" if lo > 0 else "#B44820" if hi < 0 else "#435F72"
            ax.hlines(y, lo, hi, color=tone, linewidth=1.35)
            ax.plot(x, y, "o", ms=5, color=tone)
            ax.text(-1.21*x_range, y, desc, va="center", ha="right", fontsize=8.3)
            ax.text(1.18*x_range, y, f"{x:+.3f}", va="center", ha="left", color=tone,
                    fontsize=8.6, fontfamily="DejaVu Sans Mono")
        ax.set_xlim(-2.95*x_range, 1.95*x_range)
        ax.set_xticks([-x_range, 0, x_range], [f"{-x_range:.2f}", "0", f"{x_range:.2f}"])
        ax.set_yticks([])
        ax.set_ylim(-.6, len(rows)-.4)
        ax.spines["left"].set_visible(False)
        ax.set_xlabel("Gain (percentage points)", labelpad=6)

    one = report["contrasts"]
    effects(fig.add_subplot(bottom[0]), "d    RELISH paired effects", [
        (name, one[k]) for k, name in (("risk_replay", "Regret vs replay"), ("risk_permuted", "vs permuted"),
        ("risk_state", "vs state"), ("risk_empirical", "vs empirical"), ("risk_g1", "vs G1"),
        ("acceleration", "Acceleration"), ("quality_state", "Credit vs state"), ("quality_g1", "vs G1"))])
    two = trial["contrasts"]
    effects(fig.add_subplot(bottom[1]), "e    TREC paired effects", [
        (name, two[k]) for k, name in (("end_replay", "G5 vs replay"), ("end_state", "G5 vs state"),
        ("accel_replay", "Accel. vs replay"), ("accel_state", "Accel. vs state"))])
    fig.text(.05, .062, "Lower regret and loss are better. Higher credit is better. Effects point right for an "
             "advantage of recorded history or faster late improvement.", size=8.7)
    fig.text(.05, .036, "Approximate simultaneous 95% intervals use path and evaluation-unit variation. "
             "Bonferroni adjustments cover eight and four contrasts separately.", size=8.7)
    path.mkdir(parents=True, exist_ok=True)
    for ext in ("pdf", "png"):
        fig.savefig(path/f"decision-memory-{rating}.{ext}", dpi=190)
    plt.close(fig)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("destination", type=Path)
    out = cli.parse_args().destination
    for label in ("graded", "strict"):
        sheet(out, rating=label)
