"""Module 1 pilot, explanations: WHY this NDVI, WHY this wide a band, WHY a hidden change is suspected?

Inputs overlap (radar, season and greenness move together), so single-input SHAP values can mislead (Aas et al. 2021).
We explain five GROUPS of inputs with exact Shapley values, and "leaving a group out" means a model trained without it,
not a model fed made-up values. 2^5 = 32 models per question. Three questions are explained for every case:
    value  the NDVI estimate                    width  the width of the 90% conformal band (Idrissi et al. 2025)
    event  the chance that a big change (|dNDVI| >= 0.3) is hidden
Explanations use only the day's past-only features; the truth is used afterwards, to check them.

Same artificial gaps and folds as pilot.py: train 1-2, calibrate 3, evaluate 4. Fold 5 is never read.
    .venv/bin/python code/module1_reconstruction/pilot_xai.py        # about half an hour on a laptop CPU
Writes outputs/module1/xai_results.json and xai_cases.parquet.
"""

import json
from itertools import combinations
from math import factorial

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

import pilot as P
from pilot import ALPHA, BLAB, BUCKETS, EVENT, OUT, RES

GROUPS = {"greenness": [c for c in P.OPTICAL if c != "age"], "days": ["age"], "season": P.CAL,
          "radar": P.RADAR_NOW + P.RADAR_CHG, "rain": ["rain3"]}
N = list(GROUPS)
SETS = [frozenset(c) for k in range(len(N) + 1) for c in combinations(N, k)]


def shapley(v):
    """Exact Shapley values from v[S] (one number or one array per set of groups)."""
    n, out = len(N), {}
    for g in N:
        out[g] = sum(factorial(len(S)) * factorial(n - len(S) - 1) / factorial(n) * (v[S | {g}] - v[S]) for S in SETS if g not in S)
    return out


def cols(S):
    return [c for g in N if g in S for c in GROUPS[g]]


def fit_value(x, y, tr, S, loss="squared_error", q=None):
    """Prediction for every row from a model that has only ever seen the groups in S."""
    if not S:
        return np.full(len(x), np.quantile(y[tr], q) if q else y[tr].mean())
    return P.model(loss, q).fit(x.loc[tr, cols(S)], y[tr]).predict(x[cols(S)])


def why_wide(t):
    """Almost every group NARROWS the band, so the reason a band is wide is the group that narrowed it less than it
    usually does: part minus its average over all cases. Adds columns why_<group> and width_reason to t."""
    W = np.column_stack([t[f"width_{g}"] - t[f"width_{g}"].mean() for g in N])
    for i, g in enumerate(N):
        t[f"why_{g}"] = W[:, i]
    t["width_reason"] = np.array(N)[W.argmax(1)]
    wide = t.width >= t.width.quantile(0.8)
    level = pd.cut(t.last_ndvi, [-2, 0.35, 0.65, 2], labels=["bare", "mid", "dense"]).astype(str)
    return {"main_reason_widest_20%": t[wide].width_reason.value_counts(normalize=True).round(3).to_dict(),
            "extra_width_widest_20%": {g: round(float(t.loc[wide, f"why_{g}"].mean()), 4) for g in N},
            "extra_width_total": round(float(t.width[wide].mean() - t.width.mean()), 4),
            "mean_width": t.width.groupby(level).mean().round(3).to_dict(), "share_refused": wide.groupby(level).mean().round(3).to_dict(),
            "error_when_reason_is": t[wide].assign(e=(t.truth - t.fill).abs()).groupby("width_reason").e.mean().round(4).to_dict()}


