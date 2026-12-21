"""Print-size figures for the Module 3 proposal, from outputs/module3/. Writes docs/proposals/figures/m3_*.png."""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
FIG = Path(__file__).parent / "figures"
INK, SOFT, GRID, BLUE, ORANGE, AQUA, GREY = "#0b0b0b", "#52514e", "#e4e3df", "#2a78d6", "#eb6834", "#1baf7a", "#8a8984"
plt.rcParams.update({"font.family": "Noto Sans", "font.size": 8.5, "axes.unicode_minus": False, "axes.edgecolor": GRID, "axes.labelcolor": SOFT,
                     "xtick.color": SOFT, "ytick.color": SOFT, "axes.spines.top": False, "axes.spines.right": False, "axes.axisbelow": True})
res = json.loads((ROOT / "outputs/module3/pilot_results.json").read_text())


def save(fig, name):
    fig.savefig(FIG / f"m3_{name}.png", dpi=300)
    plt.close(fig)


def method():
    fig, ax = plt.subplots(figsize=(6.7, 2.2))
    fig.subplots_adjust(0, 0, 1, 1)
    ax.set(xlim=(0, 100), ylim=(0, 33))
    ax.axis("off")

    def box(x, y, w, h, title, body, c="#f4f3ef", ec=GRID, ls="-"):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.2", fc=c, ec=ec, lw=1.1, ls=ls))
        ax.text(x + w / 2, y + h - 2, title, ha="center", va="top", fontsize=8.5, fontweight="bold", color=INK)
        ax.text(x + w / 2, y + h - 6, body, ha="center", va="top", fontsize=7.6, color=SOFT, linespacing=1.35)

    def arrow(a, b, **k):
        ax.annotate("", b, a, arrowprops=dict(arrowstyle="-|>", color=SOFT, lw=1.1, shrinkA=0, shrinkB=0, **k))
    box(1, 8, 20, 17, "1  Past data only", "radar passes so far,\npast clear images,\nrain up to yesterday")
    box(27, 8, 18, 17, "2  Model", "the chance that\neach field has\nbeen sown by today")
    box(52, 18, 20, 14, "3a  Whole region", "\"about 40% sown\",\nwith an error range", c="#e9f1fb", ec=BLUE)
    box(52, 1, 20, 14, "3b  One field", "sown, not sown,\nor \"not sure yet\"")
    box(79, 18, 20, 14, "4  Check", "Céré'Obs survey\n(data we request)", c="#fdeee7", ec=ORANGE, ls="--")
    arrow((21, 16.5), (26.6, 16.5))
    arrow((45, 18), (51.6, 25))
    arrow((45, 15), (51.6, 8))
    arrow((72, 25), (78.6, 25), ls="--")
    save(fig, "method")


def evidence():
    fig, ax = plt.subplots(1, 2, figsize=(6.7, 2.8), constrained_layout=True, gridspec_kw={"width_ratios": [1, 1.2]})
    r = res["rain"]
    for v, n, c, dy in (("VV", "VV", GREY, 5), ("VH", "VH", ORANGE, -5), ("ratio", "VV/VH ratio", BLUE, 0)):
        y = [100 * r[k][v] for k in r]
        ax[0].plot(range(4), y, color=c, lw=1.8, marker="o", ms=5, mec="white")
        ax[0].annotate(n, (3, y[-1]), xytext=(6, dy), textcoords="offset points", va="center", color=INK, fontsize=8)
    ax[0].set(xticks=range(4), xticklabels=[k.replace(" mm", "") for k in r], xlim=(-0.2, 4.7), ylim=(0, 32),
              xlabel="rain, pass day and day before (mm)", ylabel="passes with a sudden jump (%)")
    ax[0].set_title("(a) Rain fools VV and VH", loc="left", fontsize=9, fontweight="bold", color=INK)
    d = res["detector"]["lag 40"]
    regs = [k for k in d if k.startswith("new region: ") and "(" in k]
    for j, (k, n, c) in enumerate((("calendar only", "calendar only", GREY), ("optical", "past clear images", ORANGE), ("radar", "radar", BLUE))):
        v = [d[g][f"progress_error_pp {k}"] for g in regs]
        b = ax[1].barh(np.arange(4) + (1 - j) * 0.26, v, height=0.23, color=c, label=n)
        ax[1].bar_label(b, fmt="%.1f", padding=2, color=SOFT, fontsize=7.8)
    ax[1].set(yticks=range(4), yticklabels=[k.split(": ")[1].split(" (")[0].replace("Lower Rhone valley", "Lower Rhone") for k in regs], xlim=(0, 17),
              xlabel="error in '% of fields sown' (points)")
    ax[1].legend(frameon=False, fontsize=7.8, labelcolor=SOFT, loc="upper right")
    ax[1].set_title("(b) In a region never seen before", loc="left", fontsize=9, fontweight="bold", color=INK)
    for a, g in zip(ax, ("y", "x")):
        a.grid(axis=g, color=GRID, lw=0.7)
        a.tick_params(length=0)
    save(fig, "evidence")


def why_data():
    s = pd.read_parquet(ROOT / "outputs/module3/sowing_estimates.parquet")
    days = pd.date_range("2019-03-01", "2019-06-15")
    fig, ax = plt.subplots(figsize=(6.7, 2.6), constrained_layout=True)
    for k, n, c, x, h, ha in (("high", "if corn needs much heat", GREY, "2019-03-03", 60, "left"), ("middle", "medium heat", BLUE, "2019-04-19", 40, "right"),
                              ("low", "if corn needs little heat", ORANGE, "2019-05-21", 50, "left")):
        ax.plot(days, [(s[f"sow_{k}"] <= d).mean() * 100 for d in days], color=c, lw=2)
        ax.text(pd.Timestamp(x), h, n, ha=ha, va="center", fontsize=8.2, color=INK)
    ax.scatter([pd.Timestamp("2019-04-13")], [16], s=70, marker="D", color=INK, zorder=5)
    ax.annotate("Céré'Obs, France: 16%\n(our only 2019 figure)", (pd.Timestamp("2019-04-13"), 16), xytext=(pd.Timestamp("2019-04-23"), 44), va="center", fontsize=8.2, color=INK,
                arrowprops=dict(arrowstyle="-", color=SOFT, lw=0.8))
    ax.set(ylim=(0, 100), xlim=(days[0], days[-1]), ylabel="corn fields sown (%)")
    ax.xaxis.set_major_locator(mdates.MonthLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("1 %b"))
    ax.grid(axis="y", color=GRID, lw=0.7)
    ax.tick_params(length=0)
    save(fig, "why_data")


for f in (method, evidence, why_data):
    f()
