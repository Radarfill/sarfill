"""Figure for the explanations section of docs/module1_approach.md (run pilot_xai.py first)."""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
INK, SOFT, GRID, BLUE, ORANGE, GREY = "#0b0b0b", "#52514e", "#e4e3df", "#2a78d6", "#eb6834", "#8a8984"
r = json.loads((ROOT / "outputs/module1/xai_results.json").read_text())
plt.rcParams.update({"font.size": 10, "axes.edgecolor": GRID, "axes.labelcolor": SOFT, "xtick.color": SOFT, "ytick.color": SOFT,
                     "axes.spines.top": False, "axes.spines.right": False})
fig, ax = plt.subplots(1, 3, figsize=(15, 4.6), constrained_layout=True)

kinds = [("hidden none", "no big change"), ("hidden drop", "hidden drop"), ("hidden rise", "hidden rise")]
for j, (g, name, c) in enumerate((("greenness", "past clear images", ORANGE), ("radar", "radar", BLUE))):
    v = [r["error_removed"][k][g] for k, _ in kinds]
    b = ax[0].bar(np.arange(3) + (j - 0.5) * 0.36, v, width=0.33, color=c, label=name)
    ax[0].bar_label(b, fmt="%+.2f", padding=3, color=SOFT, fontsize=9)
ax[0].axhline(0, color=INK, lw=1)
ax[0].set(xticks=range(3), xticklabels=[n for _, n in kinds], ylim=(-0.1, 0.125), ylabel="NDVI error removed (below 0 = made it worse)")
ax[0].legend(frameon=False, fontsize=9, labelcolor=SOFT, loc="upper right")
ax[0].set_title("Old images can mislead; radar helps", loc="left", color=INK, fontweight="bold")

d = r["radar_reason"]
x, y = np.arange(len(d)), np.array([100 * v["right_direction"] for v in d.values()])
ci = np.array([v["ci95"] for v in d.values()]) * 100
ax[1].axhline(50, color=GREY, lw=1.2, ls="--")
ax[1].annotate("coin flip", (4.2, 50), xytext=(0, 5), textcoords="offset points", ha="right", color=SOFT, fontsize=9)
ax[1].errorbar(x, y, yerr=[y - ci[:, 0], ci[:, 1] - y], color=BLUE, lw=2, marker="o", ms=8, mec="white", mew=1.5, capsize=3)
for a, b in zip(x, y):
    ax[1].annotate(f"{b:.0f}%", (a, b), xytext=(-6, 10), textcoords="offset points", ha="right", color=INK, fontsize=9.5)
ax[1].set(xticks=x, xticklabels=list(d), xlim=(-0.6, 4.3), ylim=(40, 100), xlabel="how far radar moved the estimate (NDVI)", ylabel="radar moved it the right way (%)")
ax[1].set_title("Big radar reasons can be trusted", loc="left", color=INK, fontweight="bold")

names = {"greenness": "past clear images say little", "radar": "radar says little", "season": "time of year says little", "days": "last clear image is old", "rain": "rain"}
w = r["why_wide"]["main_reason_widest_20%"]
k = sorted(names, key=lambda g: w.get(g, 0))
b = ax[2].barh([names[g] for g in k], [100 * w.get(g, 0) for g in k], height=0.6, color=[BLUE if g == "radar" else ORANGE if g == "greenness" else GREY for g in k])
ax[2].bar_label(b, fmt="%.0f%%", padding=4, color=SOFT, fontsize=9.5)
ax[2].set(xlim=(0, 88), xlabel="share of the widest 20% of bands")
ax[2].set_title("Main reason a band is too wide", loc="left", color=INK, fontweight="bold")
for a, axis in zip(ax, ("y", "y", "x")):
    a.grid(axis=axis, color=GRID, lw=0.8)
    a.set_axisbelow(True)
    a.tick_params(length=0)
fig.savefig(ROOT / "docs/figures/module1_xai.png", dpi=140)
