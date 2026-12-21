"""Module 1 pilot: which parts of the approach earn their place?  (docs/module1_approach.md)

Artificial gaps: take a clear Sentinel-2 date as the truth, then hide it together with the clear dates
before it, so that its age ("days since the last clear image") copies the ages seen at really cloudy
dates in the same month. Train folds 1-2, calibrate fold 3, evaluate fold 4. Fold 5 is never read.

    .venv/bin/python code/module1_reconstruction/pilot.py          # about 5 minutes on a laptop CPU

Writes outputs/module1/pilot_results.json and outputs/module1/pilot_predictions.parquet.
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor as HGB
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "code" / "data_kit"))
from conformal import MondrianRegressor, conformal_quantile, cqr_scores  # noqa: E402
from cutoff import cutoff, leak_test, load_curves  # noqa: E402

OUT = ROOT / "outputs"
RES = OUT / "module1"
ALPHA = 0.10
PER_FIELD = 5            # artificial gaps per field
EVENT = 0.30             # hindsight event: |NDVI now - last clear NDVI| >= 0.30
MAX_CLOUD = 0.10         # D-18 clear rule used by the Data Kit
DAY = pd.Timedelta(days=1)
BUCKETS, BLAB = [0, 10, 20, 40, 400], ["1-10", "11-20", "21-40", "41+"]

OPTICAL = ["last_ndvi", "last_ndre", "age", "prev_ndvi", "prev_step", "max_ndvi", "min_ndvi", "n_clear"]
CAL = ["doy"]
RADAR_NOW = [f"{v}_{o}_now" for o in ("S1A", "S1D") for v in ("VV", "VH", "ratio")]
RADAR_CHG = [f"{v}_{o}_chg" for o in ("S1A", "S1D") for v in ("VV", "VH", "ratio")]
PAST = OPTICAL + CAL + RADAR_NOW + RADAR_CHG + ["rain3"]
FUTURE = ["next_ndvi", "next_age"] + [f"{v}_{o}_next" for o in ("S1A", "S1D") for v in ("VV", "VH", "ratio")]


def clear_optical(curves):
    s = curves[(curves.sensor == "S2") & (curves.cloud_frac <= MAX_CLOUD) & curves.ndvi.notna()]
    s = s[["patch", "field", "date", "ndvi", "ndre"]].sort_values(["patch", "field", "date"])
    g = s.groupby(["patch", "field"])
    return s.assign(prev_ndvi=g.ndvi.shift(), prev_step=(s.date - g.date.shift()).dt.days,
                    max_ndvi=g.ndvi.cummax(), min_ndvi=g.ndvi.cummin(), n_clear=g.cumcount() + 1)


def radar_means(curves, orbit):
    """Mean of the latest two passes of one orbit, on every pass date (trailing, so past-only)."""
    r = curves[(curves.sensor == orbit) & curves.VV.notna()][["patch", "field", "date", "VV", "VH"]]
    r = r.sort_values(["patch", "field", "date"])
    for v in ("VV", "VH"):
        r[v] = (r[v] + r.groupby(["patch", "field"])[v].shift().fillna(r[v])) / 2
    r["ratio"] = r.VV - r.VH
    return r


def asof(q, table, on, names, direction="backward"):
    """Latest row of `table` dated on/before q[on] (or the next one after it, for the two-sided model)."""
    t = table.rename(columns={**names, "date": "_d"})[["patch", "field", "_d", *names.values()]].sort_values("_d")
    left = q[["patch", "field", on]].assign(_i=np.arange(len(q))).sort_values(on)
    m = pd.merge_asof(left, t, left_on=on, right_on="_d", by=["patch", "field"], direction=direction)
    return m.sort_values("_i").reset_index(drop=True)


def past_features(curves, rain, q):
    """q: patch, field, date (the day to fill), visible (optical dated after this is hidden).
    Optical uses rows dated <= visible, radar rows dated <= date, rain the three days before date (D-28)."""
    q = q.reset_index(drop=True)
    names = {"ndvi": "last_ndvi", "ndre": "last_ndre", **{c: c for c in OPTICAL[3:]}}
    o = asof(q, clear_optical(curves), "visible", names)
    x = o[list(names.values())].copy()
    x["age"] = (q.date - o._d).dt.days
    x["doy"] = (q.date - pd.Timestamp("2018-09-01")).dt.days
    for orb in ("S1A", "S1D"):
        r = radar_means(curves, orb)
        now = asof(q, r, "date", {v: f"{v}_{orb}_now" for v in ("VV", "VH", "ratio")})
        then = asof(q.assign(last=o._d.fillna(q.visible)), r, "last", {v: v for v in ("VV", "VH", "ratio")})
        for v in ("VV", "VH", "ratio"):
            x[f"{v}_{orb}_now"] = now[f"{v}_{orb}_now"]
            x[f"{v}_{orb}_chg"] = now[f"{v}_{orb}_now"] - then[v]
    r3 = rain.sort_values(["patch", "date"])
    r3 = r3.assign(rain3=r3.groupby("patch").rain_mm.transform(lambda s: s.shift().rolling(3, min_periods=1).sum()))  # D-28: up to the day before
    x["rain3"] = q.merge(r3[["patch", "date", "rain3"]], on=["patch", "date"], how="left").rain3.to_numpy()
    return x


def future_features(curves, q):
    """Only for the two-sided yardstick: the next clear image on/after `resume`, and radar after the date."""
    q = q.reset_index(drop=True)
    n = asof(q, clear_optical(curves), "resume", {"ndvi": "next_ndvi"}, "forward")
    x = pd.DataFrame({"next_ndvi": n.next_ndvi, "next_age": (n._d - q.date).dt.days})
    for orb in ("S1A", "S1D"):
        r = asof(q.assign(later=q.date + 12 * DAY), radar_means(curves, orb), "later",
                 {v: f"{v}_{orb}_next" for v in ("VV", "VH", "ratio")})
        x = x.join(r[[f"{v}_{orb}_next" for v in ("VV", "VH", "ratio")]])
    return x


def artificial_gaps(curves, rng):
    """(field, date, visible, resume, truth). Ages before/after are drawn jointly from really cloudy dates."""
    s = curves[curves.sensor == "S2"][["patch", "field", "date", "cloud_frac", "ndvi"]].sort_values(["patch", "field", "date"])
    ok = (s.cloud_frac <= MAX_CLOUD) & s.ndvi.notna()
    g = [s.patch, s.field]
    before = (s.date - s.date.where(ok).groupby(g).ffill()).dt.days
    after = (s.date.where(ok).groupby(g).bfill() - s.date).dt.days
    cloudy = pd.DataFrame({"m": s.date.dt.to_period("M"), "a": before, "b": after})[~ok].dropna()
    t = s[ok & (s.groupby(["patch", "field"]).cumcount() > 0)]
    t = t.sample(frac=1, random_state=0).groupby(["patch", "field"]).head(PER_FIELD).copy()
    t["m"] = t.date.dt.to_period("M")
    t[["a", "b"]] = np.nan
    for m, idx in t.groupby("m").groups.items():
        pool = cloudy[cloudy.m == m][["a", "b"]].to_numpy()
        if len(pool):
            t.loc[idx, ["a", "b"]] = pool[rng.integers(0, len(pool), len(idx))]
    t = t.dropna(subset=["a", "b"])
    c = clear_optical(curves)[["patch", "field", "date"]].assign(v=lambda d: d.date).sort_values("date")
    t["want"] = (t.date - pd.to_timedelta(t.a, unit="D")).astype(c.date.dtype)
    t = pd.merge_asof(t.sort_values("want"), c.rename(columns={"date": "_d"}), left_on="want", right_on="_d",
                      by=["patch", "field"], direction="nearest")
    t = t[t.v < t.date]
    t["resume"] = (t.date + pd.to_timedelta(t.b, unit="D")).astype(c.date.dtype)
    return t.rename(columns={"v": "visible", "ndvi": "truth"})[["patch", "field", "date", "visible", "resume", "truth"]].reset_index(drop=True)


def model(loss="squared_error", q=None):
    return HGB(loss=loss, quantile=q, max_iter=400, learning_rate=0.06, max_leaf_nodes=63, min_samples_leaf=60,
               l2_regularization=1.0, early_stopping=False, random_state=0)


def winkler(y, lo, hi):
    return (hi - lo) + 2 / ALPHA * (np.clip(lo - y, 0, None) + np.clip(y - hi, 0, None))


def patch_ci(d, col, rng, n=500):
    """95% interval of a mean, resampling whole patches (fields in a patch are not independent)."""
    g = d.groupby("patch")[col].agg(["sum", "size"]).to_numpy(float)
    i = rng.integers(0, len(g), (n, len(g)))
    return [round(float(v), 4) for v in np.percentile(g[i, 0].sum(1) / g[i, 1].sum(1), [2.5, 97.5])]


def main():
    rng = np.random.default_rng(0)
    RES.mkdir(parents=True, exist_ok=True)
    cols = ["patch", "field", "crop", "fold", "sensor", "date", "cloud_frac", "ndvi", "ndre", "VV", "VH"]
    curves = load_curves(columns=cols, folds=[1, 2, 3, 4])
    curves["date"] = curves.date.astype("datetime64[ns]")
    rain = pd.read_parquet(OUT / "rain.parquet", columns=["patch", "date", "rain_mm"])
    rain["date"] = pd.to_datetime(rain.date).astype("datetime64[ns]")
    fields = pd.read_parquet(OUT / "fields.parquet", columns=["patch", "field", "crop_name", "fold", "region", "is_permanent"])

    q = artificial_gaps(curves, rng)
    d = pd.concat([q, past_features(curves, rain, q), future_features(curves, q)], axis=1)
    d = d.merge(fields, on=["patch", "field"], how="left")
    d["bucket"] = pd.cut(d.age, BUCKETS, labels=BLAB).astype(str)
    d["event"] = (d.truth - d.last_ndvi).abs() >= EVENT
    tr, ca, te = d.fold <= 2, d.fold == 3, d.fold == 4
    res = {"n": {"train": int(tr.sum()), "calibrate": int(ca.sum()), "evaluate": int(te.sum())},
           "age_median": float(d.age.median()), "event_share": round(float(d[te].event.mean()), 4)}
    print(res, flush=True)

    # ---- the ladder (point estimates)
    d["r0_carry"] = d.last_ndvi
    half = lambda t: t.dt.month * 2 + (t.dt.day > 15)  # noqa: E731
    clear = clear_optical(curves).merge(fields[["patch", "field", "crop_name", "fold"]], on=["patch", "field"])
    clear = clear[clear.fold <= 2]
    curve = clear.groupby([clear.crop_name, half(clear.date)]).ndvi.mean()
    look = lambda t: curve.reindex(pd.MultiIndex.from_arrays([d.crop_name, half(t)])).to_numpy()  # noqa: E731
    d["r1_curve"] = (d.last_ndvi + np.nan_to_num(look(d.date) - look(d.visible))).clip(-0.1, 1)
    sets = {"r2_radar_today": CAL + RADAR_NOW, "r3_optical_only": OPTICAL + CAL, "r3_direct": PAST,
            "r3_no_rain": [c for c in PAST if c != "rain3"], "r4_two_sided": PAST + FUTURE}
    for name, f in sets.items():
        d[name] = model().fit(d.loc[tr, f], d.truth[tr]).predict(d[f])
    d["r3_delta"] = d.last_ndvi + model().fit(d.loc[tr, PAST], (d.truth - d.last_ndvi)[tr]).predict(d[PAST])
    d["r3_delta_optical"] = d.last_ndvi + model().fit(d.loc[tr, OPTICAL + CAL], (d.truth - d.last_ndvi)[tr]).predict(d[OPTICAL + CAL])
    w = d.age / (d.age + d.next_age)
    d["r4_linear"] = (d.last_ndvi * (1 - w) + d.next_ndvi * w).fillna(d.last_ndvi)
    rungs = ["r0_carry", "r1_curve", "r2_radar_today", "r3_optical_only", "r3_delta_optical", "r3_direct", "r3_delta",
             "r3_no_rain", "r4_linear", "r4_two_sided"]
    e = d.loc[te, ["patch", "bucket", "event"]].copy()
    for r in rungs:
        e[r] = (d[r] - d.truth)[te].abs()
    res["mae"] = {r: {"all": round(e[r].mean(), 4), **e.groupby("bucket")[r].mean().round(4).to_dict(),
                      "event": round(e[r][e.event].mean(), 4), "no_event": round(e[r][~e.event].mean(), 4)} for r in rungs}
    for a, b, k in [("r3_delta_optical", "r3_delta", "gain_from_radar"), ("r3_delta", "r4_two_sided", "price_of_past_only"),
                    ("r3_direct", "r3_delta", "gain_from_delta"), ("r0_carry", "r3_delta", "gain_over_carry")]:
        e["_"] = e[a] - e[b]
        res[k] = {"all": round(e._.mean(), 4), "ci95": patch_ci(e, "_", rng), **e.groupby("bucket")._.mean().round(4).to_dict()}
    print(pd.DataFrame(res["mae"]).T.to_string(), flush=True)
    for k in ("gain_from_radar", "price_of_past_only", "gain_from_delta", "gain_over_carry"):
        print(k, res[k])

    # ---- bands around the past-only model
    y = d.truth - d.last_ndvi
    for n, a in (("qlo", ALPHA / 2), ("qhi", 1 - ALPHA / 2)):
        d[n] = d.last_ndvi + model("quantile", a).fit(d.loc[tr, PAST], y[tr]).predict(d[PAST])
    lo, hi = d[["qlo", "qhi"]].min(axis=1), d[["qlo", "qhi"]].max(axis=1)
    d["qlo"], d["qhi"] = lo, hi
    # groups must be known on the day: no crop label, no hindsight event flag
    d["level"] = pd.cut(d.last_ndvi, [-2, 0.35, 0.65, 2], labels=["bare", "mid", "dense"]).astype(str)
    d["season"] = d.date.dt.month.map(lambda m: {12: "win", 1: "win", 2: "win", 3: "spr", 4: "spr", 5: "spr", 6: "sum", 7: "sum", 8: "sum"}.get(m, "aut"))
    chg = d[["VH_S1A_chg", "VH_S1D_chg"]].abs().mean(axis=1)
    cuts = chg[tr].quantile([1 / 3, 2 / 3, 0.9]).to_numpy()
    d["radar_change"] = np.digitize(chg.fillna(-1), cuts).astype(str)
    G = lambda *c: d[list(c)].astype(str).agg("|".join, axis=1)  # noqa: E731
    groups = {"pooled": pd.Series("all", index=d.index), "gap": d.bucket, "gap+region": G("bucket", "region"),
              "gap+stage": G("bucket", "season", "level"), "gap+radar": G("bucket", "radar_change"),
              "gap+stage+region": G("bucket", "season", "level", "region")}
    score = {"abs": (d.truth - d.r3_delta).abs(), "cqr": pd.Series(cqr_scores(d.qlo, d.qhi, d.truth), index=d.index)}
    slices = {"gap": "bucket", "region": "region", "stage": ["season", "level"], "crop": "crop_name", "radar": "radar_change"}
    res["bands"], keep = {}, None
    for kind, s in score.items():
        for gname, g in groups.items():
            m = MondrianRegressor(ALPHA, min_group=100).fit(s[ca], g[ca])
            a, b = m.interval(d.r3_delta[te], g[te]) if kind == "abs" else m.cqr(d.qlo[te], d.qhi[te], g[te])
            t = d.loc[te, ["patch", "truth", "bucket", "region", "season", "level", "crop_name", "radar_change", "event", "age", "r3_delta"]].copy()
            t["lo"], t["hi"] = np.clip(a, -0.2, 1), np.clip(b, -0.2, 1)
            t["in"] = (t.truth >= t.lo) & (t.truth <= t.hi)
            r = {"coverage": t["in"].mean(), "width": (t.hi - t.lo).mean(), "winkler": winkler(t.truth, t.lo, t.hi).mean(),
                 "cover_event": t["in"][t.event].mean(), "cover_no_event": t["in"][~t.event].mean(), "n_groups": int(g.nunique()),
                 "fallback": float(m.fallback(g[te]).mean())}
            for sn, sc in slices.items():
                c = t.groupby(sc)["in"].agg(["mean", "size"])
                c = c[c["size"] >= 200]["mean"]
                r[f"{sn}_min"], r[f"{sn}_max"] = c.min(), c.max()
            res["bands"][f"{kind}:{gname}"] = {k: round(float(v), 4) for k, v in r.items()}
            if (kind, gname) == ("cqr", "gap+region"):
                keep = t
    show = ["coverage", "width", "winkler", "gap_min", "region_min", "region_max", "stage_min", "stage_max", "crop_min", "crop_max", "cover_event", "cover_no_event"]
    print(pd.DataFrame(res["bands"]).T[show].to_string(), flush=True)

    # ---- fill or abstain: does the band know more than "days since last clear"?
    t = keep.assign(err=(keep.truth - keep.r3_delta).abs(), w=keep.hi - keep.lo, rnd=rng.random(len(keep)))
    res["abstain"] = {}
    for rule in ("w", "age", "rnd"):
        o = t.sort_values([rule, "rnd"])
        c = o.err.expanding().mean().to_numpy()
        res["abstain"][rule] = {f"{int(k * 100)}%": round(float(c[int(k * len(c)) - 1]), 4) for k in (0.5, 0.6, 0.7, 0.8, 0.9, 1.0)} | {"aurc": round(float(c.mean()), 4)}
    print(res["abstain"])
    # ---- event-conditional bands: the group is the hypothesis being tested, not a guess made on the day
    # C(x) = all values y whose score passes the threshold of y's OWN class (drop / no event / rise), so each
    # class is calibrated on its own cases and coverage holds inside every class (label-conditional conformal).
    edges = np.round(np.arange(-1.2, 1.2001, 0.05), 2)
    mids = (edges[:-1] + edges[1:]) / 2
    kind = lambda v: np.where(v >= EVENT - 1e-9, "rise", np.where(v <= -EVENT + 1e-9, "drop", "none"))  # noqa: E731
    step = np.clip(np.digitize(y, edges) - 1, 0, len(mids) - 1)
    # forest, not boosting: boosted trees diverge on the rare bins (seen in the first run of this pilot)
    clf = RandomForestClassifier(150, min_samples_leaf=25, max_features=0.4, n_jobs=-1, random_state=0)
    clf.fit(d.loc[tr, PAST], step[tr])
    P = np.zeros((len(d), len(mids)))
    P[:, clf.classes_] = clf.predict_proba(d[PAST])
    P = 0.5 * P + 0.25 * np.roll(P, 1, 1) + 0.25 * np.roll(P, -1, 1)       # light smoothing across bins
    d["p_event"] = P[:, kind(mids) != "none"].sum(1)
    res["event_auc"] = {"model": round(float(roc_auc_score(d.event[te], d.p_event[te])), 4),
                        "age_only": round(float(roc_auc_score(d.event[te], d.age[te])), 4)}
    cls, own = kind(mids), P[np.arange(len(d)), step]
    true_cls = cls[step]
    d["true_class"] = true_cls
    inside = np.abs(mids[None, :] + d.last_ndvi.to_numpy()[:, None] - 0.4) <= 0.6 + 0.025          # NDVI -0.2 to 1
    res["event_bands"] = {}
    ev_alpha = {"pooled": None, "event 90%": 0.10, "event 80%": 0.20, "event 70%": 0.30}
    for name, a_ev in ev_alpha.items():
        s_cal = 1 - own[ca]
        if a_ev is None:
            thr = {c: conformal_quantile(s_cal, ALPHA) for c in ("drop", "none", "rise")}
        else:
            thr = {c: conformal_quantile(s_cal[true_cls[ca] == c], ALPHA if c == "none" else a_ev) for c in ("drop", "none", "rise")}
        keep_bin = (1 - P[te] <= np.array([thr[c] for c in cls])[None, :]) & inside[te]
        cov = (1 - own[te]) <= np.array([thr[c] for c in true_cls[te]])
        n_ev = (keep_bin[:, cls != "none"]).any(1)
        # the kept bins can form two pieces ("still green" or "already harvested"); the hull is the one interval around them
        some = keep_bin.any(1)
        hull = np.where(some, keep_bin.shape[1] - keep_bin[:, ::-1].argmax(1) - keep_bin.argmax(1), 0)
        pieces = (np.diff(keep_bin.astype(int), axis=1, prepend=0) == 1).sum(1)
        res["event_bands"][name] = {
            "coverage": cov.mean(), "width": keep_bin.sum(1).mean() * 0.05, "median_width": float(np.median(keep_bin.sum(1)) * 0.05),
            "hull_width": hull.mean() * 0.05, "in_pieces": (pieces > 1).mean(), "empty": (~some).mean(),
            **{f"cover_{c}": cov[true_cls[te] == c].mean() for c in ("drop", "none", "rise")},
            "flags_possible_event": n_ev.mean(), "flag_when_event": n_ev[true_cls[te] != "none"].mean(),
            "width_unflagged": keep_bin[~n_ev].sum() * 0.05 / max((~n_ev).sum(), 1), "width_flagged": keep_bin[n_ev].sum() * 0.05 / max(n_ev.sum(), 1)}
    res["event_bands"] = {k: {a: round(float(b), 4) for a, b in v.items()} for k, v in res["event_bands"].items()}
    assert res["event_auc"]["model"] > res["event_auc"]["age_only"], "event model is worse than gap age: it did not train"
    print(res["event_auc"]); print(pd.DataFrame(res["event_bands"]).T.to_string(), flush=True)

    # ---- crops: who is under-covered, and would knowing the crop fix it? (oracle: crop is unknown on the day)
    c = keep.groupby("crop_name").agg(n=("in", "size"), cover=("in", "mean"), event=("event", "mean"))
    m = MondrianRegressor(ALPHA, min_group=100).fit(score["cqr"][ca], d.crop_name[ca])
    a, b = m.cqr(d.qlo[te], d.qhi[te], d.crop_name[te])
    c["cover_crop_known"] = pd.Series((d.truth[te] >= a) & (d.truth[te] <= b), index=d.index[te]).groupby(d.crop_name[te]).mean()
    res["crops"] = c.round(4).sort_values("cover").reset_index().to_dict("records")
    print(c.sort_values("cover").round(3).to_string(), flush=True)

    # ---- a region the model has never seen (neither trained nor calibrated on)
    res["new_region"] = {}
    for R in sorted(d.region.unique()):
        row = {}
        for tag, keep_r in (("seen", d.region == d.region), ("unseen", d.region != R)):
            a_tr, a_ca, a_te = tr & keep_r, ca & keep_r, te & (d.region == R)
            f = model().fit(d.loc[a_tr, PAST], y[a_tr]).predict(d.loc[a_te, PAST])
            qs = [model("quantile", v).fit(d.loc[a_tr, PAST], y[a_tr]) for v in (ALPHA / 2, 1 - ALPHA / 2)]
            L, H = (d.last_ndvi + qs[0].predict(d[PAST])), (d.last_ndvi + qs[1].predict(d[PAST]))
            k = conformal_quantile(cqr_scores(L[a_ca], H[a_ca], d.truth[a_ca]), ALPHA)
            row[f"mae_{tag}"] = float((f - y[a_te]).abs().mean())
            row[f"cover_{tag}"] = float(((d.truth >= L - k) & (d.truth <= H + k))[a_te].mean())
        res["new_region"][R] = {k: round(v, 4) for k, v in row.items()}
    print(pd.DataFrame(res["new_region"]).T.to_string(), flush=True)

    # ---- truth exists only on clear days: reweight the evaluation to the months and regions of cloudy days
    s2 = curves[(curves.sensor == "S2") & (curves.fold == 4)].merge(fields[["patch", "field", "region"]], on=["patch", "field"])
    cl = s2[~((s2.cloud_frac <= MAX_CLOUD) & s2.ndvi.notna())]
    key = lambda t: t.region + t.date.dt.strftime("%Y%m")  # noqa: E731
    k_te = key(d[te])
    wt = k_te.map(key(cl).value_counts(normalize=True) / k_te.value_counts(normalize=True)).fillna(0).to_numpy()
    res["cloudy_day_mix"] = {"mae": round(float(np.average(e["r3_delta"], weights=wt)), 4),
                             "coverage": round(float(np.average(keep["in"], weights=wt)), 4),
                             "event_share": round(float(np.average(e["event"], weights=wt)), 4)}
    print("cloudy-day mix", res["cloudy_day_mix"])
    d.loc[te].to_parquet(RES / "pilot_predictions.parquet")

    # ---- leak test on the live pipeline: fill every field of 12 patches on day t
    live = model().fit(d.loc[tr, PAST], y[tr])
    some = curves[curves.patch.isin(sorted(curves[curves.fold == 4].patch.unique())[:12])]
    ids = some[["patch", "field"]].drop_duplicates().reset_index(drop=True)

    def fill(c, day):
        qq = ids.assign(date=day, visible=day)
        x = past_features(c, cutoff(rain, day), qq)
        return pd.DataFrame({"fill": x.last_ndvi + live.predict(x[PAST]), "age": x.age})
    for day in ("2018-12-01", "2019-03-15", "2019-06-15"):
        leak_test(fill, some, pd.Timestamp(day).as_unit("ns"))
    res["leak_test"] = "passed at 2018-12-01, 2019-03-15, 2019-06-15"
    print("leak test", res["leak_test"])
    (RES / "pilot_results.json").write_text(json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    main()
