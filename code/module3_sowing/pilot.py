"""Module 3 pilot: what can radar say, live, about when a field was sown?  (docs/module3_approach.md)

PASTIS-R has no sowing dates. Scoring uses the GREEN-UP date, found in hindsight from clear NDVI: the first clear
date after the bare-soil minimum where NDVI has risen by max(0.1, 20% of the season's amplitude). It is known as an
interval (last clear date before, first clear date after) and only intervals of <= 15 days are scored.
Green-up comes weeks AFTER sowing: it is a deadline and an ordering, never a sowing date.

Folds 1-3 tune and train, fold 4 evaluates. Fold 5 is never read.
    .venv/bin/python code/module3_sowing/pilot.py        # a few minutes on a laptop CPU
Writes outputs/module3/pilot_results.json and outputs/module3/event_study.parquet.
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.ensemble import HistGradientBoostingClassifier as HGC
from sklearn.ensemble import HistGradientBoostingRegressor as HGB
from sklearn.metrics import roc_auc_score

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "code" / "data_kit"))
from cutoff import cutoff, leak_test  # noqa: E402

OUT, RES = ROOT / "outputs", ROOT / "outputs" / "module3"
KEY, ORB, CH = ["patch", "field"], ["S1A", "S1D"], ["VV", "VH", "ratio"]
DAY = pd.Timedelta(days=1)
SEASONS = {"spring": dict(load=("2019-01-01", "2019-08-31"), flag=("2019-03-15", "2019-06-30"), low=("2019-04-01", "2019-07-15"),
                          crops=["Corn"], back=3),
           "autumn": dict(load=("2018-09-01", "2019-03-31"), flag=("2018-10-08", "2018-12-31"), low=("2018-09-01", "2018-12-31"),
                          crops=["Soft winter wheat", "Winter barley", "Winter durum wheat", "Winter triticale"], back=2)}
T = pd.Timestamp


def read(sensors, cols, a, b):
    d = pd.read_parquet(OUT / "curves.parquet", columns=[*KEY, "sensor", "date", *cols],
                        filters=[("sensor", "in", sensors), ("fold", "<=", 4), ("date", ">=", T(a)), ("date", "<=", T(b))])
    d["date"] = d.date.astype("datetime64[ns]")
    d[KEY] = d[KEY].astype("int64")
    return d


def green_up(s2, low):
    """Hindsight label, used for scoring only. One row per field: lo, hi (dates), mid, width."""
    s = s2[(s2.cloud_frac <= 0.10) & s2.ndvi.notna()].sort_values([*KEY, "date"])
    w = s[(s.date >= T(low[0])) & (s.date <= T(low[1]))]
    m = w.loc[w.groupby(KEY).ndvi.idxmin(), [*KEY, "date", "ndvi"]].rename(columns={"date": "d0", "ndvi": "n0"})
    s = s.merge(m, on=KEY)
    s["prev"] = s.groupby(KEY).date.shift()
    s = s[s.date > s.d0]
    s["amp"] = s.groupby(KEY).ndvi.transform("max") - s.n0
    s = s[(s.amp >= 0.3) & (s.ndvi >= s.n0 + np.maximum(0.1, 0.2 * s.amp))]
    g = s.groupby(KEY).first().reset_index()[[*KEY, "prev", "date"]].rename(columns={"prev": "lo", "date": "hi"})
    g["width"] = (g.hi - g.lo).dt.days
    g["mid"] = g.lo + (g.hi - g.lo) / 2
    return g


def relative(r, fields):
    """Subtract, at each pass, the patch median over arable fields (rel) or over permanent fields (perm).
    Both use only values from that same pass, so they are available live and need no crop label."""
    r = r.merge(fields[[*KEY, "is_permanent"]], on=KEY)
    for v in CH:
        for name, sel in (("rel", ~r.is_permanent), ("perm", r.is_permanent)):
            g = r[sel].groupby(["patch", "sensor", "date"])[v].agg(["median", "size"])
            g = g["median"].where(g["size"] >= (5 if name == "rel" else 3)).rename("_m")
            r[f"{v}_{name}"] = r[v] - r[["patch", "sensor", "date"]].merge(g.reset_index(), how="left").set_axis(r.index)["_m"]
    return r.sort_values([*KEY, "sensor", "date"]).reset_index(drop=True)


def jump(r, col, back):
    """Two-pass persistence score. Baseline = mean of the `back` passes before pass k (same orbit).
    Score = min(rise at k, rise at k+1); it is known only at pass k+1, and is dated k+1."""
    g = r.groupby([*KEY, "sensor"], sort=False)[col]
    base = sum(g.shift(i) for i in range(2, back + 2)) / back
    return np.minimum(g.shift(1), r[col]) - base


def cusum(r, col, start, drift=0.5):
    """One-sided CuSum of the rise over the field's own mean before `start` (same orbit)."""
    b = r[r.date < T(start)].groupby([*KEY, "sensor"])[col].mean().rename("_b").reset_index()
    d = (r[col] - r[[*KEY, "sensor"]].merge(b, how="left").set_axis(r.index)["_b"] - drift).fillna(0).where(r.date >= T(start), 0)
    c = d.groupby([r.patch, r.field, r.sensor], sort=False).cumsum()
    return c - c.groupby([r.patch, r.field, r.sensor], sort=False).cummin().clip(upper=0)


