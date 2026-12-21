"""Module 2 features on a small synthetic table (no dataset needed): past only, hide works, leaks are caught."""

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from cutoff import LeakError, leak_test

_spec = importlib.util.spec_from_file_location("m2_features", Path(__file__).resolve().parents[1] / "features.py")
F = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(F)

DATES = ["2018-12-01", "2019-04-01", "2019-06-15", "2019-10-01"]


@pytest.fixture
def curves():
    rng = np.random.default_rng(0)
    rows = []
    for sensor, start, step in (("S2", "2018-09-17", 5), ("S1A", "2018-10-01", 6), ("S1D", "2018-10-02", 6)):
        for d in pd.date_range(start, "2019-10-27", freq=f"{step}D"):
            for patch in (1, 2, 3):
                for field in range(8):
                    rows.append((patch, field, sensor, d))
    df = pd.DataFrame(rows, columns=["patch", "field", "sensor", "date"])
    n = len(df)
    df["cloud_frac"] = np.where(df.sensor == "S2", rng.random(n), np.nan).astype("float32")
    for c in F.OPT:
        df[c] = np.where(df.sensor == "S2", rng.normal(0.4, 0.2, n), np.nan).astype("float32")
    for c in F.SAR:
        df[c] = np.where(df.sensor != "S2", rng.normal(-12, 3, n), np.nan).astype("float32")
    return df


@pytest.mark.parametrize("t", DATES)
@pytest.mark.parametrize("hide", [0, 45])
def test_leak_test_passes(curves, t, hide):
    leak_test(lambda c, tt: F.features(c, tt, hide), curves, t)


def test_leak_is_caught(curves):
    peek = lambda c, t: F.features(c, pd.Timestamp(t) + pd.Timedelta(days=30))   # looks a month ahead
    with pytest.raises(LeakError):
        leak_test(peek, curves, "2019-04-01")


def test_columns_depend_only_on_t(curves):
    t = "2019-04-01"
    assert list(F.features(curves, t).columns) == F.feature_names(t)
    assert list(F.features(curves[curves.patch == 1], t).columns) == F.feature_names(t)


@pytest.mark.parametrize("hide", F.HIDE_DAYS)
def test_hide_removes_recent_clear_images(curves, hide):
    t = pd.Timestamp("2019-06-15")
    X = F.features(curves, t, hide)
    assert (X.age.dropna() >= hide).all()
    radar = [c for c in X.columns if c.startswith("S1A_VV_")]
    pd.testing.assert_frame_equal(X[radar], F.features(curves, t)[radar])       # radar is never hidden


def test_cloudy_images_are_ignored(curves):
    t = "2019-04-01"
    worse = curves.copy()
    cloudy = (worse.sensor == "S2") & (worse.cloud_frac > F.MAX_CLOUD)
    worse.loc[cloudy, F.OPT] = 99.0
    pd.testing.assert_frame_equal(F.features(worse, t), F.features(curves, t))


def test_build_keeps_every_field_in_order(curves):
    fields = pd.DataFrame({"patch": [3, 1, 9], "field": [0, 5, 0]})
    X = F.build(curves, "2019-04-01", fields)
    assert list(X.index) == [(3, 0), (1, 5), (9, 0)]
    assert X.loc[(9, 0)].isna().all()                                            # unknown field: all missing
