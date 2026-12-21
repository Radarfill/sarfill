"""Figures for the Module 2 proposal, from outputs/module2/pilot_results.json. Writes docs/proposals/figures/m2_*.png."""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
FIG = Path(__file__).parent / "figures"
INK, SOFT, GRID, BLUE, ORANGE, AQUA, GREY = "#0b0b0b", "#52514e", "#e4e3df", "#2a78d6", "#eb6834", "#1baf7a", "#8a8984"
plt.rcParams.update({"font.family": "Noto Sans", "font.size": 8.5, "axes.unicode_minus": False, "axes.edgecolor": GRID, "axes.labelcolor": SOFT,
                     "xtick.color": SOFT, "ytick.color": SOFT, "axes.spines.top": False, "axes.spines.right": False, "axes.axisbelow": True})
R = json.loads((ROOT / "outputs/module2/pilot_results.json").read_text())
M = ["linear", "forest", "boosting", "network"]
NAME = {"linear": "Linear", "forest": "Forest", "boosting": "Boosting", "network": "Network"}


def save(fig, name):
    fig.savefig(FIG / f"m2_{name}.png", dpi=300)
    plt.close(fig)


def head(ax, t):
    ax.set_title(t, loc="left", fontsize=8.8, fontweight="bold", color=INK, pad=7)


def method():
    fig, ax = plt.subplots(figsize=(6.7, 2.35))
    fig.subplots_adjust(0, 0, 1, 1)
    ax.set(xlim=(0, 100), ylim=(0, 35))
    ax.axis("off")

    def box(x, y, w, h, title, body, c="#f4f3ef", ec=GRID, ls="-"):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.2", fc=c, ec=ec, lw=1.1, ls=ls))
        ax.text(x + w / 2, y + h - 2, title, ha="center", va="top", fontsize=8.3, fontweight="bold", color=INK)
        ax.text(x + w / 2, y + h - 6, body, ha="center", va="top", fontsize=7.5, color=SOFT, linespacing=1.35)

    def arrow(a, b):
        ax.annotate("", b, a, arrowprops=dict(arrowstyle="-|>", color=SOFT, lw=1.1, shrinkA=0, shrinkB=0))
    box(1, 9, 18.5, 18, "1  Past data", "radar and clear\nimages so far,\nsome hidden\nfor practice")
    box(24, 9, 18.5, 18, "2  Any classifier", "linear, forest,\nboosting, network:\na part we can swap", ls="--", ec=GREY)
    box(47, 9, 18.5, 18, "3  Trust layer", "is the evidence\nstrong enough for\na 90% promise?", c="#e9f1fb", ec=BLUE)
    for y, t, b, c in ((24.6, "Crop", "\"soft winter wheat\"", AQUA), (13.1, "Crop group", "\"a winter cereal\"", BLUE), (1.6, "Not sure yet", "ask again in 2 weeks", GREY)):
        box(72, y, 27, 9.2, t, b, c="white", ec=c)
        arrow((65.5, 18), (71.6, y + 4.6))
    arrow((19.5, 18), (23.6, 18))
    arrow((42.5, 18), (46.6, 18))
    save(fig, "method")


def same_failures():
    """(a) the ranking flips, (b) every classifier misses the promise in the same two places."""
    fig, ax = plt.subplots(1, 2, figsize=(6.7, 3.0), constrained_layout=True, gridspec_kw={"width_ratios": [1, 1.35]})
    a = {r["where"]: r for r in R["A"] if r["t"] == "2019-09-01"}
    dy = {"linear": (0, 4), "forest": (0, -2), "boosting": (-2, 0), "network": (3, -4)}
    for m in M:
        c, v = (ORANGE if m == "network" else GREY), (a["home"][m], a["new region"][m])
        ax[0].plot([0, 1], v, color=c, lw=2.2 if m == "network" else 1.5, marker="o", ms=5, mec="white", zorder=3 if m == "network" else 2)
        ax[0].annotate(f"{NAME[m]} {v[0]:.2f}", (0, v[0]), xytext=(-7, dy[m][0]), textcoords="offset points", ha="right", va="center", fontsize=7.6, color=INK)
        ax[0].annotate(f"{v[1]:.2f} {NAME[m]}", (1, v[1]), xytext=(7, dy[m][1]), textcoords="offset points", ha="left", va="center", fontsize=7.6, color=INK)
    ax[0].set(xlim=(-0.75, 1.75), ylim=(0.44, 0.78), xticks=[0, 1], xticklabels=["regions it\nknows", "a new\nregion"], yticks=[])
    ax[0].spines["left"].set_visible(False)
    head(ax[0], "(a) Score over all crops, 1 September")
    b = {r["model"]: r for r in R["B"] if r["t"] == "2019-05-01"}
    rows = [("All fields,\nknown regions", "coverage", AQUA), ("New region,\naverage of 4", "new_cov", ORANGE), ("New region,\nworst of 4", "new_worst", ORANGE), ("Worst single\ncrop", "worst_crop", ORANGE)]
    mark = dict(zip(M, "os^D"))
    for i, (lab, k, c) in enumerate(rows):
        for j, m in enumerate(M):
            ax[1].plot(100 * b[m][k], -i + (j - 1.5) * 0.13, mark[m], color=c, ms=5.5, mec="white", mew=0.5)
    ax[1].axvline(90, color=INK, lw=1, ls=(0, (4, 3)))
    ax[1].text(88.8, -3.45, "the 90% promise", ha="right", fontsize=7.6, color=INK)
    ax[1].set(xlim=(0, 100), ylim=(-3.6, 0.5), yticks=[0, -1, -2, -3], yticklabels=[r[0] for r in rows], xlabel="% of fields whose true crop is in the set")
    ax[1].grid(axis="x", color=GRID, lw=0.6)
    h = [plt.Line2D([], [], color=SOFT, marker=mark[m], ls="", ms=5, label=NAME[m]) for m in M]
    ax[1].legend(handles=h, loc="lower center", bbox_to_anchor=(0.43, 0.995), ncol=4, frameon=False, fontsize=7.2, handletextpad=0, columnspacing=0.8)
    ax[1].set_title("(b) Does the 90% set keep its promise? 1 May", loc="left", fontsize=8.8, fontweight="bold", color=INK, pad=19)
    save(fig, "failures")


