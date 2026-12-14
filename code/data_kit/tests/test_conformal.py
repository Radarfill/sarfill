"""Conformal tools reach their coverage on synthetic data (no dataset needed)."""

import numpy as np
import pandas as pd

from conformal import (MondrianClassifier, MondrianRegressor, conformal_quantile, coverage_report, cqr_interval,
                       interval_covered, set_covered, split_interval)

ALPHA = 0.1


def heteroscedastic(n, rng):
    g = rng.integers(0, 3, n)                # e.g. three gap-length buckets
    x = rng.uniform(0, 1, n)
    y = x + rng.normal(0, [0.02, 0.1, 0.3][0], n) * (1 + 4 * g)  # noise grows with the gap bucket
    return x, y, g


def test_quantile_finite_sample():
    assert conformal_quantile(np.arange(1, 101), 0.1) == 91        # ceil(101*0.9) = 91
    assert conformal_quantile(np.arange(5), 0.1) == np.inf         # too few points


def test_split_and_cqr_coverage():
    rng = np.random.default_rng(0)
    x, y, _ = heteroscedastic(20000, rng)
    cal, te = slice(0, 10000), slice(10000, None)
    lo, hi = split_interval(x[te], x[cal], y[cal], ALPHA)
    assert abs(interval_covered(y[te], lo, hi).mean() - 0.9) < 0.015
    lo, hi = cqr_interval(x[te] - 0.05, x[te] + 0.05, x[cal] - 0.05, x[cal] + 0.05, y[cal], ALPHA)
    assert abs(interval_covered(y[te], lo, hi).mean() - 0.9) < 0.015


def test_mondrian_fixes_group_coverage():
    rng = np.random.default_rng(1)
    x, y, g = heteroscedastic(30000, rng)
    cal, te = slice(0, 15000), slice(15000, None)
    # pooled interval: over-covers easy groups, under-covers the hard one
    lo, hi = split_interval(x[te], x[cal], y[cal], ALPHA)
    pooled = coverage_report(interval_covered(y[te], lo, hi), hi - lo, g[te], ALPHA)
    assert pooled.under.any()
    m = MondrianRegressor(ALPHA).fit(np.abs(y[cal] - x[cal]), g[cal])
    lo, hi = m.interval(x[te], g[te])
    rep = coverage_report(interval_covered(y[te], lo, hi), hi - lo, g[te], ALPHA)
    assert not rep.under.any() and (rep.coverage - 0.9).abs().max() < 0.02


def test_mondrian_small_group_falls_back():
    m = MondrianRegressor(ALPHA).fit(np.r_[np.ones(100), [5.0, 5.0]], np.r_[np.zeros(100), [1, 1]])
    assert m.fallback([1])[0] and m.quantile([1])[0] == m.pooled_
    assert m.fallback(pd.Series([7]).to_numpy())[0]                 # unseen group


def test_classifier_sets_coverage():
    rng = np.random.default_rng(2)
    n, k = 20000, 6
    g = rng.integers(0, 2, n)                                       # 0 = short gap, 1 = long gap
    logits = rng.normal(0, 1, (n, k))
    y = rng.integers(0, k, n)
    logits[np.arange(n), y] += np.where(g == 0, 3.0, 0.7)           # long gaps: weaker signal
    p = np.exp(logits) / np.exp(logits).sum(1, keepdims=True)
    cal, te = slice(0, 10000), slice(10000, None)
    for score in ("lac", "aps"):
        clf = MondrianClassifier(ALPHA, score).fit(p[cal], y[cal], g[cal])
        sets = clf.predict_sets(p[te], g[te])
        rep = coverage_report(set_covered(sets, y[te]), sets.sum(1), g[te], ALPHA)
        assert not rep.under.any(), (score, rep)
        assert rep.set_index("group").mean_size[1] > rep.set_index("group").mean_size[0]  # long gaps -> bigger sets
