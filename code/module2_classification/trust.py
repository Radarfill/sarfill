"""Module 2, step 3: the trust layer (guide, step 3; approach, section 5).

Any classifier's probabilities (outputs/module2/preds/, D-43) become one of three answers per field and date:
the CROP, the crop GROUP (D-37), or "not sure yet". Two parts:

1. Season-long answers. Going through the dates in order, a field gets its group on the first date the group's
   probability reaches the limit, and its crop on the first date the crop's probability reaches the same limit.
   Answers are locked. A field counts as wrong if ANY answer it received is wrong. The answer on date t uses
   only the probabilities of dates <= t.
   The limit is set with Learn-then-Test (Angelopoulos et al. 2021), the tool Ringel et al. (ICML 2024) use for
   early classification: each of the 70 limits on the grid must pass a binomial test of "more than 10% of
   answered fields are wrong" at level delta / 70 (Bonferroni), and we keep the loosest limit that passes.
   Promise: with probability at least 90% over the calibration fields, at most 10% of answered fields get a
   wrong answer, for fields like the calibration ones (D-45).
2. Crop lists with one limit per crop (label-conditional conformal; MondrianRegressor in data_kit/conformal.py),
   so that rare crops are protected too: each crop is in the list for at least 90% of its fields.

Rivals (guide, step 3): "crop only" (same rule, no group answers) and "accept-or-delay" (a separate limit per
date, set by counting so that 90% of the fields accepted on that date are right; our reading of Han et al.
2026, to be checked against the paper).

Confidence correction first: over-confident models (network, boosting) say "99% sure" and are wrong far more
often, so no limit can be proved safe for them. One temperature per date (temperature scaling) is fitted on a
quarter of fold 4 and applied to every field; it uses each date's probabilities only and never changes the top crop.

Checking: fold 4 is split by patch into a quarter to correct confidence, a quarter to set the limit, and half to
check, repeated over 20 random splits. Fold 5 is never read. Also: the same limits on fields with their last 45 days
of clear images hidden on every date (cloud stress), and a separate promise for annual crops (approach, item 10).

    .venv/bin/python code/module2_classification/trust.py                      # 5 models x 3 seeds, 20 splits
    .venv/bin/python code/module2_classification/trust.py --models forest --seeds 0 --splits 5

Writes outputs/module2/trust/trust_results.json (one row per model, seed, split and method).
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from scipy.stats import binom

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "code" / "data_kit"))
from conformal import MondrianRegressor, lac_scores  # noqa: E402
from cutoff import cutoff_dates  # noqa: E402

PREDS = ROOT / "outputs" / "module2" / "preds"
OUT = ROOT / "outputs" / "module2" / "trust"
KEY = ["patch", "field"]
CROPS = np.arange(1, 19)
P_COLS = [f"p_crop{c}" for c in CROPS]
MODELS = ("linear", "forest", "boosting", "network", "sequence")
ALPHA, DELTA = 0.1, 0.1                          # at most 10% wrong, with 90% confidence
GRID = np.round(np.arange(0.99, 0.295, -0.01), 2)  # limits from strictest to loosest
# D-37 (provisional): 0 grass and fodder, 1 winter cereals, 2 winter rapeseed, 3 spring and summer, 4 vines and orchards
GROUP_OF = {1: 0, 14: 0, 2: 1, 4: 1, 10: 1, 11: 1, 17: 1, 5: 2, 3: 3, 6: 3, 7: 3, 9: 3, 12: 3, 13: 3, 15: 3, 18: 3, 8: 4, 16: 4}
G = np.array([GROUP_OF[c] for c in CROPS])       # group index of crop index 0..17
N_GROUPS = 5
ANNUAL_CROPS = [c for c in CROPS if c not in (1, 8, 16)]
REPORT_DATES = ("2019-04-01", "2019-05-01", "2019-06-01")


# ----------------------------------------------------------------------------------------------- answers
def group_probs(p):
    """(..., 18) crop probabilities -> (..., 5) group probabilities."""
    return np.stack([p[..., G == g].sum(-1) for g in range(N_GROUPS)], -1)


def first_yes(conf, thr):
    """conf (T, N): index of the first date with conf >= thr, or -1. Uses only dates up to that index."""
    hit = conf >= thr
    return np.where(hit.any(0), hit.argmax(0), -1)


def ledger(p, gp, y, thr, groups=True):
    """Season-long locked answers. p (T, N, 18), gp (T, N, 5), y crop index 0..17.
    Returns date index of the crop answer and of the group answer (-1 = never), and whether any answer was wrong."""
    n = np.arange(p.shape[1])
    kc = first_yes(p.max(-1), thr)
    crop = p.argmax(-1)[kc, n]
    wrong = (kc >= 0) & (crop != y)
    if groups:
        kg = first_yes(gp.max(-1), thr)
        kg = np.where((kc >= 0) & ((kg < 0) | (kg > kc)), kc, kg)    # naming the crop also names its group
        grp = gp.argmax(-1)[kg, n]
        wrong |= (kg >= 0) & (grp != G[y])
    else:
        kg = kc
    return kc, kg, wrong


def answers_on(p, gp, thr, i, groups=True):
    """What the system says on date index i: 2 = crop, 1 = group, 0 = not sure yet, with the label.
    Depends only on p[:i+1] (the leak test checks this)."""
    kc, kg, _ = ledger(p[: i + 1], gp[: i + 1], np.zeros(p.shape[1], int), thr, groups)
    n = np.arange(p.shape[1])
    level = np.where(kc >= 0, 2, np.where(kg >= 0, 1, 0))
    label = np.where(level == 2, p[: i + 1].argmax(-1)[np.maximum(kc, 0), n],
                     np.where(level == 1, gp[: i + 1].argmax(-1)[np.maximum(kg, 0), n], -1))
    return level, label


def ltt_limit(p, gp, y, mask, groups=True, alpha=ALPHA, delta=DELTA, grid=GRID):
    """Learn-then-Test with a Bonferroni correction: every limit on the grid is tested on its own, with the
    binomial test of 'more than alpha of answered fields are wrong' at level delta / len(grid). With probability
    at least 1 - delta, every limit that passes is truly safe, so we may take the loosest one. No ordering or
    monotonicity is assumed, and a limit at which no calibration field answers simply cannot pass.
    Returns the limit, or None if no limit passes (then the system says "not sure yet" to everyone)."""
    passed = []
    for thr in grid:
        _, kg, wrong = ledger(p[:, mask], gp[:, mask], y[mask], thr, groups)
        answered = kg >= 0
        n, k = int(answered.sum()), int(wrong[answered].sum())
        if n > 0 and binom.cdf(k, n, alpha) <= delta / len(grid):
            passed.append(thr)
    return min(passed) if passed else None


def per_date_limits(p, y, mask, alpha=ALPHA, grid=GRID, min_n=50):
    """Accept-or-delay rival: for each date, the loosest limit (by counting) at which at least 1 - alpha of the
    fields accepted on that date are right."""
    out = []
    for t in range(p.shape[0]):
        conf, ok = p[t, mask].max(-1), p[t, mask].argmax(-1) == y[mask]
        thr_t = 1.01
        for thr in grid:
            acc = conf >= thr
            if acc.sum() >= min_n and ok[acc].mean() < 1 - alpha:
                break
            thr_t = thr
        out.append(thr_t)
    return np.array(out)


def accept_or_delay(p, y, limits):
    """First date whose top probability reaches that date's limit; the crop is then locked."""
    n = np.arange(p.shape[1])
    kc = first_yes(p.max(-1) - limits[:, None] + 1.0, 1.0)
    wrong = (kc >= 0) & (p.argmax(-1)[kc, n] != y)
    return kc, kc, wrong


