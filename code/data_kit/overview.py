"""Numbers and figures for docs/dataset_overview.md, computed from the Data Kit v2 tables.

    .venv/bin/python code/data_kit/overview.py
Writes outputs/overview_stats.json and outputs/figures/overview_*.png
"""

import json

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from build_tables import MAX_CLOUD  # noqa: E402
from pastis_starter import CLASS_NAMES, GRID, INK, INK_MUTED, OUT, SLOTS  # noqa: E402

FIG = OUT / "figures"
plt.rcParams.update({"font.size": 9, "axes.edgecolor": GRID, "axes.labelcolor": INK_MUTED,
                     "xtick.color": INK_MUTED, "ytick.color": INK_MUTED, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6})
LINE = SLOTS[0]


def main():
    fields = pd.read_parquet(OUT / "fields.parquet")
    gaps = pd.read_parquet(OUT / "gaps.parquet")
    s2 = pd.read_parquet(OUT / "curves.parquet", filters=[("sensor", "==", "S2")],
                         columns=["patch", "field", "crop", "date", "cloud_frac", "ndvi"])
    s1 = pd.read_parquet(OUT / "curves.parquet", filters=[("sensor", "in", ["S1A", "S1D"])],
                         columns=["crop", "sensor", "date", "VV", "VH", "missing_frac"])
    s2 = s2.merge(fields[["patch", "field", "tile"]], on=["patch", "field"])
    s2["obs"] = s2.cloud_frac <= MAX_CLOUD
    st = {}

    # ---- fields
    st["fields"] = len(fields)
    st["area_ha"] = round(fields.area_ha.sum())
    st["eroded_share"] = round(fields.eroded.mean(), 4)
    st["field_size_ha"] = fields.area_ha.describe(percentiles=[.1, .5, .9]).round(2).to_dict()
    cls = fields.groupby(["crop", "crop_name"]).agg(fields=("field", "size"), area_ha=("area_ha", "sum"),
                                                     median_ha=("area_ha", "median")).reset_index()
    cls["share"] = cls.fields / cls.fields.sum()
    folds = fields.pivot_table(index="crop", columns="fold", values="field", aggfunc="size", fill_value=0)
    cls = cls.merge(folds.add_prefix("fold").reset_index(), on="crop")
    st["classes"] = cls.round(4).to_dict("records")
    st["imbalance"] = round(cls.fields.max() / cls.fields.min(), 1)
    st["tiles"] = (fields.groupby(["tile", "region"])
                   .agg(patches=("patch", "nunique"), fields=("field", "size"), area_ha=("area_ha", "sum"),
                        winter_share=("is_winter_crop", "mean"), lon=("lon", "mean"), lat=("lat", "mean"))
                   .round(3).reset_index().to_dict("records"))
    st["folds"] = fields.groupby("fold").agg(patches=("patch", "nunique"), fields=("field", "size")).reset_index().to_dict("records")
    st["winter_fields"] = int(fields.is_winter_crop.sum())
    st["permanent_fields"] = int(fields.is_permanent.sum())

    # ---- S2 observation and clouds
    st["s2_rows"] = len(s2)
    st["s2_observed_share"] = round(s2.obs.mean(), 4)
    per_field = s2.groupby(["patch", "field"]).agg(n_dates=("obs", "size"), n_obs=("obs", "sum"))
    st["s2_dates_per_field"] = per_field.n_dates.describe().round(1).to_dict()
    st["s2_clear_per_field"] = per_field.n_obs.describe(percentiles=[.1, .5, .9]).round(1).to_dict()
    s2["month"] = s2.date.dt.to_period("M").dt.to_timestamp()
    obs_month = s2.groupby(["tile", "month"]).obs.mean().unstack(0)
    st["observed_by_month"] = {str(k.date()): v for k, v in obs_month.round(3).to_dict("index").items()}
    st["observed_by_tile"] = s2.groupby("tile").obs.mean().round(3).to_dict()

    # ---- gaps
    closed = gaps[gaps.open == ""]
    st["gaps"] = len(gaps)
    st["gaps_closed"] = len(closed)
    st["gap_length_days"] = closed.length_days.astype(float).describe(percentiles=[.5, .75, .9, .99]).round(1).to_dict()
    st["gap_share_over_30d"] = round((closed.length_days > 30).mean(), 4)
    st["gap_share_over_60d"] = round((closed.length_days > 60).mean(), 4)
    st["gaps_by_season"] = closed.groupby("season").length_days.agg(["size", "median", "max"]).astype(float).to_dict("index")
    longest = closed.groupby(["patch", "field"]).length_days.max()
    st["longest_gap_per_field_median"] = float(longest.median())

    # ---- radar
    st["s1_rows"] = len(s1)
    st["s1_empty_share"] = round(s1.VV.isna().mean(), 5)
    st["s1_by_sensor"] = s1.groupby("sensor").agg(rows=("VV", "size"), passes=("date", "nunique"),
                                                  first=("date", "min"), last=("date", "max")).astype(str).to_dict("index")
    st["radar_by_crop_db"] = (s1.groupby("crop")[["VV", "VH"]].median().round(1)
                              .rename(index=lambda c: CLASS_NAMES[c]).to_dict("index"))

    (OUT / "overview_stats.json").write_text(json.dumps(st, indent=1, default=str))

    # ---------------------------------------------------------------- figures
    FIG.mkdir(parents=True, exist_ok=True)

    # 1. fields per class (one series -> one colour, direct value labels)
    c = cls.sort_values("fields")
    fig, ax = plt.subplots(figsize=(7, 5), dpi=130)
    ax.barh(c.crop_name, c.fields, color=LINE, height=0.7)
    for y, v in enumerate(c.fields):
        ax.text(v, y, f" {v:,}", va="center", fontsize=8, color=INK)
    ax.set_xlabel("fields kept (D-16)")
    ax.grid(axis="y", visible=False)
    ax.set_title("Fields per crop class", loc="left", color=INK)
    fig.tight_layout()
    fig.savefig(FIG / "overview_classes.png")
    plt.close(fig)

    # 2. share of fields observed per month, one line per tile (4 series: legend + end labels)
    fig, ax = plt.subplots(figsize=(8, 3.6), dpi=130)
    for i, tile in enumerate(obs_month.columns):
        y = obs_month[tile]
        ax.plot(y.index, y.values * 100, color=SLOTS[i], lw=2, marker="o", ms=4, label=tile)
    ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%b %y"))
    ax.set_ylabel("% of field-dates observed")
    ax.set_ylim(0, 100)
    ax.legend(frameon=False, ncol=4, loc="upper left", bbox_to_anchor=(0, 1.13))
    ax.set_title("How often a field is seen clearly by Sentinel-2", loc="left", color=INK, pad=24)
    fig.tight_layout()
    fig.savefig(FIG / "overview_observed_by_month.png")
    plt.close(fig)

    # 3. gap length distribution (one series)
    fig, ax = plt.subplots(figsize=(7, 3.2), dpi=130)
    L = closed.length_days.astype(float)
    ax.hist(L.clip(upper=150), bins=np.arange(0, 155, 5), color=LINE, rwidth=0.85)
    ax.set_xlabel("gap length in days (last clear view to next clear view; 150+ grouped)")
    ax.set_ylabel("gaps")
    ax.axvline(L.median(), color=INK, lw=1)
    ax.text(L.median(), ax.get_ylim()[1] * 0.92, f"  median {L.median():.0f} d", color=INK, fontsize=8)
    ax.set_title("Cloud gaps in field NDVI series", loc="left", color=INK)
    fig.tight_layout()
    fig.savefig(FIG / "overview_gap_lengths.png")
    plt.close(fig)

    # 4. NDVI curves: small multiples, one crop per panel (median + 25-75 % band)
    top = cls.sort_values("fields", ascending=False).crop.head(8).tolist()
    obs = s2[s2.obs & s2.crop.isin(top)].copy()
    obs["half"] = obs.date.dt.to_period("M").dt.to_timestamp() + pd.to_timedelta((obs.date.dt.day > 15) * 15, "D")
    q = obs.groupby(["crop", "half"]).ndvi.quantile([.25, .5, .75]).unstack()
    fig, axes = plt.subplots(2, 4, figsize=(11, 4.6), dpi=130, sharex=True, sharey=True)
    for ax, crop in zip(axes.flat, top):
        d = q.loc[crop]
        ax.fill_between(d.index, d[.25], d[.75], color=LINE, alpha=0.18, lw=0)
        ax.plot(d.index, d[.5], color=LINE, lw=2)
        ax.set_title(CLASS_NAMES[crop], fontsize=9, loc="left", color=INK)
        ax.set_ylim(0, 1)
        ax.tick_params(axis="x", labelrotation=45, labelsize=7)
        ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%b %y"))
        ax.xaxis.set_major_locator(matplotlib.dates.MonthLocator(bymonth=[10, 1, 4, 7]))
    axes[0, 0].set_ylabel("NDVI")
    axes[1, 0].set_ylabel("NDVI")
    fig.suptitle("Clear-sky NDVI by crop: median line, 25-75 % band (8 largest classes)", x=0.01, ha="left",
                 color=INK, fontsize=10)
    fig.tight_layout()
    fig.savefig(FIG / "overview_ndvi_by_crop.png")
    plt.close(fig)
    print(json.dumps({k: st[k] for k in ["fields", "area_ha", "s2_rows", "s1_rows", "gaps", "s2_observed_share"]}))


if __name__ == "__main__":
    main()
