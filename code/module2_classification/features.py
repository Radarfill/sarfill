"""Module 2, step 1: past-only features for crop recognition (docs/module2_guide.md, step 1).

At cut-off date t a field is described only by what was known on t (CLAUDE.md rule 2):
  - one mean per calendar month for each optical band (clear images only, D-18) and each radar channel per orbit;
  - the last clear look: last NDVI, its age in days ("days since the last clear image"), the highest and lowest
    clear NDVI so far, and the number of clear images.
Rows dated on t itself count (cut-off keeps dates <= t). Columns depend only on t, never on the data.

`hide` removes the clear optical images of the last `hide` days, so the same field can be seen with and without
cloud (D-38: practice copies with 15, 30, 45 or 60 days hidden; the cost of cloud is measured on the same fields).
Radar is never hidden: clouds do not stop it.

Same features as the pilot (pilot.py), with one clean-up: the pilot dropped radar and monthly optical rows dated
exactly on t; here every row dated <= t is used, as the rule allows.

    .venv/bin/python code/module2_classification/features.py                     # all D-21 dates, nothing hidden
    .venv/bin/python code/module2_classification/features.py --hide 0 45 --dates 2019-04-01 2019-06-01

Writes outputs/module2/features/<date>_hide<days>.parquet (index: patch, field) and leak_log.json.
Every file is written only after the leak test passes at that date on a sample of patches.
Folds 1-4 only. Fold 5 is read once, for the final exam (guide, step 7): pass --exam to allow it.
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "code" / "data_kit"))
from cutoff import SEASON_START, cutoff, cutoff_dates, leak_test, load_curves  # noqa: E402

OUT = ROOT / "outputs" / "module2" / "features"
KEY = ["patch", "field"]
OPT = ["ndvi", "ndre", "B4", "B8", "B11", "B12"]
SAR = ["VV", "VH", "ratio"]
ORBITS = ["S1A", "S1D"]
MAX_CLOUD = 0.10                          # D-18: a field-date is clear if at most 10% of its pixels are cloud
HIDE_DAYS = (15, 30, 45, 60)              # D-38
LAST = ["last_ndvi", "age", "max_ndvi", "min_ndvi", "n_clear"]
COLUMNS = KEY + ["sensor", "date", "cloud_frac"] + OPT + SAR


def months_until(t):
    return pd.period_range(SEASON_START.to_period("M"), pd.Timestamp(t).to_period("M"), freq="M")


def feature_names(t):
    """The columns at cut-off t. They depend only on t."""
    m = months_until(t)
    names = [f"S2_{b}_{p}" for b in OPT for p in m]
    names += [f"{o}_{b}_{p}" for o in ORBITS for b in SAR for p in m]
    return names + LAST


def features(curves, t, hide=0):
    """Past-only features at cut-off t, one row per field that has any data by t (float32)."""
    t = pd.Timestamp(t)
    seen = cutoff(curves, t)
    clear = seen[(seen.sensor == "S2") & (seen.cloud_frac <= MAX_CLOUD) & seen.ndvi.notna()]
    if hide:
        clear = clear[clear.date <= t - pd.Timedelta(days=hide)]
    parts = []
    for name, d, cols in [("S2", clear, OPT)] + [(o, seen[seen.sensor == o], SAR) for o in ORBITS]:
        g = d.groupby(KEY + [d.date.dt.to_period("M").rename("m")])[cols].mean().unstack("m")
        g = g.reindex(columns=pd.MultiIndex.from_product([cols, months_until(t)]))
        g.columns = [f"{name}_{b}_{p}" for b, p in g.columns]
        parts.append(g)
    last = clear.sort_values("date").groupby(KEY).agg(last_ndvi=("ndvi", "last"), d=("date", "last"),
                                                      max_ndvi=("ndvi", "max"), min_ndvi=("ndvi", "min"),
                                                      n_clear=("ndvi", "size"))
    last["age"] = (t - last.pop("d")).dt.days
    out = pd.concat(parts + [last], axis=1).reindex(columns=feature_names(t))
    return out.dropna(how="all").sort_index().astype("float32")


def build(curves, t, fields, hide=0):
    """Features for every field in `fields` (patch, field), in the same order; NaN where nothing is known yet."""
    idx = pd.MultiIndex.from_frame(fields[KEY])
    return features(curves, t, hide).reindex(idx)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dates", nargs="*", help="cut-off dates (default: the D-21 grid)")
    ap.add_argument("--hide", nargs="*", type=int, default=[0], help="days of clear images to hide, e.g. 0 45")
    ap.add_argument("--folds", nargs="*", type=int, default=[1, 2, 3, 4])
    ap.add_argument("--exam", action="store_true", help="allow fold 5 (final exam only, once)")
    ap.add_argument("--sample", type=int, default=30, help="patches used for the leak test at each date")
    a = ap.parse_args(argv)
    if 5 in a.folds and not a.exam:
        sys.exit("Fold 5 is the final exam. It is read once, at step 7, with --exam.")
    dates = pd.to_datetime(a.dates) if a.dates else cutoff_dates()

    OUT.mkdir(parents=True, exist_ok=True)
    fields = pd.read_parquet(ROOT / "outputs" / "fields.parquet", columns=KEY + ["fold"])
    fields = fields[fields.fold.isin(a.folds)].sort_values(KEY).reset_index(drop=True)
    curves = load_curves(folds=a.folds, columns=COLUMNS)
    rng = np.random.default_rng(0)
    small = curves[curves.patch.isin(rng.choice(curves.patch.unique(), a.sample, replace=False))]

    log_path = OUT / "leak_log.json"
    log = json.loads(log_path.read_text()) if log_path.exists() else {}
    for t in dates:
        for h in a.hide:
            leak_test(lambda c, tt: features(c, tt, h), small, t)          # raises LeakError on failure
            X = build(curves, t, fields, h)
            name = f"{t.date()}_hide{h}"
            X.reset_index().to_parquet(OUT / f"{name}.parquet", index=False)
            log[name] = {"leak_test": "passed", "patches_tested": a.sample, "fields": len(X),
                         "fields_with_data": int(X.notna().any(axis=1).sum()), "columns": X.shape[1], "folds": a.folds}
            print(name, log[name], flush=True)
            log_path.write_text(json.dumps(log, indent=1))


if __name__ == "__main__":
    main()