def per_crop_sets(p_cal, y_cal, p_chk, alpha=ALPHA):
    """Crop lists with one limit per crop (label-conditional conformal). Crops with too few calibration fields
    fall back to the pooled limit (MondrianRegressor)."""
    reg = MondrianRegressor(alpha).fit(lac_scores(p_cal, y_cal), y_cal)
    q = reg.quantile(np.arange(len(CROPS)))
    return p_chk >= 1 - q[None, :], reg.fallback(np.arange(len(CROPS)))


def one_limit_sets(p_cal, y_cal, p_chk, alpha=ALPHA):
    q = MondrianRegressor(alpha).fit(lac_scores(p_cal, y_cal), np.zeros(len(y_cal))).quantile([0])[0]
    return p_chk >= 1 - q


def fit_temperature(p, y):
    """One temperature for one date: the T that makes softmax(log p / T) best match the true crops (lowest
    log-loss). T > 1 softens an over-confident model; the top crop never changes."""
    logp = np.log(np.clip(p, 1e-12, 1))

    def nll(log_t):
        z = logp / np.exp(log_t)
        z = z - z.max(1, keepdims=True)
        return -(z[np.arange(len(y)), y] - np.log(np.exp(z).sum(1))).mean()

    return float(np.exp(minimize_scalar(nll, bounds=(-3, 3), method="bounded").x))


