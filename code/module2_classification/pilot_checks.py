"""Module 2 pilot, step 2: test the plan's weak points with the saved probabilities (see pilot.py).

  A  Does the "best" classifier stay best in an unseen region?  (paired, whole patches resampled)
  B  Does the 90% promise of a crop set hold per crop, in a new region, and for one-crop answers?
  C  Is the plain gap-group comparison fair?  (same fields with and without their recent clear images)
  D  First-day-we-are-sure rule: how often is it right, at home and in a new region?
  E  Does answering with a crop GROUP help, and does calibrating on a "pretend new" region help?

Calibrate on fold 3, check on fold 4. Fold 5 is never read.
    .venv/bin/python code/module2_classification/pilot_checks.py
Writes outputs/module2/pilot_results.json
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import f1_score

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "code" / "data_kit"))
from conformal import conformal_quantile, lac_scores  # noqa: E402

RES = ROOT / "outputs" / "module2"
CUTS = ["2018-12-01", "2019-02-01", "2019-04-01", "2019-05-01", "2019-06-01", "2019-07-01", "2019-09-01"]
MODELS = ["linear", "forest", "boosting", "network"]
ALPHA = 0.10
GROUPS = {"grassland and fodder": [1, 14], "winter cereal": [2, 4, 10, 11, 17], "rapeseed": [5],
          "spring and summer crop": [3, 6, 7, 9, 12, 13, 15, 18], "vines and orchards": [8, 16]}
G = np.zeros(18, int)
for k, (_, v) in enumerate(GROUPS.items()):
    G[np.array(v) - 1] = k
BUCKETS, BLAB = [-1, 10, 20, 40, 400], ["0-10", "11-20", "21-40", "41+"]

f = pd.read_parquet(RES / "pilot_fields.parquet")
f = f[f.fold >= 3].reset_index(drop=True)
Y = f.crop.to_numpy() - 1
CAL, EV = (f.fold == 3).to_numpy(), (f.fold == 4).to_numpy()
TILE, PATCH = f.tile.to_numpy(), f.patch.to_numpy()
TILES = sorted(set(TILE))
_cache = {}


def P(t, s, m, key="p"):
    k = (t, s, m, key)
    if k not in _cache:
        _cache[k] = np.load(RES / "probs" / f"{t}_{s}_{m}.npz")[key].astype("float64")
    return _cache[k]


def other(a, b):
    return f"no_{a}_{b}" if a < b else f"no_{b}_{a}"


def macro(y, yhat, keep=None):
    labels = np.flatnonzero(np.bincount(y, minlength=18) >= 20) if keep is None else keep
    return f1_score(y, yhat, labels=labels, average="macro", zero_division=0)


def unseen_probs(t, m):
    """Probabilities for every field from the model that never saw that field's region."""
    out = np.zeros((len(f), 18))
    for a in TILES:
        out[TILE == a] = P(t, f"no_{a}", m)[TILE == a]
    return out


def region_macro(y, yh, tile):
    return np.mean([macro(y[tile == a], yh[tile == a]) for a in TILES])


def boot(fn, B=200, seed=0):
    """Resample whole patches (fields in one patch are not independent)."""
    rng = np.random.default_rng(seed)
    ix = np.flatnonzero(EV)
    by = pd.Series(ix).groupby(PATCH[ix]).apply(np.array).tolist()
    return np.array([fn(np.concatenate([by[i] for i in rng.integers(len(by), size=len(by))])) for _ in range(B)])


def check_A():
    out = []
    for t in CUTS:
        for where, get in [("home", lambda m: P(t, "all", m)), ("new region", lambda m: unseen_probs(t, m))]:
            yh = {m: get(m).argmax(1) for m in MODELS}
            score = {m: region_macro(Y[EV], yh[m][EV], TILE[EV]) for m in MODELS}
            order = sorted(score, key=score.get, reverse=True)
            b = boot(lambda i: [region_macro(Y[i], yh[m][i], TILE[i]) for m in order[:2]], B=100)
            d = b[:, 0] - b[:, 1]
            out.append(dict(t=t, where=where, **{k: round(v, 3) for k, v in score.items()}, best=order[0], second=order[1],
                            gap=round(score[order[0]] - score[order[1]], 3), lo=round(np.quantile(d, .025), 3),
                            hi=round(np.quantile(d, .975), 3)))
    return out


