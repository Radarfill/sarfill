"""Module 2 pilot, step 5: the old gap groups, and the proposed method put together.  (run after pilot_fixes.py)

  K  Old plan: does a separate threshold per gap group help the 90% set?
  L  Proposed: each field may get up to two locked statements during the season, first its crop GROUP, then its
     CROP. A field counts as wrong if any statement it received is wrong. One threshold is chosen on fold 3 so
     that at most 10% of answered fields are wrong. Judged on fold 4, at home and in an unseen region.

Fold 5 is never read. Adds to outputs/module2/pilot_results.json
"""
import json

import numpy as np
import pandas as pd

import pilot_checks as c
from pilot_checks import ALPHA, CAL, CUTS, EV, G, GRID, MODELS, P, TILE, TILES, Y, conformal_quantile, lac_scores, other, sets

ANNUAL = ~np.isin(Y + 1, [1, 8, 16])


def group_p(p):
    return np.stack([p[:, G == g].sum(1) for g in range(5)], 1)


def check_K():
    out = []
    for t in CUTS[:4]:
        age = pd.read_parquet(c.RES / "probs" / f"{t}_age.parquet").merge(c.f[["patch", "field"]], how="right", on=["patch", "field"]).age
        b = np.asarray(pd.cut(age, c.BUCKETS, labels=c.BLAB).astype(object))
        for m in MODELS:
            p = P(t, "all", m)
            s = lac_scores(p[CAL], Y[CAL])
            one = sets(p, conformal_quantile(s, ALPHA))
            for g in c.BLAB:
                k, e = b[CAL] == g, EV & (b == g)
                if k.sum() < 100 or e.sum() < 100:
                    continue
                S = sets(p, conformal_quantile(s[k], ALPHA))
                row = lambda S: (float(S[np.flatnonzero(e), Y[e]].mean()), float(S[e].sum(1).mean()))
                out.append(dict(t=t, model=m, gap=g, n=int(e.sum()), one_cov=row(one)[0], one_size=row(one)[1], gap_cov=row(S)[0], gap_size=row(S)[1]))
    return out


def ledger(pt, thr, gp=None):
    gp = gp or [group_p(p) for p in pt]
    kc, kg = c.first_yes([p.max(1) for p in pt], thr), c.first_yes([p.max(1) for p in gp], thr)
    n = np.arange(len(Y))
    crop = np.stack([p.argmax(1) for p in pt])[kc, n]
    grp = np.stack([p.argmax(1) for p in gp])[kg, n]
    wrong = ((kc >= 0) & (crop != Y)) | ((kg >= 0) & (grp != G[Y]))
    return kc, kg, wrong


def pick(pt, mask):
    gp = [group_p(p) for p in pt]
    err = []
    for thr in GRID:
        _, kg, w = ledger(pt, thr, gp)
        a = mask & (kg >= 0)
        err.append(w[a].mean() if a.sum() > 50 else 0)
    bad = np.flatnonzero(np.array(err) > ALPHA)
    return GRID[0 if len(bad) == 0 else min(bad[-1] + 1, len(GRID) - 1)]


def score(pt, thr, e):
    kc, kg, w = ledger(pt, thr)
    a = e & (kg >= 0)
    r = dict(thr=thr, right=1 - w[a].mean(), answered=a.sum() / e.sum(), crop_by_end=(kc[e] >= 0).mean())
    an = e & ANNUAL
    for i, t in enumerate(CUTS):
        r[f"group_{t}"], r[f"crop_{t}"] = ((kg[an] >= 0) & (kg[an] <= i)).mean(), ((kc[an] >= 0) & (kc[an] <= i)).mean()
    r["annual_right"] = 1 - w[an & (kg >= 0)].mean()
    return r


def check_L():
    out = []
    for m in MODELS:
        pt = [P(t, "all", m) for t in CUTS]
        out.append(dict(model=m, where="home", cal="home", **score(pt, pick(pt, CAL), EV)))
        for a in TILES:
            px, e = [P(t, f"no_{a}", m) for t in CUTS], EV & (TILE == a)
            out.append(dict(model=m, where=a, cal="other regions", **score(px, pick(px, CAL & (TILE != a)), e)))
            if m in ("forest", "boosting"):
                thr = max(pick([P(t, other(a, b), m) for t in CUTS], CAL & (TILE == b)) for b in TILES if b != a)
                out.append(dict(model=m, where=a, cal="pretend-new", **score(px, thr, e)))
            out.append(dict(model=m, where=a, cal="all local fields", **score(px, pick(px, CAL & (TILE == a)), e)))
    return out


def check_N():
    """The same season-long rule, with the threshold chosen and judged on annual crops only."""
    out = []
    for m in MODELS:
        pt = [P(t, "all", m) for t in CUTS]
        out.append(dict(model=m, where="home", **score(pt, pick(pt, CAL & ANNUAL), EV & ANNUAL)))
        for a in TILES:
            px = [P(t, f"no_{a}", m) for t in CUTS]
            out.append(dict(model=m, where=a, **score(px, pick(px, CAL & ANNUAL & (TILE != a)), EV & ANNUAL & (TILE == a))))
    return out


if __name__ == "__main__":
    path = c.RES / "pilot_results.json"
    res = json.loads(path.read_text())
    res.update(c.clean(dict(K=check_K(), L=check_L(), N=check_N(), gaps=json.loads((c.RES / "pilot_gaps.json").read_text()))))
    path.write_text(json.dumps(res, indent=1))
    pd.set_option("display.width", 250, "display.max_columns", 30, "display.max_rows", 200)
    print(pd.DataFrame(res["K"]).to_string())
    L = pd.DataFrame(res["L"])
    print(L[["model", "where", "cal", "thr", "right", "answered", "crop_by_end", "annual_right", "group_2019-04-01", "crop_2019-04-01", "group_2019-06-01", "crop_2019-06-01", "crop_2019-07-01"]].to_string())
    print(L[L["where"] != "home"].groupby(["model", "cal"])[["right", "answered", "crop_by_end"]].mean().round(3))
    N = pd.DataFrame(res["N"])
    print(N.drop(columns=["annual_right"]).to_string())