def apply_temperature(p, temps):
    """p (T, N, 18), one temperature per date. Uses each date's own probabilities only."""
    z = np.log(np.clip(p, 1e-12, 1)) / np.asarray(temps, dtype="float32")[:, None, None]
    z = np.exp(z - z.max(-1, keepdims=True))
    return (z / z.sum(-1, keepdims=True)).astype("float32")


# ----------------------------------------------------------------------------------------------- scoring
def score(kc, kg, wrong, y, chk, dates, annual):
    a = chk & (kg >= 0)
    r = {"right": float(1 - wrong[a].mean()) if a.any() else None, "answered": float(a.sum() / chk.sum()),
         "crop_by_end": float((kc[chk] >= 0).mean())}
    an = chk & annual
    aa = an & (kg >= 0)
    r["annual_right"] = float(1 - wrong[aa].mean()) if aa.any() else None
    for d in REPORT_DATES:
        i = dates.index(pd.Timestamp(d))
        r[f"annual_group_by_{d}"] = float(((kg[an] >= 0) & (kg[an] <= i)).mean())
        r[f"annual_crop_by_{d}"] = float(((kc[an] >= 0) & (kc[an] <= i)).mean())
    per = [1 - wrong[a & (y == c)].mean() for c in range(len(CROPS)) if (a & (y == c)).sum() >= 20]
    r["worst_crop_right"] = float(min(per)) if per else None
    return r


def set_report(sets, y, chk):
    cov = sets[np.flatnonzero(chk), y[chk]]
    per = {int(CROPS[c]): float(cov[y[chk] == c].mean()) for c in range(len(CROPS)) if (y[chk] == c).sum() >= 20}
    return {"coverage": float(cov.mean()), "mean_size": float(sets[chk].sum(1).mean()),
            "crops_under_80": int(sum(v < 0.8 for v in per.values())), "worst_crop_coverage": float(min(per.values())),
            "per_crop_coverage": per}


# ----------------------------------------------------------------------------------------------- data
def load(model, seed, hidden, dates, fields):
    """Probabilities of one model and seed, (T, N, 18), in the order of `fields`."""
    idx = pd.MultiIndex.from_frame(fields[KEY])
    out = []
    for t in dates:
        f = PREDS / f"{t.date()}_{model}_s{seed}.parquet"
        if not f.exists():
            sys.exit(f"Missing {f.name}. Run train.py and sequence.py first.")
        d = pd.read_parquet(f, filters=[("hidden_days", "==", hidden)]).set_index(KEY)
        out.append(d.reindex(idx)[P_COLS].to_numpy("float32"))
    return np.stack(out)


def patch_split(patches, n_splits, seed=0):
    """Fold 4 split by patch: a quarter to correct confidence ("tune"), a quarter to set the limit ("cal"),
    and half to check ("chk"). A patch is never split."""
    rng = np.random.default_rng(seed)
    u = np.unique(patches)
    for _ in range(n_splits):
        order = rng.permutation(u)
        q = len(u) // 4
        yield np.isin(patches, order[:q]), np.isin(patches, order[q:2 * q]), np.isin(patches, order[2 * q:])