def first_flag(r, score, thr, win):
    k = (score >= thr) & (r.date >= T(win[0])) & (r.date <= T(win[1]))
    return r[k].groupby(KEY).date.min().rename("flag").reset_index()


def boot(d, fn, rng, n=300):
    parts = [x for _, x in d.groupby("patch")]
    v = [fn(pd.concat([parts[i] for i in rng.integers(0, len(parts), len(parts))])) for _ in range(n)]
    return [round(float(x), 3) for x in np.nanpercentile(v, [2.5, 97.5])]


def rank_skill(d):
    """Spearman(flag date, green-up date) inside each region, weighted by fields. 0 = flags know nothing about timing."""
    v = [(spearmanr(x.flag.astype("int64"), x.mid.astype("int64"))[0], len(x)) for _, x in d.groupby("region") if len(x) >= 30 and x.flag.nunique() > 1]
    v = [(a, n) for a, n in v if np.isfinite(a)]
    return float(np.average([a for a, _ in v], weights=[n for _, n in v])) if v else np.nan


def chance_skill(d, rng, n=50):
    """Rank skill of flags that know nothing about the field. A flag can only come before its field is green, and that
    alone creates some correlation, so each field gets the date of a random flag in its region that obeys the same limit."""
    out = []
    for _ in range(n):
        f = d.copy()
        for _, i in d.groupby("region").groups.items():
            pool, lim = np.sort(d.flag[i].to_numpy()), d.mid[i].to_numpy()
            k = np.maximum(np.searchsorted(pool, lim, side="right"), 1)
            f.loc[i, "flag"] = pool[(rng.random(len(i)) * k).astype(int)]
        out.append(rank_skill(f))
    return float(np.mean(out))


def patch_skill(d):
    """Same question inside one patch (1.3 km), where climate and calendar are shared."""
    g = d.groupby("patch")
    k = g.flag.transform("size") >= 3
    a = (d.flag - g.flag.transform("mean")).dt.total_seconds()[k]
    b = (d.mid - g.mid.transform("mean")).dt.total_seconds()[k]
    return (float(spearmanr(a, b)[0]), int(k.sum())) if k.sum() >= 50 else (np.nan, int(k.sum()))


