"""The check behind Figure 3 of the approved Module 3 proposal (19 Dec 2026): estimated share of corn sown, by heat value.

The proposal flags two doubts about that figure:
  (1) the "high" curve (330 C-days) falls below the others after late April, although more heat can only move dates earlier;
  (2) the jump from about 20% to 75% in late April may come from a gap in clear images rather than from sowing.

What this script shows:
  (1) A count that runs back past 1 January 2019 (where our temperature table starts for this season) gives no date. Those
      fields were counted as "never sown", so the high curve stops near 79%. They are not missing data: a corn field sown
      in winter is impossible. We call a date IMPLAUSIBLE when it is missing or before 1 March, and report it per heat value.
  (2) Green-up is known only as an interval between two clear images. Using its middle puts thousands of fields on the
      same day when clouds leave one long interval (Alsace: clear on 4 June, next on 19 June). Spreading each field's
      sowing date evenly between the dates counted back from both ends of the interval removes the step.

Hindsight labels, for scoring only (D-33, D-35). Folds 1-4. Run sowing_dates.py first.
    .venv/bin/python code/module3_sowing/figure3_check.py
Writes outputs/module3/figure3_check.json and docs/figures/module3_fig3_check.png.
"""

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from pilot import RES, ROOT, T  # noqa: E402
from sowing_dates import NEED, back_count, heat_table  # noqa: E402

EARLIEST = T("2019-03-01")            # corn sown before this in France is not believable (D-41)
DAYS = pd.date_range("2019-03-01", "2019-06-30", freq="D")
INK, SOFT, GRID = "#0b0b0b", "#52514e", "#e4e3df"
COLOUR = {"low": "#1baf7a", "middle": "#2a78d6", "high": "#eb6834"}
LABEL = {"low": "little heat (160)", "middle": "middle (230)", "high": "much heat (330)"}


def share_point(sow):
    """As in the proposal: one date per field, missing dates counted as not sown."""
    return np.array([(sow <= d).mean() for d in DAYS])


def share_spread(a, b):
    """Each field's sowing date spread evenly over [a, b]; share of fields sown by each day."""
    a, b = a.astype("int64").to_numpy(), b.astype("int64").to_numpy()
    width = np.maximum(b - a, 1)
    return np.array([np.clip((d.value - a) / width, 0, 1).mean() for d in DAYS])


def main():
    est = pd.read_parquet(RES / "sowing_estimates.parquet")
    heat = heat_table()
    res = {"fields": len(est), "earliest_believable": str(EARLIEST.date()), "values": {}, "regions": {}}
    curves = {}
    for n, need in NEED.items():
        mid = est[f"sow_{n}"]
        early = back_count(est.lo.dt.floor("D"), est.patch, heat, need)     # green-up at the start of its interval
        late = back_count(est.hi.dt.floor("D"), est.patch, heat, need)      # ... and at its end
        early, late = pd.Series(early, index=est.index), pd.Series(late, index=est.index)
        bad = mid.isna() | (mid < EARLIEST)
        ok = ~(early.isna() | late.isna() | (early < EARLIEST))
        curves[n] = (share_point(mid), share_spread(early[ok], late[ok]))
        week = pd.Series(curves[n][0], index=DAYS)
        res["values"][n] = {
            "no_date": int(mid.isna().sum()), "before_1_march": int((mid < EARLIEST).sum()),
            "implausible_share": round(float(bad.mean()), 3), "kept_after_spread": int(ok.sum()),
            "top_of_point_curve": round(float(curves[n][0][-1]), 3),
            "biggest_7_day_rise_point": round(float((week - week.shift(7)).max()), 3),
            "biggest_7_day_rise_spread": round(float((pd.Series(curves[n][1]) - pd.Series(curves[n][1]).shift(7)).max()), 3),
            "sown_by_13_april_spread": round(float(curves[n][1][DAYS.get_loc(T("2019-04-13"))]), 3)}
        res["regions"][n] = est.assign(b=bad).groupby("region").b.mean().round(3).to_dict()
    res["fields_per_region"] = est.region.value_counts().to_dict()
    (RES / "figure3_check.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))

    plt.rcParams.update({"font.size": 10, "axes.edgecolor": GRID, "axes.labelcolor": SOFT, "xtick.color": SOFT, "ytick.color": SOFT,
                         "axes.spines.top": False, "axes.spines.right": False})
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.4), constrained_layout=True, sharey=True)
    titles = ("As in the proposal: one date per field, no date = not sown", "After the check: impossible dates out, green-up spread")
    for k, (a, title) in enumerate(zip(ax, titles)):
        for n in NEED:
            y = 100 * curves[n][k]
            a.plot(DAYS, y, color=COLOUR[n], lw=2)
            a.annotate(LABEL[n], (DAYS[-1], y[-1]), xytext=(4, ({"low": -10, "middle": 0, "high": 10} if k else {"low": 6, "middle": -6, "high": 0})[n]),
                       textcoords="offset points", va="center", color=INK, fontsize=9)
        a.scatter([T("2019-04-12")], [16], s=60, color="white", edgecolor=INK, linewidth=1.6, zorder=3)
        a.annotate("Céré'Obs, all France, 9–16 April: 16%", (T("2019-04-12"), 16), xytext=(8, -4), textcoords="offset points",
                   color=SOFT, fontsize=8.5)
        a.grid(axis="y", color=GRID, lw=0.8)
        a.set_title(title, loc="left", color=INK, fontweight="bold", fontsize=10)
        a.set_xlim(DAYS[0], DAYS[-1] + pd.Timedelta(days=28))
        a.xaxis.set_major_locator(matplotlib.dates.MonthLocator())
        a.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("1 %b"))
    ax[0].set_ylabel("corn fields sown (%)")
    ax[0].set_ylim(0, 102)
    fig.savefig(ROOT / "docs/figures/module3_fig3_check.png", dpi=150)


if __name__ == "__main__":
    main()