def run(p_raw, p45_raw, y, patches, dates, n_splits, annual):
    gp_raw = group_probs(p_raw)
    rows = []
    for r, (tune, cal, chk) in enumerate(patch_split(patches, n_splits)):
        temps = [fit_temperature(p_raw[i, tune], y[tune]) for i in range(len(dates))]
        p, p45 = apply_temperature(p_raw, temps), apply_temperature(p45_raw, temps)
        gp, gp45 = group_probs(p), group_probs(p45)
        thr = ltt_limit(p, gp, y, cal, groups=True)
        lim = per_date_limits(p, y, cal)
        thr_c = ltt_limit(p, gp, y, cal, groups=False)
        thr_a = ltt_limit(p, gp, y, cal & annual, groups=True)
        thr_raw = ltt_limit(p_raw, gp_raw, y, cal, groups=True)
        for name, t, res, data in [
            ("trust", thr, lambda t: ledger(p, gp, y, t, True), chk),
            ("trust, no confidence correction", thr_raw, lambda t: ledger(p_raw, gp_raw, y, t, True), chk),
            ("crop only", thr_c, lambda t: ledger(p, gp, y, t, False), chk),
            ("accept-or-delay", 0.0, lambda t: accept_or_delay(p, y, lim), chk),
            ("trust, 45 days hidden", thr, lambda t: ledger(p45, gp45, y, t, True), chk),
            ("trust, annual crops", thr_a, lambda t: ledger(p, gp, y, t, True), chk & annual),
        ]:
            if t is None:
                rows.append({"split": r, "method": name, "limit": None, "answered": 0.0})
                continue
            rows.append({"split": r, "method": name, "limit": float(t), **score(*res(t), y, data, dates, annual)})
        rows[-6]["temperatures"] = [round(x, 3) for x in temps]
        practice = tune | cal                                    # crop lists need no temperature: use both quarters
        for d in REPORT_DATES:
            i = dates.index(pd.Timestamp(d))
            per, fb = per_crop_sets(p_raw[i, practice], y[practice], p_raw[i])
            rows.append({"split": r, "method": f"crop lists, one limit per crop, {d}", **set_report(per, y, chk),
                         "crops_on_fallback": int(fb.sum())})
            rows.append({"split": r, "method": f"crop lists, one limit, {d}",
                         **set_report(one_limit_sets(p_raw[i, practice], y[practice], p_raw[i]), y, chk)})
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--models", nargs="*", default=list(MODELS), choices=MODELS)
    ap.add_argument("--seeds", nargs="*", type=int, default=[0, 1, 2])
    ap.add_argument("--splits", type=int, default=20)
    a = ap.parse_args(argv)
    dates = list(cutoff_dates()[2:])
    fields = pd.read_parquet(ROOT / "outputs" / "fields.parquet", columns=KEY + ["fold", "crop", "tile"])
    fields = fields[fields.fold == 4].sort_values(KEY).reset_index(drop=True)
    y = np.searchsorted(CROPS, fields.crop.to_numpy())
    annual = np.isin(fields.crop.to_numpy(), ANNUAL_CROPS)
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "trust_results.json"
    res = json.loads(path.read_text()) if path.exists() else []
    res = [r for r in res if not (r["model"] in a.models and r["seed"] in a.seeds)]
    for m in a.models:
        for s in a.seeds:
            p, p45 = load(m, s, 0, dates, fields), load(m, s, 45, dates, fields)
            rows = [{"model": m, "seed": s, **r} for r in run(p, p45, y, fields.patch.to_numpy(), dates, a.splits, annual)]
            res += rows
            path.write_text(json.dumps(res, indent=1))
            d = pd.DataFrame(rows)
            main_rows = d[d.method.isin(["trust", "crop only", "accept-or-delay"])]
            print(m, s, main_rows.groupby("method")[["limit", "right", "answered", "annual_group_by_2019-05-01"]].mean().round(3).to_dict("index"), flush=True)


if __name__ == "__main__":
    main()
