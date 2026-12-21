"""Figure for docs/module1_approach.md, from outputs/module1/pilot_results.json (run pilot.py first)."""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
INK, SOFT, GRID = "#0b0b0b", "#52514e", "#e4e3df"
BLUE, ORANGE, AQUA, GREY = "#2a78d6", "#eb6834", "#1baf7a", "#8a8984"

res = json.loads((ROOT / "outputs/module1/pilot_results.json").read_text())
plt.rcParams.update({"font.size": 10, "axes.edgecolor": GRID, "axes.labelcolor": SOFT, "xtick.color": SOFT, "ytick.color": SOFT,
                     "axes.spines.top": False, "axes.spines.right": False})
fig, ax = plt.subplots(1, 2, figsize=(11.5, 4.5), constrained_layout=True)

lab = ["1-10", "11-20", "21-40", "41+"]
for key, name, col in [("r0_carry", "carry-forward", GREY), ("r3_delta_optical", "past-only, no radar", ORANGE),
                       ("r3_delta", "past-only + radar", BLUE), ("r4_two_sided", "sees the future (yardstick)", AQUA)]:
    v = [res["mae"][key][b] for b in lab]
    ax[0].plot(range(4), v, color=col, lw=2, marker="o", ms=7, mec="white", mew=1.5)
    ax[0].annotate(name, (3, v[-1]), xytext=(9, 0), textcoords="offset points", va="center", color=INK, fontsize=9.5)
ax[0].set(xticks=range(4), xticklabels=lab, xlim=(-0.2, 4.9), ylim=(0, 0.16), xlabel="days since the last clear image", ylabel="average NDVI error")
ax[0].set_title("Radar pays off in long gaps", loc="left", color=INK, fontweight="bold")

eb = res["event_bands"]
rows = [("One band for all", "pooled"), ("Event-aware, 80% target", "event 80%"), ("Event-aware, 90% target", "event 90%")]
for i, (name, k) in enumerate(rows[::-1]):
    r = eb[k]
    xs = [100 * r["cover_drop"], 100 * r["cover_rise"], 100 * r["cover_none"]]
    ax[1].plot([min(xs), max(xs)], [i, i], color=GRID, lw=3, zorder=1)
    for x, c, m, dy in zip(xs, (ORANGE, BLUE, GREY), ("v", "^", "o"), (0.13, -0.13, 0)):
        ax[1].scatter(x, i + dy, s=85, color=c, marker=m, edgecolor="white", linewidth=1.2, zorder=3)
    ax[1].annotate(f"average width {r['width']:.2f} (as one interval {r['hull_width']:.2f})", (26, i), xytext=(0, 16), textcoords="offset points", color=SOFT, fontsize=9)
ax[1].axvline(90, color=INK, lw=1, ls=(0, (4, 3)))
ax[1].annotate("promised 90%", (90, 2.62), ha="right", xytext=(-5, 0), textcoords="offset points", color=SOFT, fontsize=9)
for c, m, t in [(ORANGE, "v", "NDVI dropped ≥ 0.3"), (BLUE, "^", "NDVI rose ≥ 0.3"), (GREY, "o", "no big change")]:
    ax[1].scatter([], [], color=c, marker=m, s=70, label=t)
ax[1].legend(loc="upper center", bbox_to_anchor=(0.45, -0.16), ncol=3, frameon=False, fontsize=9, labelcolor=SOFT, handletextpad=0.2)
ax[1].set(yticks=range(3), yticklabels=[r[0] for r in rows[::-1]], ylim=(-0.5, 2.8), xlim=(18, 100), xlabel="how often the band contains the truth (%)")
ax[1].set_title("One band for all fails on hidden events", loc="left", color=INK, fontweight="bold")
for a in ax:
    a.grid(axis="x" if a is ax[1] else "y", color=GRID, lw=0.8)
    a.set_axisbelow(True)
    a.tick_params(length=0)
fig.savefig(ROOT / "docs/figures/module1_pilot.png", dpi=150)