def fixes():
    """(a) practising with hidden images, (b) crop versus crop group for annual crops."""
    fig, ax = plt.subplots(1, 2, figsize=(6.7, 2.9), constrained_layout=True, gridspec_kw={"width_ratios": [1, 1.25]})
    g = pd.DataFrame(R["gaps"])
    g["loss"] = 100 * (g.seen - g.hidden)
    v = g.groupby(["model", "mode"]).loss.mean().unstack()
    for i, m in enumerate(M):
        ax[0].barh(-i + 0.19, v.loc[m, "plain"], 0.34, color=ORANGE)
        ax[0].barh(-i - 0.19, v.loc[m, "practice"], 0.34, color=BLUE)
        for dy, k in ((0.19, "plain"), (-0.19, "practice")):
            ax[0].text(v.loc[m, k] + 0.5, -i + dy, f"{v.loc[m, k]:.0f}", va="center", fontsize=7.8, color=INK)
    ax[0].text(v.loc["forest", "plain"] + 3.2, -1 + 0.19, "usual training", va="center", fontsize=7.6, color=SOFT)
    ax[0].text(v.loc["forest", "practice"] + 3.2, -1 - 0.19, "practised with hidden images", va="center", fontsize=7.6, color=SOFT)
    ax[0].set(yticks=range(0, -4, -1), yticklabels=[NAME[m] for m in M], xlim=(0, 26), xlabel="points of accuracy lost")
    head(ax[0], "(a) When 45 days of images are hidden")
    h = pd.DataFrame(R["H"])
    h["t"] = pd.to_datetime(h.t)
    for k, c, lab, xy in (("group_answered", BLUE, "crop group", ("2019-03-10", 88)), ("crop_answered", AQUA, "exact crop", ("2019-06-08", 33))):
        s = 100 * h.groupby("t")[k].agg(["min", "max", "mean"])
        ax[1].fill_between(s.index, s["min"], s["max"], color=c, alpha=0.2, lw=0)
        ax[1].plot(s.index, s["mean"], color=c, lw=2, marker="o", ms=4.5, mec="white")
        ax[1].text(pd.Timestamp(xy[0]), xy[1], lab, color=INK, fontsize=8, ha="right" if k[0] == "g" else "left")
    ax[1].set(ylim=(0, 102), ylabel="% of annual-crop fields answered")
    ax[1].set_xticks(pd.to_datetime(["2018-12-01", "2019-02-01", "2019-04-01", "2019-06-01", "2019-09-01"]), ["1 Dec", "1 Feb", "1 Apr", "1 Jun", "1 Sep"])
    ax[1].grid(axis="y", color=GRID, lw=0.6)
    head(ax[1], "(b) What can be said, aiming for 90% right")
    save(fig, "fixes")


if __name__ == "__main__":
    method(), same_failures(), fixes()
    h = pd.DataFrame(R["H"])
    print(h.groupby("t")[["crop_answered", "group_answered", "group_right", "crop_right"]].agg(["min", "max"]).round(3).to_string())
    g = pd.DataFrame(R["gaps"])
    g["loss"] = 100 * (g.seen - g.hidden)
    print(g.groupby(["model", "mode"])[["seen", "hidden", "loss"]].mean().round(3))
