"""Module 2 pilot, step 4: which repairs work?  (uses the saved probabilities; run pilot_checks.py first)

  F  How many local fields with a known crop repair the promise in a new region?
  G  What does it cost to keep the promise for every crop? (a separate threshold per crop)
  H  Crop answers and group answers for annual crops only (meadow, vines, orchards are easy and stay put)
  I  How big is the 90% set with no satellite data at all, from crop frequencies only?
  J  Which regions fail?

Calibrate on fold 3, check on fold 4. Fold 5 is never read. Adds to outputs/module2/pilot_results.json
"""
import json

import numpy as np
import pandas as pd

import pilot_checks as c
from pilot_checks import ALPHA, CAL, CUTS, EV, G, MODELS, P, TILE, TILES, Y, choose_thr, conformal_quantile, lac_scores, run_rule, sets

ANNUAL = ~np.isin(Y + 1, [1, 8, 16])
rng = np.random.default_rng(0)


def check_F(reps=20):
    out = []
    for m in MODELS:
        for n in (0, 50, 100, 200, 400):
            acc = {k: [] for k in ("cov", "size", "ans_crop", "right_crop", "ans_group", "right_group")}
            worst = {"cov": [], "right_crop": [], "right_group": []}
            for a in TILES:
                px = [P(t, f"no_{a}", m) for t in CUTS]
                e, pool = EV & (TILE == a), np.flatnonzero(CAL & (TILE == a))
                r = {k: [] for k in acc}
                for _ in range(reps if n else 1):
                    cal = np.zeros(len(Y), bool)
                    if n:
                        cal[rng.choice(pool, n, replace=False)] = True
                    else:
                        cal = CAL & (TILE != a)
                    p = px[3]                                              # sets on 1 May
                    S = sets(p[e], conformal_quantile(lac_scores(p[cal], Y[cal]), ALPHA))
                    r["cov"].append(S[np.arange(e.sum()), Y[e]].mean())
                    r["size"].append(S.sum(1).mean())
                    for level in ("crop", "group"):
                        _, an, ri = run_rule(px, local_thr(px, cal, level), level)
                        r["ans_" + level].append(an[e].mean())
                        r["right_" + level].append(ri[e & an].mean() if (e & an).any() else np.nan)
                for k in acc:
                    acc[k].append(np.nanmean(r[k]))
                for k in worst:
                    worst[k].append(np.nanmean(r[k]))
            out.append(dict(model=m, n=n, **{k: np.mean(v) for k, v in acc.items()}, **{"worst_" + k: min(v) for k, v in worst.items()}))
    return out


def local_thr(pt, mask, level):
    """As choose_thr, but works with few fields: needs 10 answered fields to judge a threshold."""
    err = []
    for thr in c.GRID:
        _, a, r = _rule_on(pt, mask, thr, level)
        err.append(1 - r[a].mean() if a.sum() >= 10 else 0)
    bad = np.flatnonzero(np.array(err) > ALPHA)
    return c.GRID[0 if len(bad) == 0 else min(bad[-1] + 1, len(c.GRID) - 1)]


def _rule_on(pt, mask, thr, level):
    q = [p[mask] for p in pt]
    if level == "group":
        q = [np.stack([p[:, G == g].sum(1) for g in range(5)], 1) for p in q]
    yy = (Y if level == "crop" else G[Y])[mask]
    k = c.first_yes([p.max(1) for p in q], thr)
    lab, a = np.stack([p.argmax(1) for p in q]), k >= 0
    r = np.zeros(len(yy), bool)
    r[a] = lab[k[a], np.flatnonzero(a)] == yy[a]
    return k, a, r


def check_G():
    out = []
    for t in CUTS:
        for m in MODELS:
            p = P(t, "all", m)
            s = lac_scores(p[CAL], Y[CAL])
            q = np.array([conformal_quantile(s[Y[CAL] == k], ALPHA) for k in range(18)])
            for name, S in [("one threshold", sets(p, conformal_quantile(s, ALPHA))), ("one per crop", p >= 1 - q)]:
                hit = S[np.arange(len(S)), Y]
                cov = [hit[EV & (Y == k)].mean() for k in range(18)]
                out.append(dict(t=t, model=m, how=name, size=S[EV].sum(1).mean(), coverage=hit[EV].mean(), worst_crop=min(cov),
                                crops_under_80=sum(v < .8 for v in cov), one=(S[EV].sum(1) == 1).mean()))
    return out


def check_H():
    out = []
    for m in MODELS:
        for t in CUTS:
            p, row = P(t, "all", m), dict(model=m, t=t)
            for level in ("crop", "group"):
                _, a, r = run_rule([p], choose_thr([p], CAL & ANNUAL, level), level)     # judged on annual crops only
                e = EV & ANNUAL
                row[level + "_answered"], row[level + "_right"] = a[e].mean(), r[e & a].mean()
            out.append(row)
    return out


def check_I():
    f = np.bincount(Y[CAL], minlength=18) / CAL.sum()
    order = np.argsort(-f)
    k = int(np.searchsorted(np.cumsum(f[order]), 1 - ALPHA) + 1)
    return dict(size=k, coverage=float(np.isin(Y[EV], order[:k]).mean()), top1=float((Y[EV] == order[0]).mean()))


if __name__ == "__main__":
    path = c.RES / "pilot_results.json"
    res = json.loads(path.read_text())
    res.update(c.clean(dict(F=check_F(), G=check_G(), H=check_H(), I=check_I(),
                            J=[dict(t=r["t"], model=r["model"], **r["new_by_region"]) for r in res["B"]])))
    path.write_text(json.dumps(res, indent=1))
    pd.set_option("display.width", 220, "display.max_columns", 30, "display.max_rows", 200)
    for k in "FGHJ":
        print("\n==", k)
        print(pd.DataFrame(res[k]).to_string())
    print("I", res["I"])
    for r in res["D"]:
        if r.get("by_region"):
            print(r["model"], r["rule"], r["level"], r["by_region"])
