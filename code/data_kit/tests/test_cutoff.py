"""The cut-off function and the leak test, on a small synthetic table (no dataset needed)."""

import numpy as np
import pandas as pd
import pytest

from cutoff import LeakError, cutoff, cutoff_dates, leak_test, scramble_future, s1_passes


@pytest.fixture
def curves():
    rng = np.random.default_rng(0)
    dates = pd.date_range("2018-09-17", "2019-10-27", freq="5D")
    rows = [(1, f, s, d, rng.normal(0.5, 0.2), rng.normal(-12, 2))
            for f in range(20) for s in ("S2", "S1A") for d in dates]
    df = pd.DataFrame(rows, columns=["patch", "field", "sensor", "date", "ndvi", "VV"])
    df["ndvi"] = df.ndvi.astype("float32")
    df["VV"] = df.VV.astype("float32")
    return df


def test_cutoff_keeps_only_past(curves):
    t = pd.Timestamp("2019-02-01")
    seen = cutoff(curves, t)
    assert seen.date.max() <= t
    assert len(seen) == (curves.date <= t).sum()


def test_cutoff_grid_is_1st_and_15th():
    g = cutoff_dates()
    assert g[0] == pd.Timestamp("2018-09-01") and g[1] == pd.Timestamp("2018-09-15")
    assert set(g.day) == {1, 15} and g[-1] <= pd.Timestamp("2019-10-31")
    assert len(g) == 28


def test_s1_passes(curves):
    p = s1_passes(curves, "S1A")
    assert p.is_monotonic_increasing and len(p) == curves[curves.sensor == "S1A"].date.nunique()


def test_scramble_leaves_past_untouched(curves):
    t = pd.Timestamp("2019-01-01")
    s = scramble_future(curves, t, seed=3)
    pd.testing.assert_frame_equal(cutoff(s, t), cutoff(curves, t))
    assert not np.allclose(s[s.date > t].ndvi.mean(), curves[curves.date > t].ndvi.mean())
    assert s.ndvi.dtype == curves.ndvi.dtype


def honest(curves, t):
    seen = cutoff(curves, t)
    s2 = seen[seen.sensor == "S2"]
    mu, sd = s2.ndvi.mean(), s2.ndvi.std()                 # scaling from the past only
    last = s2.sort_values("date").groupby("field").ndvi.last()
    return ((last - mu) / sd).sort_index()


def leaky_scaling(curves, t):
    s2 = curves[curves.sensor == "S2"]
    mu, sd = s2.ndvi.mean(), s2.ndvi.std()                 # BUG: statistics over the whole season
    last = cutoff(s2, t).sort_values("date").groupby("field").ndvi.last()
    return ((last - mu) / sd).sort_index()


def leaky_smoothing(curves, t):
    s2 = curves[curves.sensor == "S2"].sort_values("date")
    smooth = s2.groupby("field").ndvi.transform(lambda x: x.rolling(3, center=True, min_periods=1).mean())
    return smooth[s2.date <= t].groupby(s2.field).last().sort_index()   # BUG: centred window peeks ahead


def leaky_count(curves, t):
    return curves[curves.date > t].groupby("field").size().sort_index()   # BUG: uses future row counts


def test_honest_pipeline_passes(curves):
    leak_test(honest, curves, "2019-03-15")


@pytest.mark.parametrize("fn", [leaky_scaling, leaky_smoothing, leaky_count])
def test_leaky_pipelines_fail(curves, fn):
    with pytest.raises(LeakError):
        leak_test(fn, curves, "2019-03-15")
