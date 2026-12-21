"""Module 2 training on synthetic data: practice copies hide what they should, and the whole
features -> practice -> fit -> predict pipeline passes the leak test."""

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from cutoff import leak_test

HERE = Path(__file__).resolve().parents[1]


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, HERE / file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


F = _load("m2_features", "features.py")
T = _load("m2_train", "train.py")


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
    crop = df.field % 3 + 1                                      # three crops with different greenness
    df["cloud_frac"] = np.where(df.sensor == "S2", rng.random(n) * 0.3, np.nan).astype("float32")
    for c in F.OPT:
        df[c] = np.where(df.sensor == "S2", 0.2 * crop + rng.normal(0, 0.1, n), np.nan).astype("float32")
    for c in F.SAR:
        df[c] = np.where(df.sensor != "S2", -15 + crop + rng.normal(0, 1, n), np.nan).astype("float32")
    return df


def pipeline(curves, t, name="boosting", seed=0):
    fields = pd.DataFrame({"patch": 1, "field": range(40)})
    y = (fields.field % 3 + 1).to_numpy()
    tables = {h: F.build(curves, t, fields, h) for h in (0, *T.PRACTICE)}
    cols = list(tables[0].columns)
    tr = (fields.field < 30).to_numpy()
    practice = T.practice_copy({h: tables[h][cols] for h in tables}, seed)
    X_train = pd.concat([tables[0][tr], practice[tr]])
    X_eval = {0: tables[0][~tr], 45: tables[45][~tr][cols]}
    return T.fit_predict(name, seed, X_train, np.r_[y[tr], y[tr]], X_eval)


@pytest.mark.parametrize("t", ["2019-02-01", "2019-06-01"])
def test_whole_pipeline_passes_leak_test(curves, t):
    leak_test(pipeline, curves, t)


def test_probabilities_cover_all_18_crops(curves):
    p = pipeline(curves, "2019-04-01")[0]
    assert p.shape == (10, 18) and np.allclose(p.sum(1), 1, atol=1e-5)
    assert (p[:, 3:] == 0).all()                                 # crops never seen in training get zero


def test_practice_copy_mixes_hide_settings(curves):
    fields = pd.DataFrame({"patch": 1, "field": range(40)})
    t = "2019-06-01"
    tables = {h: F.build(curves, t, fields, h) for h in (0, *T.PRACTICE)}
    pc = T.practice_copy(tables, seed=0)
    pick = np.random.default_rng(0).integers(len(T.PRACTICE), size=40)
    for i, h in enumerate(T.PRACTICE):
        pd.testing.assert_frame_equal(pc[pick == i], tables[h][pick == i])
    assert (pc.age.dropna() >= 15).all()