def rules(season, cfg, r, rain, gu, fields, rng):
    res, win = {}, cfg["flag"]
    r2 = rain.sort_values(["patch", "date"]).assign(r2=lambda d: d.groupby("patch").rain_mm.transform(lambda s: s.shift().rolling(2, min_periods=1).sum()))
    wet = (r[["patch", "date"]].merge(r2[["patch", "date", "r2"]], how="left").r2 > 5).to_numpy()
    scores = {f"{v} raw": jump(r, v, cfg["back"]) for v in CH}
    scores["VV raw + rain veto"] = scores["VV raw"].where(~wet)
    scores |= {f"{v} vs arable neighbours": jump(r, f"{v}_rel", cfg["back"]) for v in CH}
    scores |= {f"{v} vs permanent fields": jump(r, f"{v}_perm", cfg["back"]) for v in CH}
    if season == "spring":
        scores |= {"CuSum VV raw": cusum(r, "VV", "2019-03-01"), "CuSum VV vs arable neighbours": cusum(r, "VV_rel", "2019-03-01"),
                   "CuSum VH vs arable neighbours": cusum(r, "VH_rel", "2019-03-01")}
    perm, crop = fields[fields.is_permanent], fields[fields.crop_name.isin(cfg["crops"])].merge(gu, on=KEY)
    crop = crop[crop.width <= 15]
    inwin = (r.date >= T(win[0])) & (r.date <= T(win[1]))
    for name, s in scores.items():
        top = s[inwin].groupby([r.patch, r.field]).max().rename("top").reset_index()
        tune = perm[perm.fold <= 3].merge(top, on=KEY).top.dropna()
        thr = float(np.quantile(tune, 0.90))                       # 10% of permanent fields flagged per season
        f = first_flag(r, s, thr, win)
        p = perm[perm.fold == 4].merge(f, how="left", on=KEY)
        c = crop[crop.fold == 4].merge(f, how="left", on=KEY)
        lead = (c.mid - c.flag).dt.days
        hit = c[c.flag.notna()].reset_index(drop=True)
        before = hit[hit.flag <= hit.mid].reset_index(drop=True)      # like for like with the chance level
        ps = patch_skill(before)
        res[name] = {"threshold_db": round(thr, 2), "false_flag_permanent": round(float(p.flag.notna().mean()), 3),
                     "crop_flagged": round(float(c.flag.notna().mean()), 3), "flag_before_green_up": round(float((c.flag < c.lo).mean()), 3),
                     "flag_15_to_60d_before": round(float(lead.between(15, 60).mean()), 3), "median_lead_days": float(lead.median()),
                     "rank_skill": round(rank_skill(hit), 3), "rank_ci": boot(hit, rank_skill, rng), "n": int(len(c)),
                     "skill_before_green_up": round(rank_skill(before), 3), "chance_level": round(chance_skill(before, rng), 3),
                     "skill_inside_patch": round(ps[0], 3), "n_inside_patch": ps[1]}
    print(f"\n== {season}: rules (threshold set so 10% of permanent fields are flagged, folds 1-3; shown: fold 4)")
    print(pd.DataFrame(res).T.drop(columns=["threshold_db"]).to_string(), flush=True)
    return res


def last_ndvi(r, s2):
    """NDVI of the last clear image on or before each radar pass (past-only)."""
    s = s2[(s2.cloud_frac <= 0.10) & s2.ndvi.notna()][[*KEY, "date", "ndvi"]].sort_values("date")
    m = pd.merge_asof(r[[*KEY, "date"]].assign(_i=np.arange(len(r))).sort_values("date"), s, on="date", by=KEY)
    return m.sort_values("_i").ndvi.to_numpy()


def bare_gate(r, s2, gu, fields, win, rng):
    """Only a bare field can be sown. Keep a flag only if the last clear image looked bare; permanent fields then raise
    fewer false flags, so the threshold can drop. Trade-off at 2, 5, 10 and 20% false flags."""
    ndvi, out = last_ndvi(r, s2), {}
    perm = fields[fields.is_permanent]
    crop = fields[fields.crop_name == "Corn"].merge(gu[gu.width <= 15], on=KEY)
    inwin = (r.date >= T(win[0])) & (r.date <= T(win[1]))
    for name, col, gate in (("ratio", "ratio", None), ("ratio + bare", "ratio", 0.45), ("VV", "VV", None), ("VV + bare", "VV", 0.45)):
        s = jump(r, col, 3)
        s = s if gate is None else s.where(ndvi < gate)
        top = s[inwin].groupby([r.patch, r.field]).max().rename("top").reset_index()
        tune = perm[perm.fold <= 3].merge(top, on=KEY, how="left").top.fillna(-99)
        for ff in (0.02, 0.05, 0.10, 0.20):
            f = first_flag(r, s, max(float(np.quantile(tune, 1 - ff)), 0.0), win)
            p, c = perm[perm.fold == 4].merge(f, how="left", on=KEY), crop[crop.fold == 4].merge(f, how="left", on=KEY)
            b = c[c.flag <= c.mid].reset_index(drop=True)
            out[f"{name} @ {ff:.0%}"] = {"false_flag_permanent": p.flag.notna().mean(), "flag_before_green_up": (c.flag < c.lo).mean(),
                                         "flag_15_to_60d_before": (c.mid - c.flag).dt.days.between(15, 60).mean(), "median_lead_days": (c.mid - c.flag).dt.days.median(),
                                         "skill": rank_skill(b), "chance": chance_skill(b, rng, 20)}
    out = {k: {a: round(float(b), 3) for a, b in v.items()} for k, v in out.items()}
    print("\n== spring: bare-field gate, corn, fold 4"), print(pd.DataFrame(out).T.to_string(), flush=True)
    return out


