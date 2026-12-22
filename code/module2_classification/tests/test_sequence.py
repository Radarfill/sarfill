"""The sequence model (sequence.py) on synthetic data: pages are in date order, hiding removes only recent
optical pages, and the whole pages -> date-by-date training -> prediction chain passes the leak test."""

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import torch

from cutoff import LeakError, leak_test

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
_spec = importlib.util.spec_from_file_location("m2_sequence", HERE / "sequence.py")
S = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(S)

FIELDS = pd.DataFrame({"patch": 1, "field": range(40)})
Y = (FIELDS.field % 3 + 1).to_numpy()


@pytest.fixture(autouse=True)
def small_and_exact(monkeypatch):
    torch.set_num_threads(1)
    monkeypatch.setattr(S, "FIRST_EPOCHS", 3)
    monkeypatch.setattr(S, "NEXT_EPOCHS", 2)


@pytest.fixture
def curves():
    rng = np.random.default_rng(1)
    rows = []
    for sensor, start in (("S2", "2018-09-17"), ("S1A", "2018-10-01"), ("S1D", "2018-10-02")):
        for d in pd.date_range(start, "2019-08-30", freq="6D"):
            for field in range(40):
                rows.append((1, field, sensor, d))
    df = pd.DataFrame(rows, columns=["patch", "field", "sensor", "date"])
    n = len(df)
    crop = df.field % 3 + 1
    df["cloud_frac"] = np.where(df.sensor == "S2", rng.random(n) * 0.3, np.nan).astype("float32")
    for c in S.OPT:
        df[c] = np.where(df.sensor == "S2", 0.2 * crop + rng.normal(0, 0.1, n), np.nan).astype("float32")
    for c in S.SAR:
        df[c] = np.where(df.sensor != "S2", -15 + crop + rng.normal(0, 1, n), np.nan).astype("float32")
    return df


def pipeline(curves, t, look_ahead_days=0):
    """The whole thing at cut-off t: pages from the full table, train at t-30 then t, predict fold 'eval'."""
    t = pd.Timestamp(t)
    P = S.pages(curves, FIELDS)
    dates = [t - pd.Timedelta(days=30), t + pd.Timedelta(days=look_ahead_days)]
    res = S.run_chain(P, Y, np.arange(30), np.arange(30, 40), dates, seed=0)
    return res[dates[-1]]


@pytest.mark.parametrize("t", ["2019-02-01", "2019-06-01"])
def test_whole_chain_passes_leak_test(curves, t):
    leak_test(pipeline, curves, t)


def test_leak_is_caught(curves):
    with pytest.raises(LeakError):
        leak_test(lambda c, t: pipeline(c, t, look_ahead_days=30), curves, "2019-04-01")


def test_pages_are_in_date_order_and_clear_only(curves):
    P = S.pages(curves, FIELDS)
    real = P["sensor"] >= 0
    d = np.where(real, P["day"], 10**4)
    assert (np.diff(d, axis=1) >= 0).all()                     # dates never go backwards; padding at the end
    n_clear = ((curves.sensor == "S2") & (curves.cloud_frac <= S.MAX_CLOUD)).groupby(curves.field).sum()
    assert ((P["sensor"] == 0).sum(1) == n_clear.to_numpy()).all()


@pytest.mark.parametrize("hide", S.PRACTICE)
def test_hide_removes_recent_optical_only(curves, hide):
    P = S.pages(curves, FIELDS)
    t = pd.Timestamp("2019-06-01")
    v0, vh = S.valid_mask(P["day"], P["sensor"], t, 0), S.valid_mask(P["day"], P["sensor"], t, hide)
    gone = v0 & ~vh
    assert (P["sensor"][gone] == 0).all()                      # only optical pages disappear
    assert (P["day"][gone] > S.day_of(t) - hide).all()         # and only recent ones
    assert (P["day"][v0] <= S.day_of(t)).all()                 # nothing after t is ever valid


def test_probabilities_cover_all_18_crops(curves):
    p = pipeline(curves, "2019-04-01")
    assert p[0].shape == (10, 18) and np.allclose(p[0].sum(1), 1, atol=1e-5)
    assert set(p) == {0, S.TEST_HIDE}


def test_a_broken_future_page_cannot_break_training(curves):
    """A missing value on a page after t must not reach the weights (this broke a real run on 1 August)."""
    bad = curves.copy()
    future = (bad.sensor == "S2") & (bad.date > "2019-05-01") & (bad.cloud_frac <= S.MAX_CLOUD)
    bad.loc[future[future].index[:5], "ndre"] = np.nan
    P = S.pages(bad, FIELDS)
    t = pd.Timestamp("2019-04-01")
    L = S.past_length(P["day"], P["sensor"], t)
    unknown = ~S.valid_mask(P["day"][:, :L], P["sensor"][:, :L], t, 0)
    P["X"][:, :L][unknown] = np.nan                            # holes on every page inside the batch that is not known at t
    assert unknown.any()
    model = S.Student()
    S.train_at(model, P, Y, np.arange(30), t, 2, seed=0)
    assert all(torch.isfinite(v).all() for v in model.state_dict().values())
    p = S.predict(model, P, np.arange(30, 40), t, 0)
    assert np.isfinite(p).all()
