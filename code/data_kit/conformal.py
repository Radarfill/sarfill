"""Shared conformal prediction tools (Data Kit v2). Used by Module 1 (intervals) and Module 2 (sets).

Boundary (CLAUDE.md): Module 1 makes INTERVALS on NDVI values, grouped by gap x stage x crop;
Module 2 makes SETS of crop labels, grouped by gap bucket. Same maths, different claims.

Rule 3: calibrate on the validation fold only (fold 4 in the default rotation), evaluate on test.

Regression (Module 1)
    q = split_conformal_quantile(abs_residuals_cal, alpha)             -> one half-width
    lo, hi = cqr_interval(lo_pred, hi_pred, cal_lo, cal_hi, y_cal, alpha)  # conformalised quantile regression
    MondrianRegressor(alpha).fit(scores_cal, groups_cal).halfwidth(groups_test)

Classification (Module 2)
    s = lac_scores(probs_cal, y_cal)  /  aps_scores(...)
    MondrianClassifier(alpha, score="lac").fit(probs_cal, y_cal, groups_cal).predict_sets(probs_test, groups_test)

Reporting (both)
    coverage_report(covered, size, groups)  -> coverage and mean width / set size per group
"""

import numpy as np
import pandas as pd


# ---------------------------------------------------------------- the core quantile
def conformal_quantile(scores, alpha):
    """Finite-sample split-conformal quantile: the ceil((n+1)(1-alpha))-th smallest score.
    Returns +inf when the group is too small for the guarantee (n < 1/alpha - 1)."""
    s = np.sort(np.asarray(scores, dtype=float))
    n = len(s)
    k = int(np.ceil((n + 1) * (1 - alpha)))
    return np.inf if k > n or n == 0 else s[k - 1]


# ---------------------------------------------------------------- regression (Module 1)
def split_interval(pred, cal_pred, y_cal, alpha=0.1):
    """Absolute-residual split conformal: pred +/- q."""
    q = conformal_quantile(np.abs(np.asarray(y_cal) - np.asarray(cal_pred)), alpha)
    return pred - q, pred + q


def cqr_scores(cal_lo, cal_hi, y_cal):
    """CQR conformity score: how far y falls outside the predicted quantile band (negative = inside)."""
    y = np.asarray(y_cal)
    return np.maximum(np.asarray(cal_lo) - y, y - np.asarray(cal_hi))


def cqr_interval(lo_pred, hi_pred, cal_lo, cal_hi, y_cal, alpha=0.1):
    """Conformalised quantile regression (Romano et al., 2019)."""
    q = conformal_quantile(cqr_scores(cal_lo, cal_hi, y_cal), alpha)
    return np.asarray(lo_pred) - q, np.asarray(hi_pred) + q


class MondrianRegressor:
    """Group-wise (Mondrian) conformal: a separate quantile per group, so coverage holds inside every
    group (e.g. long gaps during emergence for rapeseed), not just on average. Small groups fall back
    to the pooled quantile and are flagged."""

    def __init__(self, alpha=0.1, min_group=None):
        self.alpha = alpha
        self.min_group = min_group or int(np.ceil(1 / alpha))  # smallest n with a finite quantile

    def fit(self, scores, groups):
        df = pd.DataFrame({"s": np.asarray(scores, dtype=float), "g": _keys(groups)})
        self.pooled_ = conformal_quantile(df.s, self.alpha)
        self.q_, self.n_ = {}, df.g.value_counts().to_dict()
        for g, d in df.groupby("g"):
            self.q_[g] = conformal_quantile(d.s, self.alpha) if len(d) >= self.min_group else self.pooled_
        return self

    def quantile(self, groups):
        return np.array([self.q_.get(g, self.pooled_) for g in _keys(groups)])

    def fallback(self, groups):
        """True where the group was too small (or unseen) and the pooled quantile was used."""
        return np.array([self.n_.get(g, 0) < self.min_group for g in _keys(groups)])

    def interval(self, pred, groups):
        q = self.quantile(groups)
        return np.asarray(pred) - q, np.asarray(pred) + q

    def cqr(self, lo_pred, hi_pred, groups):
        q = self.quantile(groups)
        return np.asarray(lo_pred) - q, np.asarray(hi_pred) + q


