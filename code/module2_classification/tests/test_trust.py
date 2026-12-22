"""The trust layer (trust.py) on synthetic probabilities: answers use the past only, answers are locked and
consistent, and the Learn-then-Test limit keeps its promise when the truth is known."""

import importlib.util
from pathlib import Path

import numpy as np
import pytest

_spec = importlib.util.spec_from_file_location("m2_trust", Path(__file__).resolve().parents[1] / "trust.py")
T = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(T)


def synthetic(n, n_dates=6, seed=0):
    """Fields whose evidence grows over the season: probabilities sharpen towards the true crop."""
    rng = np.random.default_rng(seed)
    y = rng.choice(18, size=n, p=np.r_[np.full(6, 0.12), np.full(12, 0.28 / 12)])
    z = rng.normal(0, 1, (n, 18))
    p = []
    for t in range(n_dates):
        logit = z + rng.normal(0, 0.5, (n, 18))
        logit[np.arange(n), y] += 0.6 * t
        e = np.exp(logit - logit.max(1, keepdims=True))
        p.append(e / e.sum(1, keepdims=True))
    return np.stack(p).astype("float32"), y


def test_answer_on_a_date_uses_only_the_past():
    p, _ = synthetic(500)
    gp = T.group_probs(p)
    for i in range(p.shape[0] - 1):
        ref = T.answers_on(p, gp, 0.6, i)
        q = p.copy()
        q[i + 1:] = np.random.default_rng(i).dirichlet(np.ones(18), size=(p.shape[0] - i - 1, p.shape[1]))
        got = T.answers_on(q, T.group_probs(q), 0.6, i)
        assert all((a == b).all() for a, b in zip(ref, got))


def test_answers_are_locked_and_a_crop_names_its_group():
    p, y = synthetic(2000)
    gp = T.group_probs(p)
    kc, kg, wrong = T.ledger(p, gp, y, 0.5)
    assert ((kc < 0) | ((kg >= 0) & (kg <= kc))).all()           # the group never comes after the crop
    levels = [T.answers_on(p, gp, 0.5, i)[0] for i in range(p.shape[0])]
    assert all((b >= a).all() for a, b in zip(levels, levels[1:]))   # an answer is never taken back


def test_a_wrong_group_counts_as_wrong_even_without_a_crop():
    p = np.zeros((2, 1, 18), "float32")
    p[:, 0, 1], p[:, 0, 3] = 0.45, 0.40                          # crops 2 and 4: winter cereals, 85% together
    p[:, 0, 0] = 0.15
    y = np.array([0])                                            # truly crop 1 (meadow): group is wrong
    _, kg, wrong = T.ledger(p, T.group_probs(p), y, 0.8)
    assert kg[0] == 0 and wrong[0]


def test_learn_then_test_keeps_its_promise():
    """Over many calibration draws, the chosen limit's true error rate exceeds 10% at most ~10% of the time."""
    big_p, big_y = synthetic(40000, seed=99)
    big_gp = T.group_probs(big_p)
    risk = {}
    for thr in T.GRID:
        _, kg, w = T.ledger(big_p, big_gp, big_y, thr)
        risk[thr] = w[kg >= 0].mean() if (kg >= 0).any() else 0.0
    bad, chosen = 0, []
    for r in range(60):
        p, y = synthetic(1500, seed=r)
        thr = T.ltt_limit(p, T.group_probs(p), y, np.ones(len(y), bool))
        chosen.append(thr)
        bad += thr is not None and risk[thr] > T.ALPHA
    assert bad / 60 <= 0.2                                       # 0.1 allowed, plus room for 60 draws
    assert sum(c is not None for c in chosen) >= 40              # and it usually answers (1,500 fields is small)


def test_hopeless_model_never_answers():
    rng = np.random.default_rng(0)
    p = rng.dirichlet(np.ones(18) * 0.3, size=(4, 3000)).astype("float32")
    y = rng.integers(18, size=3000)                              # labels unrelated to the probabilities
    assert T.ltt_limit(p, T.group_probs(p), y, np.ones(3000, bool)) is None


def test_one_limit_per_crop_protects_rare_crops():
    p, y = synthetic(20000, seed=5)
    pt = p[2]
    cal = np.arange(len(y)) % 2 == 0
    sets, _ = T.per_crop_sets(pt[cal], y[cal], pt)
    chk = ~cal
    for c in range(18):
        k = chk & (y == c)
        assert sets[np.flatnonzero(k), c].mean() >= 0.85         # every crop near 90%, rare ones included


def test_accept_or_delay_locks_the_first_accepted_crop():
    p, y = synthetic(3000, seed=3)
    lim = T.per_date_limits(p, y, np.ones(len(y), bool))
    kc, kg, wrong = T.accept_or_delay(p, y, lim)
    n = np.arange(len(y))
    hit = kc >= 0
    assert (p.max(-1)[kc[hit], n[hit]] >= lim[kc[hit]]).all()
    assert (kc == kg).all()


def test_patch_split_never_splits_a_patch_and_parts_do_not_overlap():
    patches = np.repeat(np.arange(40), 7)
    for tune, cal, chk in T.patch_split(patches, 5):
        assert ((tune.astype(int) + cal + chk) == 1).all()
        for part in (tune, cal, chk):
            for q in np.unique(patches):
                assert len(set(part[patches == q])) == 1


def test_temperature_softens_an_over_confident_model():
    p, y = synthetic(20000, seed=7)
    honest = p[3]
    sharp = honest ** 3
    sharp /= sharp.sum(1, keepdims=True)                         # same top crop, far too sure
    t = T.fit_temperature(sharp, y)
    assert 2.0 < t < 4.5
    fixed = T.apply_temperature(sharp[None], [t])[0]
    assert (fixed.argmax(1) == sharp.argmax(1)).all()            # the top crop never changes
    gap = lambda q: abs(q.max(1).mean() - (q.argmax(1) == y).mean())
    assert gap(fixed) < gap(sharp) / 3                           # stated confidence now matches accuracy