def rain_check(r, rain):
    """Share of passes where the signal jumps by more than 1.5 of its own dry-weather SDs, by rain the day before. Bare corn fields, Mar-May."""
    w = rain.sort_values(["patch", "date"]).assign(wet=lambda d: d.groupby("patch").rain_mm.transform(lambda s: s + s.shift().fillna(0)))
    x = r[(r.date >= T("2019-03-01")) & (r.date <= T("2019-05-31"))]
    d = pd.DataFrame({v: x.groupby([*KEY, "sensor"])[v].diff() for v in CH})
    wet = x[["patch", "date"]].merge(w[["patch", "date", "wet"]], how="left").wet.to_numpy()
    dry = d[wet <= 1].std()
    g = (d > 1.5 * dry).groupby(pd.cut(wet, [-1, 1, 5, 10, 500], labels=["0-1 mm", "1-5 mm", "5-10 mm", ">10 mm"]), observed=True).mean().round(3)
    print("\n== share of passes with an upward jump, by rain on the pass day + day before"), print(g.to_string(), flush=True)
    return g.to_dict("index")


SPRING = ["Corn", "Sunflower", "Soybeans", "Sorghum", "Beet", "Potatoes"]
LAGS = (40, 30, 50)   # assumed days from sowing to green-up (first = main); temperature data would replace this constant


