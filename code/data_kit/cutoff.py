"""Past-only access to the Data Kit tables, and the leak test (CLAUDE.md rules 2 and 5).

At cut-off date t a model may only see rows dated <= t. Every module reads curves through
`cutoff()`, and every module's pipeline must pass `leak_test()` before results are reported.

    from cutoff import load_curves, cutoff, cutoff_dates, s1_passes, leak_test

    curves = load_curves()                       # whole table (training-time convenience)
    seen = cutoff(curves, "2019-03-15")          # only rows dated <= 15 March 2019
    for t in cutoff_dates():  ...                # D-21 grid: 1st and 15th of each month
    for t in s1_passes(curves, "S1A"): ...       # Module 3 live replay: every radar pass

    leak_test(my_features, curves, "2019-03-15") # raises LeakError if the output at t changes
                                                 # when everything after t is scrambled
"""

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
CURVES = ROOT / "outputs" / "curves.parquet"

SEASON_START = pd.Timestamp("2018-09-01")   # D-21
SEASON_END = pd.Timestamp("2019-10-31")

VALUE_COLS = ["cloud_frac", "missing_frac", "ndvi", "ndre", "B2", "B3", "B4", "B5", "B6", "B7", "B8",
              "B8A", "B11", "B12", "VV", "VH", "ratio"]


class LeakError(AssertionError):
    """The output at cut-off t depends on data dated after t."""


def load_curves(path=CURVES, sensors=None, columns=None, folds=None):
    filters = []
    if sensors:
        filters.append(("sensor", "in", list(sensors)))
    if folds:
        filters.append(("fold", "in", list(folds)))
    return pd.read_parquet(path, columns=columns, filters=filters or None)


def cutoff(curves, t):
    """Rows dated on or before t. Works for any table with a `date` column."""
    return curves[curves["date"] <= pd.Timestamp(t)]


def cutoff_dates(start=SEASON_START, end=SEASON_END):
    """D-21: the 1st and the 15th of every month in the season window."""
    months = pd.date_range(start, end, freq="MS")
    return pd.DatetimeIndex(sorted([d for m in months for d in (m, m + pd.Timedelta(days=14)) if d <= end]))


def s1_passes(curves, sensor="S1A"):
    """Module 3: every distinct pass date of one orbit; each pass is its own cut-off."""
    return pd.DatetimeIndex(sorted(curves.loc[curves.sensor == sensor, "date"].unique()))


def scramble_future(curves, t, seed=0):
    """Copy of the table where every value dated after t is replaced by nonsense.
    Rows after t are shuffled between fields, then shifted by random noise; rows on or before t
    are untouched. Dates, ids and labels stay as they are, so only the *measurements* change."""
    rng = np.random.default_rng(seed)
    out = curves.copy()
    future = (out["date"] > pd.Timestamp(t)).to_numpy()
    cols = [c for c in VALUE_COLS if c in out]
    if future.sum() == 0:
        return out
    block = out.loc[future, cols].to_numpy(dtype=float)
    block = block[rng.permutation(len(block))] + rng.normal(0, 5, size=block.shape)
    for i, c in enumerate(cols):                      # keep each column's dtype exactly
        out.loc[future, c] = block[:, i].astype(out[c].dtype)
    # also delete ~30% of future rows, so pipelines that merely *count* future dates are caught
    drop = np.flatnonzero(future)[rng.random(future.sum()) < 0.3]
    return out.drop(index=out.index[drop])


def _same(a, b, rtol, atol):
    if isinstance(a, (pd.DataFrame, pd.Series)):
        try:
            pd.testing.assert_frame_equal(pd.DataFrame(a), pd.DataFrame(b), check_exact=False, rtol=rtol, atol=atol)
            return True
        except AssertionError:
            return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_same(a[k], b[k], rtol, atol) for k in a)
    return np.allclose(np.asarray(a, dtype=float), np.asarray(b, dtype=float), rtol=rtol, atol=atol, equal_nan=True)


def leak_test(fn, curves, t, seeds=(0, 1), rtol=1e-6, atol=1e-9):
    """Rule 5. `fn(curves, t)` is the module's whole pipeline at cut-off t (features, scaling,
    filling, model prediction...). It receives the FULL table on purpose: an honest pipeline cuts
    it itself. We run it on the real table and on tables whose future is scrambled; the outputs
    must be identical. Returns the output on success, raises LeakError otherwise."""
    ref = fn(curves, pd.Timestamp(t))
    for s in seeds:
        other = fn(scramble_future(curves, t, seed=s), pd.Timestamp(t))
        if not _same(ref, other, rtol, atol):
            raise LeakError(f"output at {pd.Timestamp(t).date()} changed when data after it was scrambled "
                            f"(seed {s}): the pipeline uses future data")
    return ref