def main():
    rng = np.random.default_rng(0)
    c = P.load_curves(columns=["patch", "field", "crop", "fold", "sensor", "date", "cloud_frac", "ndvi", "ndre", "VV", "VH"], folds=[1, 2, 3, 4])
    c["date"] = c.date.astype("datetime64[ns]")
    r = pd.read_parquet(OUT / "rain.parquet", columns=["patch", "date", "rain_mm"])
    r["date"] = pd.to_datetime(r.date).astype("datetime64[ns]")
    q = P.artificial_gaps(c, np.random.default_rng(0))
    d = pd.concat([q, P.past_features(c, r, q)], axis=1)
    d = d.merge(pd.read_parquet(OUT / "fields.parquet", columns=["patch", "field", "fold", "crop_name", "region"]), on=["patch", "field"], how="left")
    del c
    y = d.truth.to_numpy()
    dy = d.truth - d.last_ndvi
    k3 = np.where(dy >= EVENT, 2, np.where(dy <= -EVENT, 0, 1))
    tr, ca, te = [m.to_numpy() for m in (d.fold <= 2, d.fold == 3, d.fold == 4)]
    half = [(d.fold == 1).to_numpy(), (d.fold == 2).to_numpy()]
    val, wid, ev, cov, stab = {}, {}, {}, {}, [{}, {}]
    for i, S in enumerate(SETS):
        val[S] = fit_value(d, y, tr, S)[te]
        a, b = (fit_value(d, y, tr, S, "quantile", v) for v in (ALPHA / 2, 1 - ALPHA / 2))
        lo, hi = np.minimum(a, b), np.maximum(a, b)
        k = P.conformal_quantile(np.maximum(lo[ca] - y[ca], y[ca] - hi[ca]), ALPHA)
        L, H = np.clip(lo[te] - k, -0.2, 1), np.clip(hi[te] + k, -0.2, 1)
        wid[S], cov[S] = H - L, float(((y[te] >= L) & (y[te] <= H)).mean())
        if S:
            m = RandomForestClassifier(150, min_samples_leaf=25, max_features=0.4, n_jobs=-1, random_state=0).fit(d.loc[tr, cols(S)], k3[tr])
            ev[S] = 1 - m.predict_proba(d.loc[te, cols(S)])[:, list(m.classes_).index(1)]
        else:
            ev[S] = np.full(te.sum(), (k3[tr] != 1).mean())
        for j in (0, 1):
            stab[j][S] = fit_value(d, y, half[j], S)[te]
        print(i + 1, "/", len(SETS), "+".join(S) or "(nothing)", f"MAE {np.abs(val[S] - y[te]).mean():.4f} width {wid[S].mean():.3f} coverage {cov[S]:.3f}", flush=True)

    t = d[te].reset_index(drop=True)
    t["bucket"], t["event"] = pd.cut(t.age, BUCKETS, labels=BLAB).astype(str), k3[te] != 1
    t["kind"] = np.array(["drop", "none", "rise"])[k3[te]]
    full, none = frozenset(N), frozenset()
    t["fill"], t["width"], t["p_event"], t["no_radar"] = val[full], wid[full], ev[full], val[full - {"radar"}]
    for tag, v in (("value", val), ("width", wid), ("event", ev)):
        ph = shapley(v)
        for g in N:
            t[f"{tag}_{g}"] = ph[g]
        assert np.allclose(sum(ph.values()), v[full] - v[none]), tag                # the parts add up to the whole
    err = {S: np.abs(val[S] - y[te]) for S in SETS}
    for g, x in shapley(err).items():
        t[f"err_{g}"] = -x                                                          # error removed by this group
    res = {"n": len(t), "mae_full": float(err[full].mean()), "mae_nothing": float(err[none].mean()), "coverage_full": cov[full],
           "width_nothing": float(wid[none].mean()), "width_full": float(wid[full].mean())}

    # 1. what matters overall, and by gap length / kind of hidden change
    by = {"all": pd.Series(True, index=t.index), **{b: t.bucket == b for b in BLAB}, **{f"hidden {k}": t.kind == k for k in ("drop", "none", "rise")}}
    for tag, f in (("error_removed", lambda z, g: z[f"err_{g}"].mean()), ("size_of_push", lambda z, g: z[f"value_{g}"].abs().mean()),
                   ("width_added", lambda z, g: z[f"width_{g}"].mean()), ("event_added", lambda z, g: z[f"event_{g}"].mean())):
        res[tag] = {b: {g: round(float(f(t[m], g)), 4) for g in N} for b, m in by.items()}
        print("\n", tag), print(pd.DataFrame(res[tag]).T.to_string(), flush=True)
    res["error_removed_ci"] = {g: P.patch_ci(t, f"err_{g}", rng) for g in N}

    # 2. why is this band wide?
    res["why_wide"] = why_wide(t)
    print(json.dumps(res["why_wide"], indent=1))

    # 3. can the radar reason be trusted? when radar pushes the estimate up/down, was the truth really on that side?
    push = t.fill - t.no_radar                                                      # what radar changed, last of all
    need = t.truth - t.no_radar
    t["right"] = (np.sign(push) == np.sign(need)).astype(float)
    t["helped"] = (np.abs(need) - np.abs(t.truth - t.fill))
    sz = pd.cut(push.abs(), [-1, 0.02, 0.05, 0.10, 0.20, 2], labels=["<0.02", "0.02-0.05", "0.05-0.10", "0.10-0.20", ">0.20"]).astype(str)
    res["radar_reason"] = {s: {"share": round(float((sz == s).mean()), 4), "right_direction": round(float(t.right[sz == s].mean()), 3),
                               "ci95": P.patch_ci(t[sz == s], "right", rng), "error_removed": round(float(t.helped[sz == s].mean()), 4)} for s in ["<0.02", "0.02-0.05", "0.05-0.10", "0.10-0.20", ">0.20"]}
    print(pd.DataFrame(res["radar_reason"]).T.to_string())

    # 4. is the radar reason physically sensible? push by radar against the radar change since the last clear image
    vh, ra = t[["VH_S1A_chg", "VH_S1D_chg"]].mean(axis=1), t[["ratio_S1A_chg", "ratio_S1D_chg"]].mean(axis=1)
    long = t.age > 20
    res["physics"] = {n: {str(b): round(float(x), 4) for b, x in t[long].groupby(pd.cut(s[long], [-99, -3, -1, 1, 3, 99]), observed=True).value_radar.mean().items()}
                      for n, s in (("VH change (dB)", vh), ("VV-VH change (dB)", ra))}
    print(res["physics"])

    # 5. do two models trained on different fields give the same reasons?
    a, b = (np.column_stack([shapley(s)[g] for g in N]) for s in stab)
    top_a, top_b = np.abs(a).argmax(1), np.abs(b).argmax(1)
    big = np.abs(np.column_stack([t[f"value_{g}"] for g in N])).max(1) >= 0.10
    res["stability"] = {"same_top_reason": round(float((top_a == top_b).mean()), 3), "same_top_reason_when_push_over_0.10": round(float((top_a == top_b)[big].mean()), 3),
                        "correlation_by_group": {g: round(float(np.corrcoef(a[:, i], b[:, i])[0, 1]), 3) for i, g in enumerate(N)},
                        "chance_same_top": round(float(sum((top_a == i).mean() * (top_b == i).mean() for i in range(len(N)))), 3)}
    print(res["stability"])
    t.to_parquet(RES / "xai_cases.parquet", index=False)
    (RES / "xai_results.json").write_text(json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    main()