def detector(r, s2, rain, gu, fields, rng, lag, sow=None):
    """Live detector over ALL field types: has this field been sown this spring, as of day t?
    Stand-in label: t >= green-up - lag for spring crops, never for the rest. No crop label in the inputs.
    Scored inside each region and date, so the calendar alone scores 0.5."""
    f = fields[~fields.crop_name.isin(["Spring barley", "Fruits, vegetables, flowers", "Mixed cereal"])].merge(gu, on=KEY, how="left")
    sp = f.crop_name.isin(SPRING)
    f = f[~sp | (f.width <= 15)].sample(frac=0.5, random_state=0)
    f["sow"] = (f.mid - lag * DAY).where(f.crop_name.isin(SPRING)) if sow is None else f[KEY].merge(sow, on=KEY, how="left").sow.to_numpy()
    if sow is not None:                              # heat-based dates exist for corn only
        f = f[~f.crop_name.isin(SPRING) | f.sow.notna()]
    days = pd.to_datetime(["2019-04-01", "2019-04-15", "2019-05-01", "2019-05-15", "2019-06-01"])
    q = pd.concat([f.assign(date=t) for t in days], ignore_index=True)
    q["date"] = q.date.astype("datetime64[ns]")
    x = features(r, s2, rain, q)
    y = (q.sow <= q.date).to_numpy()
    opt = ["doy"] + [a for a in x if a.startswith("opt_")] + ["rain_7", "rain_30"]
    rad = ["doy", "rain_7", "rain_30"] + [a for a in x if a.startswith(tuple(CH))]
    sets = {"calendar only": ["doy"], "optical": opt, "radar": rad, "radar + optical": sorted(set(opt + rad))}
    out = {}
    for split in ("known region", "new region"):
        pr = {n: np.full(len(q), np.nan) for n in sets}
        for R in (q.region.unique() if split == "new region" else [None]):
            tr = (q.fold <= 3) & ((q.region != R) if R else True)
            te = (q.fold == 4) & ((q.region == R) if R else True)
            for n, c in sets.items():
                m = HGC(max_iter=200, learning_rate=0.06, max_leaf_nodes=31, min_samples_leaf=60, early_stopping=False, random_state=0)
                pr[n][te] = m.fit(x.loc[tr, c], y[tr]).predict_proba(x.loc[te, c])[:, 1]
        te = (q.fold == 4).to_numpy()
        e = q.loc[te, ["patch", "region", "date", "crop_name"]].assign(y=y[te], **{n: v[te] for n, v in pr.items()})

        def auc(d, n):
            v = [(roc_auc_score(g.y, g[n]), len(g)) for _, g in d.groupby(["region", "date"]) if 10 <= g.y.sum() <= len(g) - 10]
            return np.average([a for a, _ in v], weights=[b for _, b in v])
        only = e[e.crop_name.isin(SPRING)]
        g = e.groupby(["region", "date"])
        for n in sets:
            out[f"{split}: {n}"] = {"auc_all_fields": auc(e, n), "auc_spring_crops_only": auc(only, n),
                                    "progress_error_pp": float((g[n].mean() - g.y.mean()).abs().mean() * 100)}
        out[f"{split}: gain of radar over optical"] = {"auc_all_fields": auc(e, "radar + optical") - auc(e, "optical"),
                                                       "auc_spring_crops_only": auc(only, "radar + optical") - auc(only, "optical"),
                                                       "ci95_all": boot(e, lambda z: auc(z, "radar + optical") - auc(z, "optical"), rng, 100),
                                                       "ci95_spring_only": boot(only, lambda z: auc(z, "radar + optical") - auc(z, "optical"), rng, 100)}
        err = lambda z, n: float((z.groupby(["region", "date"])[n].mean() - z.groupby(["region", "date"]).y.mean()).abs().mean() * 100)  # noqa: E731
        out[f"{split}: gain of radar over optical"]["optical_minus_radar_progress_error_pp_ci95"] = boot(e, lambda z: err(z, "optical") - err(z, "radar"), rng, 200)
        rest, r1 = e[~e.region.str.startswith("Lower Rhone")], np.random.default_rng(1)   # the region where optical fails most
        for tag, z in (("all regions", e), ("without Lower Rhone", rest)):
            for a, b in (("calendar only", "radar"), ("optical", "radar")):
                out[f"{split}, {tag}: progress error, {a} minus {b}"] = {"pp": err(z, a) - err(z, b), "ci95": boot(z, lambda w: err(w, a) - err(w, b), r1, 200)}
        if split == "new region":
            for R, z in e.groupby("region"):
                out[f"new region: {R}"] = {f"progress_error_pp {n}": err(z, n) for n in sets}
        if split == "new region" and lag == LAGS[0] and sow is None:
            g.agg(truth=("y", "mean"), **{n: (n, "mean") for n in sets}).reset_index().to_parquet(RES / "progress.parquet")
    print(f"\n== live detector, all fields, no crop label, fold 4, assumed sowing = green-up - {lag} days"), print(pd.DataFrame(out).T.to_string(), flush=True)
    return out


def event_study(r, gu, fields, crops):
    """Corn fields that green up EARLY vs LATE in the same region and on the same dates. If radar sees sowing,
    the early group should move first. Reported: mean radar difference by days before the early group's green-up."""
    c = fields[fields.crop_name.isin(crops)].merge(gu[gu.width <= 15], on=KEY)
    q = c.groupby("region").mid.transform(lambda s: s.rank(pct=True))
    c["grp"] = np.where(q <= 1 / 3, "early", np.where(q >= 2 / 3, "late", "mid"))
    x = r.merge(c[[*KEY, "grp", "region"]], on=KEY)
    x["week"] = x.date.dt.to_period("W").dt.start_time
    out = x.groupby(["region", "week", "grp"])[CH + ["VV_rel", "VH_rel"]].mean().reset_index()
    med = c.groupby(["region", "grp"]).mid.median().rename("green_up").reset_index()
    return out.merge(med, on=["region", "grp"])