# ---------------------------------------------------------------- classification (Module 2)
def lac_scores(probs, y):
    """Least ambiguous set-valued classifier score: 1 - p(true class)."""
    p = np.asarray(probs)
    return 1 - p[np.arange(len(p)), np.asarray(y)]


def aps_scores(probs, y, rng=None):
    """Adaptive prediction sets score (Romano et al., 2020): total probability of classes ranked at
    or above the true one, randomised for exact coverage when rng is given."""
    p = np.asarray(probs)
    y = np.asarray(y)
    order = np.argsort(-p, axis=1)
    sorted_p = np.take_along_axis(p, order, axis=1)
    cum = np.cumsum(sorted_p, axis=1)
    rank = np.argmax(order == y[:, None], axis=1)
    s = cum[np.arange(len(p)), rank]
    if rng is not None:
        s = s - rng.uniform(size=len(p)) * sorted_p[np.arange(len(p)), rank]
    return s


def lac_sets(probs, q):
    return np.asarray(probs) >= (1 - np.asarray(q))[..., None] if np.ndim(q) else np.asarray(probs) >= 1 - q


def aps_sets(probs, q):
    p = np.asarray(probs)
    q = np.broadcast_to(np.asarray(q, dtype=float), (len(p),))
    order = np.argsort(-p, axis=1)
    cum = np.cumsum(np.take_along_axis(p, order, axis=1), axis=1)
    keep_sorted = (cum - np.take_along_axis(p, order, axis=1)) < q[:, None]   # include class that crosses q
    keep_sorted[:, 0] = True                                                  # never an empty set
    sets = np.zeros_like(p, dtype=bool)
    np.put_along_axis(sets, order, keep_sorted, axis=1)
    return sets


class MondrianClassifier:
    """Group-wise conformal prediction sets over crop labels (Module 2). Groups are typically gap
    buckets; pass groups=None for one pooled quantile."""

    def __init__(self, alpha=0.1, score="lac", min_group=None):
        assert score in ("lac", "aps")
        self.alpha, self.score = alpha, score
        self.reg = MondrianRegressor(alpha, min_group)

    def fit(self, probs, y, groups=None):
        s = lac_scores(probs, y) if self.score == "lac" else aps_scores(probs, y)
        self.reg.fit(s, np.zeros(len(s)) if groups is None else groups)
        return self

    def predict_sets(self, probs, groups=None):
        q = self.reg.quantile(np.zeros(len(probs)) if groups is None else groups)
        return lac_sets(probs, q) if self.score == "lac" else aps_sets(probs, q)


# ---------------------------------------------------------------- reporting
def coverage_report(covered, size, groups=None, alpha=0.1):
    """Coverage and mean width/set size per group, with the target and a flag for under-coverage
    beyond what chance allows (binomial 2-sigma)."""
    df = pd.DataFrame({"covered": np.asarray(covered, dtype=float), "size": np.asarray(size, dtype=float),
                       "group": "all" if groups is None else _keys(groups)})
    rep = df.groupby("group").agg(n=("covered", "size"), coverage=("covered", "mean"), mean_size=("size", "mean"))
    rep["target"] = 1 - alpha
    rep["under"] = rep.coverage < rep.target - 2 * np.sqrt(alpha * (1 - alpha) / rep.n)
    return rep.reset_index()


def interval_covered(y, lo, hi):
    y = np.asarray(y)
    return (y >= np.asarray(lo)) & (y <= np.asarray(hi))


def set_covered(sets, y):
    return np.asarray(sets)[np.arange(len(sets)), np.asarray(y)]


def _keys(groups):
    """Accept a 1-D array or a DataFrame of several group columns (-> tuple keys)."""
    if isinstance(groups, pd.DataFrame):
        return list(groups.itertuples(index=False, name=None))
    return list(np.asarray(groups))