def sets(p, q):
    return p >= 1 - q


def check_B():
    out, per_crop = [], []
    for t in CUTS:
        for m in MODELS:
            p = P(t, "all", m)
            q = conformal_quantile(lac_scores(p[CAL], Y[CAL]), ALPHA)
            S = sets(p, q)
            hit = S[np.arange(len(S)), Y]
            one = S.sum(1) == 1
            # new region: model and calibration never saw region a
            cov_new, cov_pre, size_pre, size_new = {}, {}, {}, {}
            for a in TILES:
                pa = P(t, f"no_{a}", m)
                c, e = CAL & (TILE != a), EV & (TILE == a)
                qa = conformal_quantile(lac_scores(pa[c], Y[c]), ALPHA)
                Sa = sets(pa[e], qa)
                cov_new[a], size_new[a] = Sa[np.arange(e.sum()), Y[e]].mean(), Sa.sum(1).mean()
                if m in ("forest", "boosting"):         # pretend-new calibration: worst of the three source regions
                    qs = []
                    for b in TILES:
                        if b == a:
                            continue
                        cb = CAL & (TILE == b)
                        qs.append(conformal_quantile(lac_scores(P(t, other(a, b), m)[cb], Y[cb]), ALPHA))
                    Sp = sets(pa[e], max(qs))
                    cov_pre[a], size_pre[a] = Sp[np.arange(e.sum()), Y[e]].mean(), Sp.sum(1).mean()
            crop = {int(c) + 1: float(hit[EV & (Y == c)].mean()) for c in range(18)}
            per_crop.append(dict(t=t, model=m, crops=crop))
            out.append(dict(t=t, model=m, coverage=hit[EV].mean(), size=S[EV].sum(1).mean(), one=one[EV].mean(),
                            one_right=hit[EV & one].mean(), worst_crop=min(crop.values()),
                            crops_under_80=sum(v < .8 for v in crop.values()),
                            new_cov=np.mean(list(cov_new.values())), new_worst=min(cov_new.values()),
                            new_by_region=cov_new, new_size=np.mean(list(size_new.values())),
                            pre_cov=np.mean(list(cov_pre.values())) if cov_pre else None,
                            pre_worst=min(cov_pre.values()) if cov_pre else None, pre_by_region=cov_pre or None,
                            pre_size=np.mean(list(size_pre.values())) if cov_pre else None))
    return out, per_crop


def check_C():
    """Naive: compare fields with a long gap against fields with a short gap. Fair: hide the recent images
    of the SAME fields (those with a clear image in the last 10 days)."""
    out = []
    for t in CUTS:
        age = pd.read_parquet(RES / "probs" / f"{t}_age.parquet").merge(f[["patch", "field"]], how="right",
                                                                         on=["patch", "field"]).age.to_numpy()
        b = np.asarray(pd.cut(age, BUCKETS, labels=BLAB).astype(object))
        for m in MODELS:
            ok = P(t, "all", m).argmax(1) == Y
            okh = P(t, "all", m, "p_hidden").argmax(1) == Y
            short = EV & np.isin(b, ["0-10", "11-20"])
            long = EV & np.isin(b, ["21-40", "41+"])
            r = dict(t=t, model=m, n_short=int(short.sum()), n_long=int(long.sum()),
                     acc_short=ok[short].mean() if short.any() else None, acc_long=ok[long].mean() if long.any() else None,
                     fair_before=ok[short].mean() if short.any() else None, fair_after=okh[short].mean() if short.any() else None)
            out.append(r)
    return out


def first_yes(conf_by_t, thr):
    """Index of the first cut-off with confidence >= thr, or -1 (never answered)."""
    hit = np.stack([c >= thr for c in conf_by_t])
    return np.where(hit.any(0), hit.argmax(0), -1)


def run_rule(pt, thr, level="crop"):
    """Answer once, on the first date we are sure enough, and never change it."""
    if level == "group":
        pt = [np.stack([p[:, G == g].sum(1) for g in range(len(GROUPS))], 1) for p in pt]
    yy = Y if level == "crop" else G[Y]
    k = first_yes([p.max(1) for p in pt], thr)
    lab = np.stack([p.argmax(1) for p in pt])
    ans = k >= 0
    right = np.zeros(len(yy), bool)
    right[ans] = lab[k[ans], np.flatnonzero(ans)] == yy[ans]
    return k, ans, right