def features(r, s2, rain, q):
    """Past-only features of each field on day q.date: radar passes <= date, clear optical <= date, rain <= date - 1."""
    q = q.reset_index(drop=True)
    x = pd.DataFrame({"doy": q.date.dt.dayofyear.to_numpy()})
    left = q[[*KEY, "date"]].assign(_i=np.arange(len(q))).sort_values("date")
    for o in ORB:
        s = r[r.sensor == o].sort_values([*KEY, "date"])
        g = s.groupby(KEY, sort=False)
        cols = {}
        for v in [f"{a}{b}" for a in CH for b in ("", "_rel")]:
            cols[f"{v}_{o}_0"] = s[v]
            for k in (1, 2, 4, 8):
                cols[f"{v}_{o}_d{k}"] = s[v] - g[v].shift(k)
            cols[f"{v}_{o}_max"] = s[v] - g[v].cummin()
        t = pd.concat([s[[*KEY, "date"]], pd.DataFrame(cols)], axis=1).sort_values("date")
        m = pd.merge_asof(left, t, on="date", by=KEY).sort_values("_i").reset_index(drop=True)
        x = x.join(m[list(cols)])
    s = s2[(s2.cloud_frac <= 0.10) & s2.ndvi.notna()][[*KEY, "date", "ndvi"]].sort_values([*KEY, "date"])
    g = s.groupby(KEY)
    s = s.assign(prev=g.ndvi.shift(), top=g.ndvi.cummax(), low=g.ndvi.cummin(), seen=s.date).sort_values("date")
    m = pd.merge_asof(left, s, on="date", by=KEY).sort_values("_i").reset_index(drop=True)
    x = x.join(m[["ndvi", "prev", "top", "low"]].add_prefix("opt_")).assign(opt_age=(q.date - m.seen).dt.days)
    w = rain.sort_values(["patch", "date"])
    w = w.assign(rain_7=w.groupby("patch").rain_mm.transform(lambda a: a.shift().rolling(7, min_periods=1).sum()),
                 rain_30=w.groupby("patch").rain_mm.transform(lambda a: a.shift().rolling(30, min_periods=1).sum()))
    return x.join(q[["patch", "date"]].merge(w[["patch", "date", "rain_7", "rain_30"]], how="left")[["rain_7", "rain_30"]])


def learned(r, s2, rain, gu, fields, rng):
    """On day t, for corn not yet green: how many days until green-up? Skill beyond calendar + region = what the
    sensor knows about THIS field. Corn is picked by its label, so this is an upper bound for a live system."""
    c = fields[fields.crop_name == "Corn"].merge(gu[gu.width <= 15], on=KEY)
    days = pd.to_datetime(["2019-04-01", "2019-04-15", "2019-05-01", "2019-05-15", "2019-06-01", "2019-06-10"])
    q = pd.concat([c.assign(date=t) for t in days], ignore_index=True)
    q["date"] = q.date.astype("datetime64[ns]")
    q = q[q.lo >= q.date].reset_index(drop=True)
    x = features(r, s2, rain, q)
    x["region"] = q.region.astype("category").cat.codes
    y = (q.mid - q.date).dt.days.astype(float)
    base = ["doy", "region"]
    opt = [a for a in x if a.startswith("opt_")] + ["rain_7", "rain_30"]
    raw = [a for a in x if a.startswith(tuple(CH)) and "_rel" not in a]
    rel = [a for a in x if "_rel" in a]
    sets = {"calendar + region": base, "+ optical": base + opt, "+ radar": base + raw + rel, "+ radar + optical": base + opt + raw + rel,
            "+ raw radar only": base + raw, "+ neighbour-relative radar only": base + rel}
    tr, te = q.fold <= 3, q.fold == 4
    e = q.loc[te, ["patch", "date"]].copy()
    for n, f in sets.items():
        m = HGB(loss="absolute_error", max_iter=300, learning_rate=0.05, max_leaf_nodes=31, min_samples_leaf=40, early_stopping=False, random_state=0)
        e[n] = (m.fit(x.loc[tr, f], y[tr]).predict(x.loc[te, f]) - y[te]).abs()
    tab = e.groupby("date")[list(sets)].mean().round(2)
    tab["fields"] = e.groupby("date").size()
    print("\n== learned: mean error (days) in 'days until green-up', corn, fold 4"), print(tab.to_string(), flush=True)
    out = {"by_date": {str(k.date()): v for k, v in tab.to_dict("index").items()}}
    for a, b in (("calendar + region", "+ radar"), ("+ optical", "+ radar + optical"), ("+ raw radar only", "+ neighbour-relative radar only")):
        dd = e.assign(g=e[a] - e[b])
        out[f"gain: {a} -> {b}"] = {"days": round(float(dd.g.mean()), 2), "ci95": boot(dd, lambda z: z.g.mean(), rng)}
        print(a, "->", b, out[f"gain: {a} -> {b}"])
    return out


