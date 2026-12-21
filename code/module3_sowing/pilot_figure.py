"""Figure for docs/module3_approach.md, from outputs/module3/ (run pilot.py first)."""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
INK, SOFT, GRID = "#0b0b0b", "#52514e", "#e4e3df"
BLUE, ORANGE, AQUA, GREY = "#2a78d6", "#eb6834", "#1baf7a", "#8a8984"
res = json.loads((ROOT / "outputs/module3/pilot_results.json").read_text())
plt.rcParams.update({"font.size": 10, "axes.edgecolor": GRID, "axes.labelcolor": SOFT, "xtick.color": SOFT, "ytick.color": SOFT,
                     "axes.spines.top": False, "axes.spines.right": False})
fig, ax = plt.subplots(1, 3, figsize=(15, 4.6), constrained_layout=True, gridspec_kw={"width_ratios": [1, 1, 1.15]})

r = res["rain"]
for v, name, c, dy in (("VV", "VV", GREY, 6), ("VH", "VH", ORANGE, -8), ("ratio", "VV/VH ratio", BLUE, 0)):
    y = [100 * r[k][v] for k in r]
    ax[0].plot(range(4), y, color=c, lw=2, marker="o", ms=7, mec="white", mew=1.5)
    ax[0].annotate(name, (3, y[-1]), xytext=(9, dy), textcoords="offset points", va="center", color=INK, fontsize=9.5)
ax[0].set(xticks=range(4), xticklabels=[k.replace(" mm", "") for k in r], xlim=(-0.2, 4.1), ylim=(0, 32),
          xlabel="rain on the pass day and the day before (mm)", ylabel="passes with an upward jump (%)")
ax[0].set_title("Rain fools VV and VH, not the ratio", loc="left", color=INK, fontweight="bold")

rows = [("VH rises", "VH raw"), ("VV rises (old rule)", "VV raw"), ("VV vs neighbours", "VV vs arable neighbours"), ("VV/VH ratio rises", "ratio raw")]
for i, (name, k) in enumerate(rows):
    d = res["spring"]["rules"][k]
    ax[1].plot([d["chance_level"], d["skill_before_green_up"]], [i, i], color=GRID, lw=3, zorder=1)
    ax[1].scatter(d["chance_level"], i, s=60, color="white", edgecolor=GREY, linewidth=1.8, zorder=2)
    ax[1].scatter(d["skill_before_green_up"], i, s=80, color=BLUE, edgecolor="white", linewidth=1.2, zorder=3)
    ax[1].annotate(f"flags {100 * d['flag_before_green_up']:.0f}% of corn in time", (0.0, i), xytext=(0, 11), textcoords="offset points", color=SOFT, fontsize=8.5)
ax[1].scatter([], [], s=60, color="white", edgecolor=GREY, linewidth=1.8, label="by chance")
ax[1].scatter([], [], s=80, color=BLUE, label="measured")
ax[1].legend(loc="lower right", frameon=False, fontsize=9, labelcolor=SOFT)
ax[1].set(yticks=range(4), yticklabels=[a for a, _ in rows], ylim=(-0.5, 3.7), xlim=(-0.03, 0.7), xlabel="match between flag order and green-up order (0 to 1)")
ax[1].set_title("Only the ratio knows much about timing", loc="left", color=INK, fontweight="bold")

d = res["detector"]["lag 40"]
regs = [k for k in d if k.startswith("new region: ") and "(" in k]
for j, (n, c) in enumerate((("calendar only", GREY), ("optical", ORANGE), ("radar", BLUE))):
    v = [d[k][f"progress_error_pp {n}"] for k in regs]
    b = ax[2].barh(np.arange(4) + (1 - j) * 0.26, v, height=0.23, color=c, label=n)
    ax[2].bar_label(b, fmt="%.1f", padding=3, color=SOFT, fontsize=8.5)
ax[2].set(yticks=range(4), yticklabels=[k.split(": ")[1].split(" (")[0] for k in regs], xlabel="error in '% of fields sown' (percentage points)", xlim=(0, 17))
ax[2].legend(loc="upper right", frameon=False, fontsize=9, labelcolor=SOFT)
ax[2].set_title("In a region never seen before", loc="left", color=INK, fontweight="bold")
for a in ax:
    a.grid(axis="y" if a is ax[0] else "x", color=GRID, lw=0.8)
    a.set_axisbelow(True)
    a.tick_params(length=0)
fig.savefig(ROOT / "docs/figures/module3_pilot.png", dpi=140)
