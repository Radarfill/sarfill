"""Module 2 pilot, step 1: fit several unrelated classifiers and save their probabilities.

The question is NOT "which classifier wins?" but "which statements about crops stay true whatever
classifier is inside?". So we fit four different families at seven cut-off dates, in three settings:
  all      trained in all four regions
  no_X     trained without region X            (X = the unseen region)
  no_X_Y   trained without X and Y             (used to calibrate on Y as if it were new, then go to X)

Train folds 1-2, calibrate fold 3, check on fold 4. Fold 5 is never read.

    .venv/bin/python code/module2_classification/pilot.py        # long: roughly an hour on a laptop CPU

Writes outputs/module2/probs/<cut-off>_<setting>_<model>.npz and outputs/module2/pilot_fields.parquet.
"""
import itertools
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "code" / "data_kit"))
from cutoff import cutoff, leak_test, load_curves  # noqa: E402

RES = ROOT / "outputs" / "module2"
CUTS = pd.to_datetime(["2018-12-01", "2019-02-01", "2019-04-01", "2019-05-01", "2019-06-01", "2019-07-01",
                       "2019-09-01"])
MAX_CLOUD = 0.10                      # D-18
OPT = ["ndvi", "ndre", "B4", "B8", "B11", "B12"]
SAR = ["VV", "VH", "ratio"]
KEY = ["patch", "field"]
HIDE_DAYS = 45                        # paired cloud test: hide the last 45 days of clear images


def features(curves, t, hide=0):
    """Past-only features at cut-off t: one mean per calendar month and band, plus the last clear look.
    `hide` removes clear images of the last `hide` days, so the same field can be seen with and without cloud."""
    t = pd.Timestamp(t)
    c = cutoff(curves, t)
    o = c[(c.sensor == "S2") & (c.cloud_frac <= MAX_CLOUD) & c.ndvi.notna()]
    if hide:
        o = o[o.date <= t - pd.Timedelta(days=hide)]
    parts = []
    months = pd.period_range("2018-09", (t - pd.Timedelta(days=1)).to_period("M"), freq="M")
    for name, d, cols in [("S2", o, OPT), ("S1A", c[c.sensor == "S1A"], SAR), ("S1D", c[c.sensor == "S1D"], SAR)]:
        d = d[d.date < t]
        g = d.groupby(KEY + [d.date.dt.to_period("M").rename("m")])[cols].mean().unstack("m")
        g = g.reindex(columns=pd.MultiIndex.from_product([cols, months]))
        g.columns = [f"{name}_{a}_{b}" for a, b in g.columns]
        parts.append(g)
    last = o.sort_values("date").groupby(KEY).agg(last_ndvi=("ndvi", "last"), d=("date", "last"),
                                                  max_ndvi=("ndvi", "max"), min_ndvi=("ndvi", "min"), n=("ndvi", "size"))
    last["age"] = (t - last.pop("d")).dt.days
    return pd.concat(parts + [last], axis=1).astype("float32")


def models():
    prep = lambda: (SimpleImputer(strategy="median", add_indicator=True, keep_empty_features=True), StandardScaler())
    return {
        "linear": make_pipeline(*prep(), LogisticRegression(max_iter=300, C=0.1)),
        "forest": make_pipeline(SimpleImputer(strategy="constant", fill_value=-99, keep_empty_features=True),
                                RandomForestClassifier(300, min_samples_leaf=3, n_jobs=-1, random_state=0)),
        "boosting": HistGradientBoostingClassifier(max_iter=80, learning_rate=0.1, max_leaf_nodes=31, random_state=0),
        "network": make_pipeline(*prep(), MLPClassifier((128, 64), alpha=1e-3, early_stopping=True,
                                                        max_iter=60, random_state=0)),
    }


def full_probs(m, X):
    p = np.zeros((len(X), 18), dtype="float32")
    p[:, m.classes_ - 1] = m.predict_proba(X)
    return p


def main(quick=False):
    (RES / "probs").mkdir(parents=True, exist_ok=True)
    curves = load_curves(folds=[1, 2, 3, 4], columns=KEY + ["sensor", "date", "cloud_frac"] + OPT + SAR)
    f = pd.read_parquet(ROOT / "outputs" / "fields.parquet")
    f = f[f.fold <= 4].sort_values(KEY).reset_index(drop=True)
    f.to_parquet(RES / "pilot_fields.parquet")
    idx = pd.MultiIndex.from_frame(f[KEY])
    y, fold, tile = f.crop.to_numpy(), f.fold.to_numpy(), f.tile.to_numpy()
    tiles = sorted(set(tile))

    small = curves[curves.patch.isin(f.patch.drop_duplicates().sample(20, random_state=1))]
    leak_test(features, small, "2019-04-01")
    leak_test(lambda c, t: features(c, t, HIDE_DAYS), small, "2019-06-01")
    print("leak test passed", flush=True)

    settings = [("all", [])] + [(f"no_{a}", [a]) for a in tiles] + \
               [(f"no_{a}_{b}", [a, b]) for a, b in itertools.combinations(tiles, 2)]
    use = fold >= 3
    for t in CUTS[:1] if quick else CUTS:
        X = features(curves, t).reindex(idx)
        Xh = features(curves, t, HIDE_DAYS).reindex(idx)[X.columns]
        X["age"].rename("age").reset_index().to_parquet(RES / "probs" / f"{t.date()}_age.parquet")
        for s, out in settings:
            tr = (fold <= 2) & ~np.isin(tile, out)
            for name, m in models().items():
                if len(out) == 2 and name in ("linear", "network"):
                    continue
                t0 = time.time()
                m.fit(X[tr], y[tr])
                d = {"p": full_probs(m, X[use])}
                if s == "all":
                    d["p_hidden"] = full_probs(m, Xh[use])
                np.savez_compressed(RES / "probs" / f"{t.date()}_{s}_{name}.npz", **d)
                print(t.date(), s, name, f"{time.time()-t0:.0f}s", flush=True)
            if quick:
                return


if __name__ == "__main__":
    main(quick="--quick" in sys.argv)