def main():
    rng = np.random.default_rng(0)
    RES.mkdir(parents=True, exist_ok=True)
    fields = pd.read_parquet(OUT / "fields.parquet", columns=[*KEY, "crop_name", "fold", "region", "is_permanent"])
    fields = fields[fields.fold <= 4].astype({"patch": "int64", "field": "int64"})
    rain = pd.read_parquet(OUT / "rain.parquet", columns=["patch", "date", "rain_mm"])
    rain["date"] = rain.date.astype("datetime64[ns]")
    rain["patch"] = rain.patch.astype("int64")
    res = {}
    for season, cfg in SEASONS.items():
        s2 = read(["S2"], ["ndvi", "cloud_frac"], *cfg["load"])
        gu = green_up(s2, cfg["low"])
        r = relative(read(ORB, CH, *cfg["load"]).dropna(subset=["VV"]), fields)
        res[season] = {"rules": rules(season, cfg, r, rain, gu, fields, rng)}
        if season == "spring":
            c = fields[fields.crop_name == "Corn"].merge(gu, on=KEY, how="left")
            res["corn"] = {"fields": len(c), "green_up_found": round(float(c.mid.notna().mean()), 3), "within_15d": int((c.width <= 15).sum()),
                           "sd_days_within_region": round(float(np.sqrt(c[c.width <= 15].groupby("region").mid.apply(lambda s: s.astype("int64").div(86400e9).var()).mean())), 1)}
            print(res["corn"])
            event_study(r, gu, fields, ["Corn"]).to_parquet(RES / "event_study.parquet")
            res["bare_gate"] = bare_gate(r, s2, gu, fields, cfg["flag"], rng)
            res["rain"] = rain_check(r.merge(c.loc[c.mid.notna(), KEY], on=KEY), rain)
            res["detector"] = {f"lag {d}": detector(r, s2, rain, gu, fields, rng, d) for d in LAGS}
            res["learned"] = learned(r, s2, rain, gu, fields, rng)
            # leak test: rule score and features at t must not move when everything after t is scrambled
            ps = sorted(fields[(fields.fold == 4) & (fields.crop_name == "Corn")].patch.unique())[:12]
            small = pd.concat([read(ORB, CH, *cfg["load"]), s2], ignore_index=True)
            small = small[small.patch.isin(ps)].reset_index(drop=True)

            def live(c_all, t):
                c_t = cutoff(c_all, t)
                rr = relative(c_t[c_t.sensor.isin(ORB)].dropna(subset=["VV"]), fields)
                sc = rr.assign(a=jump(rr, "VV_rel", 3), b=cusum(rr, "VV_rel", "2019-03-01")).groupby(KEY)[["a", "b"]].max()
                ids = fields[fields.patch.isin(ps)][KEY].assign(date=T(t).as_unit("ns"))
                return pd.concat([features(rr, c_t[c_t.sensor == "S2"], cutoff(rain, t), ids), sc.reset_index(drop=True)], axis=1)
            for t in ("2019-04-15", "2019-05-15"):
                leak_test(live, small, T(t))
            res["leak_test"] = "passed at 2019-04-15 and 2019-05-15"
            print("leak test", res["leak_test"])
    (RES / "pilot_results.json").write_text(json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    main()