GRID = np.r_[np.arange(.40, .99, .01), .99, .995]


def choose_thr(pt, mask, level, target=ALPHA):
    """Smallest threshold whose error among answered calibration fields is <= target for it and all stricter ones."""
    err = []
    for thr in GRID:
        _, a, r = run_rule(pt, thr, level)
        s = a & mask
        err.append(1 - r[s].mean() if s.sum() > 50 else 0)
    bad = np.flatnonzero(np.array(err) > target)
    i = 0 if len(bad) == 0 else min(bad[-1] + 1, len(GRID) - 1)
    return GRID[i]


def check_D():
    out, days = [], pd.to_datetime(CUTS)
    for m in MODELS:
        pt = [P(t, "all", m) for t in CUTS]
        # (1) the old plan: first date on which the 90% set is a single crop
        S = []
        for p in pt:
            S.append(sets(p, conformal_quantile(lac_scores(p[CAL], Y[CAL]), ALPHA)))
        one = np.stack([s.sum(1) == 1 for s in S])
        k = np.where(one.any(0), one.argmax(0), -1)
        a = k >= 0
        lab = np.stack([s.argmax(1) for s in S])
        r = np.zeros(len(Y), bool)
        r[a] = lab[k[a], np.flatnonzero(a)] == Y[a]
        out.append(dict(model=m, rule="old plan: first single-crop set", where="home", level="crop",
                        answered=a[EV].mean(), right=r[EV & a].mean()))
        for level in ("crop", "group"):
            thr = choose_thr(pt, CAL, level)
            k, a, r = run_rule(pt, thr, level)
            med = str(days[int(np.median(k[EV & a]))].date()) if (EV & a).any() else None
            out.append(dict(model=m, rule="calibrated first answer", where="home", level=level, thr=thr,
                            answered=a[EV].mean(), right=r[EV & a].mean(), median_date=med))
            R = {"home calibration": [], "pretend-new calibration": []}
            for x in TILES:
                px = [P(t, f"no_{x}", m) for t in CUTS]
                e = EV & (TILE == x)
                th = {"home calibration": choose_thr(px, CAL & (TILE != x), level)}
                if m in ("forest", "boosting"):
                    th["pretend-new calibration"] = max(choose_thr([P(t, other(x, b), m) for t in CUTS], CAL & (TILE == b), level)
                                                        for b in TILES if b != x)
                for name, v in th.items():
                    k, a, r = run_rule(px, v, level)
                    R[name].append((x, a[e].mean(), r[e & a].mean(), float(v)))
            for name, v in R.items():
                if v:
                    out.append(dict(model=m, rule=name, where="new region", level=level,
                                    answered=np.mean([i[1] for i in v]), right=np.mean([i[2] for i in v]),
                                    worst=min(i[2] for i in v), by_region={i[0]: (i[1], i[2], i[3]) for i in v}))
    return out


def check_E():
    """By date: share of fields answered at crop level, else at group level, at 90% right among answers."""
    out = []
    for m in MODELS:
        for t in CUTS:
            p = P(t, "all", m)
            row = dict(model=m, t=t)
            for level in ("crop", "group"):
                thr = choose_thr([p], CAL, level)
                _, a, r = run_rule([p], thr, level)
                row[level + "_answered"], row[level + "_right"] = a[EV].mean(), r[EV & a].mean()
                if level == "crop":
                    crop_a, crop_r = a, r
            both = crop_a | a
            row["either_answered"] = both[EV].mean()
            row["either_right"] = np.where(crop_a, crop_r, r)[EV & both].mean()
            out.append(row)
    return out


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (float, np.floating)):
        return round(float(o), 4)
    return o.item() if isinstance(o, np.generic) else o


if __name__ == "__main__":
    B, crops = check_B()
    res = clean(dict(n_check=int(EV.sum()), A=check_A(), B=B, B_crops=crops, C=check_C(), D=check_D(), E=check_E()))
    (RES / "pilot_results.json").write_text(json.dumps(res, indent=1))
    pd.set_option("display.width", 220, "display.max_columns", 30, "display.max_rows", 200)
    for k in ("A", "B", "C", "D", "E"):
        print("\n==", k)
        print(pd.DataFrame(res[k]).drop(columns=["new_by_region", "pre_by_region", "by_region"], errors="ignore").to_string())
