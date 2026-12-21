"""Print-size figures for the Module 1 proposal, from outputs/. Writes docs/proposals/figures/*.png."""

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
FIG.mkdir(exist_ok=True)
INK, SOFT, GRID, BLUE, ORANGE, AQUA, GREY = "#0b0b0b", "#52514e", "#e4e3df", "#2a78d6", "#eb6834", "#1baf7a", "#8a8984"
plt.rcParams.update({"font.family": "Noto Sans", "font.size": 8.5, "axes.unicode_minus": False, "axes.edgecolor": GRID, "axes.labelcolor": SOFT, "xtick.color": SOFT,
                     "ytick.color": SOFT, "axes.spines.top": False, "axes.spines.right": False, "axes.axisbelow": True})
res = json.loads((ROOT / "outputs/module1/pilot_results.json").read_text())
xai = json.loads((ROOT / "outputs/module1/xai_results.json").read_text())


def save(fig, name):
    fig.savefig(FIG / f"{name}.png", dpi=300)
    plt.close(fig)


def example():
    t = pd.read_parquet(ROOT / "outputs/module1/xai_cases.parquet")
    c = t[(t.patch == 40088) & (t.field == 57) & (t.date == "2019-05-15")].iloc[0]
    s = pd.read_parquet(ROOT / "outputs/curves.parquet", columns=["date", "ndvi", "cloud_frac"],
                        filters=[("patch", "==", 40088), ("field", "==", 57), ("sensor", "==", "S2")])
    s = s[(s.cloud_frac <= 0.10) & s.ndvi.notna() & (s.date >= "2019-01-01") & (s.date <= "2019-08-31")].sort_values("date")
    seen, hid = s[s.date <= c.visible], s[(s.date > c.visible) & (s.date <= c.date)]
    later = s[s.date > c.date]
    fig, ax = plt.subplots(figsize=(6.7, 2.75), constrained_layout=True)
    ax.axvspan(c.visible, c.date, color="#eeece6", zorder=0)
    ax.text(c.visible + (c.date - c.visible) / 2, 1.0, "hidden", ha="center", va="top", color=SOFT, fontsize=8.5)
    ax.plot(seen.date, seen.ndvi, color=INK, lw=1.6, marker="o", ms=5, mec="white", label="clear images the model may use")
    ax.plot(later.date, later.ndvi, color=GREY, lw=1, ls=":", marker="o", ms=4, mfc="white", label="later images (never used)")
    ax.scatter(hid.date[:-1], hid.ndvi[:-1], s=26, color="white", edgecolor=GREY, zorder=3)
    ax.scatter([c.date], [c.truth], s=60, color=INK, marker="D", zorder=5)
    ax.scatter([c.date], [c.no_radar], s=60, color=ORANGE, zorder=5)
    ax.scatter([c.date], [c.fill], s=60, color=BLUE, zorder=5)
    for y, txt, dy in ((c.no_radar, f"guess without radar: {c.no_radar:.2f}", 0), (c.truth, f"truth: {c.truth:.2f}", 5), (c.fill, f"guess with radar: {c.fill:.2f}", -4)):
        ax.annotate(txt, (c.date, y), xytext=(9, dy), textcoords="offset points", va="center", color=INK, fontsize=8.5,
                    bbox=dict(fc="white", ec="none", pad=0.8, alpha=0.85))
    ax.set(ylim=(-0.06, 1.03), ylabel="NDVI (greenness)")
    ax.xaxis.set_major_locator(mdates.MonthLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
    ax.grid(axis="y", color=GRID, lw=0.7)
    ax.tick_params(length=0)
    ax.legend(frameon=False, fontsize=8, labelcolor=SOFT, loc="lower left", bbox_to_anchor=(0, 0.12))
    save(fig, "example")
    print(c[["crop_name", "region", "visible", "date", "age", "last_ndvi", "no_radar", "fill", "truth"]].to_dict())


def method():
    fig, ax = plt.subplots(figsize=(6.7, 2.5))
    fig.subplots_adjust(0, 0, 1, 1)
    ax.set(xlim=(0, 100), ylim=(0, 37))
    ax.axis("off")

    def box(x, y, w, h, title, body, c="#f4f3ef", ec=GRID, tc=INK):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.2", fc=c, ec=ec, lw=1))
        ax.text(x + w / 2, y + h - 2.2, title, ha="center", va="top", fontsize=8.5, fontweight="bold", color=tc)
        ax.text(x + w / 2, y + h - 6.6, body, ha="center", va="top", fontsize=7.6, color=SOFT, linespacing=1.35)

    def arrow(a, b):
        ax.annotate("", b, a, arrowprops=dict(arrowstyle="-|>", color=SOFT, lw=1.1, shrinkA=0, shrinkB=0))
    box(1, 9, 18, 19, "1  Past data", "clear images, radar,\nrain and season,\nnothing after today")
    box(24, 9, 18, 19, "2  Two models", "a best guess, and\nhow likely each\nNDVI change is")
    for y, n, c in ((25.5, "dropped?", ORANGE), (14.5, "no big change?", GREY), (3.5, "rose?", BLUE)):
        ax.add_patch(FancyBboxPatch((47, y), 17, 8, boxstyle="round,pad=0,rounding_size=1.2", fc="white", ec=c, lw=1.5))
        ax.text(55.5, y + 4, n, ha="center", va="center", fontsize=8.2, color=INK)
        arrow((42, 18.5), (46.6, y + 4))
        arrow((64, y + 4), (68.6, 18.5))
    ax.text(55.5, 36.2, "3  One test per story", ha="center", va="top", fontsize=8.5, fontweight="bold", color=INK)
    box(69, 9, 14, 19, "4  Band", "every value that\npassed the test\nof its own story")
    box(86.5, 20, 13, 14, "5a  Answer", "band and\nmain reason", c="#e9f1fb", ec=BLUE)
    box(86.5, 3, 13, 14, "5b  Refuse", "\"I don't\nknow\"", c="#fdeee7", ec=ORANGE)
    arrow((19, 18.5), (23.6, 18.5))
    arrow((83, 20), (86.1, 26.5))
    arrow((83, 17), (86.1, 10.5))
    save(fig, "method")


def results():
    fig, ax = plt.subplots(1, 2, figsize=(6.7, 2.7), constrained_layout=True, gridspec_kw={"width_ratios": [1.15, 1]})
    e = res["event_bands"]
    for j, (k, n, c) in enumerate((("pooled", "one band for all", GREY), ("event 90%", "event-aware band", BLUE))):
        v = [100 * e[k][f"cover_{z}"] for z in ("none", "drop", "rise")]
        b = ax[0].bar(np.arange(3) + (j - 0.5) * 0.38, v, width=0.35, color=c, label=n)
        ax[0].bar_label(b, fmt="%.0f", padding=2, color=SOFT, fontsize=8)
    ax[0].axhline(90, color=INK, lw=1, ls="--")
    ax[0].set(xticks=range(3), xticklabels=["no big change", "hidden drop", "hidden rise"], ylim=(0, 122), yticks=[0, 25, 50, 75, 100], ylabel="band contains the truth (%)\n(dashed: the 90% promised)")
    ax[0].legend(frameon=False, fontsize=8, labelcolor=SOFT, ncol=2, loc="upper left", columnspacing=1)
    ax[0].set_title("(a) Does the 90% promise hold?", loc="left", fontsize=9, fontweight="bold", color=INK)
    g = ["1-10", "11-20", "21-40", "41+"]
    for k, n, c, dy in (("r0_carry", "carry last value", GREY, 0), ("r3_delta_optical", "past only, no radar", ORANGE, 4), ("r3_delta", "past only + radar", BLUE, 0), ("r4_two_sided", "sees the future", AQUA, 0)):
        y = [res["mae"][k][b] for b in g]
        ax[1].plot(range(4), y, color=c, lw=1.8, marker="o", ms=5, mec="white")
        ax[1].annotate(n, (3, y[-1]), xytext=(6, dy), textcoords="offset points", va="center", fontsize=7.8, color=INK)
    ax[1].set(xticks=range(4), xticklabels=g, xlim=(-0.2, 5.1), ylim=(0, 0.16), xlabel="days since the last clear image", ylabel="average NDVI error")
    ax[1].set_title("(b) Error by gap length", loc="left", fontsize=9, fontweight="bold", color=INK)
    for a in ax:
        a.grid(axis="y", color=GRID, lw=0.7)
        a.tick_params(length=0)
    save(fig, "results")


def reasons():
    fig, ax = plt.subplots(1, 2, figsize=(6.7, 2.6), constrained_layout=True)
    for j, (g, n, c) in enumerate((("greenness", "past clear images", ORANGE), ("radar", "radar", BLUE))):
        v = [xai["error_removed"][k][g] for k in ("hidden none", "hidden drop", "hidden rise")]
        b = ax[0].bar(np.arange(3) + (j - 0.5) * 0.38, v, width=0.35, color=c, label=n)
        ax[0].bar_label(b, fmt="%+.2f", padding=2, color=SOFT, fontsize=8)
    ax[0].axhline(0, color=INK, lw=0.9)
    ax[0].set(xticks=range(3), xticklabels=["no big change", "hidden drop", "hidden rise"], ylim=(-0.125, 0.135), ylabel="NDVI error removed")
    ax[0].legend(frameon=False, fontsize=8, labelcolor=SOFT, loc="upper right")
    ax[0].set_title("(a) Which clue helps?", loc="left", fontsize=9, fontweight="bold", color=INK)
    d = xai["radar_reason"]
    y = np.array([100 * v["right_direction"] for v in d.values()])
    ci = 100 * np.array([v["ci95"] for v in d.values()])
    ax[1].axhline(50, color=GREY, lw=1, ls="--")
    ax[1].text(4.2, 51, "coin flip", ha="right", va="bottom", fontsize=8, color=SOFT)
    ax[1].errorbar(range(5), y, yerr=[y - ci[:, 0], ci[:, 1] - y], color=BLUE, lw=1.8, marker="o", ms=5.5, mec="white", capsize=2)
    for i, v in enumerate(y):
        ax[1].annotate(f"{v:.0f}", (i, v), xytext=(-5, 6), textcoords="offset points", ha="right", fontsize=8, color=INK)
    ax[1].set(xticks=range(5), xticklabels=["<0.02", "0.02–\n0.05", "0.05–\n0.10", "0.10–\n0.20", ">0.20"], xlim=(-0.6, 4.3), ylim=(40, 100),
              xlabel="how far radar moved the estimate", ylabel="moved the right way (%)")
    ax[1].set_title("(b) Can a radar reason be trusted?", loc="left", fontsize=9, fontweight="bold", color=INK)
    for a in ax:
        a.grid(axis="y", color=GRID, lw=0.7)
        a.tick_params(length=0)
    save(fig, "reasons")


for f in (example, method, results, reasons):
    f()
