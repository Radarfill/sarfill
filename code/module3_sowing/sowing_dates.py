"""Estimated corn sowing dates: count heat backwards from green-up (research_additions 3.2, decision D-35).

Heat of a day = (Tmax + Tmin)/2 - 10 C, with Tmax capped at 30 and Tmin raised to 10 (Rolle et al. 2022, 10.3390/rs14153712).
Heat needed from sowing to our green-up (NDVI up by 20% of its season range) is NOT known. We assume it falls between the
3 leaf and 6 leaf stage and carry three values, rounded from two US extension tables (converted from F-days):
    low 160 (about 3 leaves), middle 230 (4-5 leaves), high 330 (top of the range for 6 leaves), in C-days.
    Wisconsin (corn.aae.wisc.edu/AA/A016.aspx): V4 197, V6 261. Delaware (udel.edu, Corn Growth Stages): V3 146, V4 214, V5 251, V6 309.
Sowing = latest day whose heat up to green-up reaches the need. Hindsight: for training labels and scoring only, never an input.

    .venv/bin/python code/module3_sowing/sowing_dates.py
Writes outputs/module3/sowing_estimates.parquet and sowing_check.json. Folds 1-4 only.
"""

import json

import numpy as np
import pandas as pd

import pilot as P
from pilot import DAY, KEY, OUT, RES, T

NEED = {"low": 160.0, "middle": 230.0, "high": 330.0}
BASE, TMAX, TMIN = 10.0, 30.0, 10.0


def back_count(green, patch, heat, need):
    """heat: patch x day matrix of cumulative heat. Returns the sowing day for each field."""
    cum, days, row = heat
    g = cum[row.loc[patch].to_numpy(), days.get_indexer(green)]
    out = np.full(len(g), np.datetime64("NaT"), dtype="datetime64[ns]")
    for r in np.unique(patch):
        k = (patch == r).to_numpy()
        i = np.searchsorted(cum[row[r]], g[k] - need, side="right") - 1      # last day with at least `need` still to come
        out[k] = np.where(i >= 0, days.to_numpy()[np.maximum(i, 0)], np.datetime64("NaT"))
    return out


def heat_table():
    """Cumulative daily heat per patch from 1 January 2019 (a count that runs back past that day gives no date)."""
    t = pd.read_parquet(OUT / "temperature.parquet", columns=["patch", "date", "t_min", "t_max"])
    t = t[(t.date >= T("2019-01-01")) & (t.date <= T("2019-09-30"))]
    t["heat"] = ((t.t_max.clip(BASE, TMAX) + t.t_min.clip(TMIN, TMAX)) / 2 - BASE).clip(lower=0)
    m = t.pivot(index="patch", columns="date", values="heat").sort_index(axis=1)
    assert m.notna().all().all()
    return m.to_numpy().cumsum(axis=1), pd.DatetimeIndex(m.columns).as_unit("ns"), pd.Series(np.arange(len(m)), index=m.index)


def estimate(corn):
    heat = heat_table()
    out = corn[[*KEY, "fold", "region", "lo", "hi", "mid"]].copy()
    mid = out.mid.dt.floor("D")
    for n, need in NEED.items():
        out[f"sow_{n}"] = back_count(mid, out.patch, heat, need)
    out["sow_earliest"] = back_count(out.lo.dt.floor("D"), out.patch, heat, NEED["high"])
    out["sow_latest"] = back_count(out.hi.dt.floor("D"), out.patch, heat, NEED["low"])
    return out


def main():
    rng = np.random.default_rng(0)
    cfg = P.SEASONS["spring"]
    fields = pd.read_parquet(OUT / "fields.parquet", columns=[*KEY, "crop_name", "fold", "region", "is_permanent"])
    fields = fields[fields.fold <= 4].astype({"patch": "int64", "field": "int64"})
    s2 = P.read(["S2"], ["ndvi", "cloud_frac"], *cfg["load"])
    gu = P.green_up(s2, cfg["low"])
    corn = fields[fields.crop_name == "Corn"].merge(gu[gu.width <= 15], on=KEY)
    est = estimate(corn)
    est.to_parquet(RES / "sowing_estimates.parquet", index=False)
    res = {"fields": len(est), "missing": {n: int(est[f"sow_{n}"].isna().sum()) for n in NEED}}
    print("median sowing date"), print(est.groupby("region")[["mid", *[f"sow_{n}" for n in NEED]]].median().apply(lambda c: c.dt.strftime("%d %b")).to_string())
    res["median"] = {n: str(est[f"sow_{n}"].median().date()) for n in NEED}
    res["days_sowing_to_green_up"] = {n: round(float(((est.mid - est[f"sow_{n}"]) / DAY).median()), 1) for n in NEED}
    res["sown_by_13_april"] = {n: round(float((est[f"sow_{n}"] <= T("2019-04-13")).mean()), 3) for n in NEED}
    res["full_range_days"] = round(float(((est.sow_latest - est.sow_earliest) / DAY).median()), 1)
    res["order_low_vs_high"] = round(float(est.sow_low.astype("int64").corr(est.sow_high.astype("int64"), method="spearman")), 3)

    rain = pd.read_parquet(OUT / "rain.parquet", columns=["patch", "date", "rain_mm"]).astype({"patch": "int64"})
    rain["date"] = rain.date.astype("datetime64[ns]")
    r = P.relative(P.read(P.ORB, P.CH, *cfg["load"]).dropna(subset=["VV"]), fields)
    # rules: days between the flag and the estimated sowing date, fold 4 (threshold: 10% of permanent fields, folds 1-3)
    perm = fields[fields.is_permanent & (fields.fold <= 3)]
    e4, win, res["rules"] = est[est.fold == 4], cfg["flag"], {}
    inwin = (r.date >= T(win[0])) & (r.date <= T(win[1]))
    for name, col in (("VV rises", "VV"), ("VV/VH ratio rises", "ratio")):
        s = P.jump(r, col, cfg["back"])
        top = s[inwin].groupby([r.patch, r.field]).max().rename("top").reset_index()
        f = P.first_flag(r, s, float(np.quantile(perm.merge(top, on=KEY).top.dropna(), 0.90)), win)
        for n in NEED:
            c = e4.merge(f, on=KEY, how="left").dropna(subset=[f"sow_{n}"])
            d = (c.flag - c[f"sow_{n}"]) / DAY
            g = c.groupby("region")[f"sow_{n}"].transform("median")
            res["rules"][f"{name} | {n}"] = {"median_days_after_sowing": float(d.median()), "flagged_within_15d": round(float((d.abs() <= 15).mean()), 3),
                                             "of_flagged_within_15d": round(float((d.abs() <= 15).sum() / d.notna().sum()), 3),
                                             "region_median_date_within_15d": round(float(((g - c[f"sow_{n}"]).abs() <= 15 * DAY).mean()), 3), "n": len(c)}
    print(pd.DataFrame(res["rules"]).T.to_string())
    res["detector"] = {}
    for n in NEED:
        print(f"\n#### heat need: {n}")
        res["detector"][n] = P.detector(r, s2, rain, gu, fields, rng, 40, est[[*KEY, f"sow_{n}"]].rename(columns={f"sow_{n}": "sow"}))
    (RES / "sowing_check.json").write_text(json.dumps(res, indent=1, default=float))
    print({k: v for k, v in res.items() if k not in ("rules", "detector")})


if __name__ == "__main__":
    main()
