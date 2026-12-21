"""Module 2, step 2: train swappable classifiers with cloud practice, and save only their probabilities.

Guide, step 2 (docs/module2_guide.md). The classifier is a part we can swap: every model writes the same table,
and everything after this step (trust layer, exam, crop map) reads only that table.

Training (folds 1-3): every field as it was, plus one practice copy with the clear images of its last 15, 30, 45
or 60 days hidden, picked at random per field (D-38, as in the pilot). The pick depends on the seed.
Prediction (fold 4 only): every field as it was, and with its last 45 days hidden (the paired cloud test).
Fold 5 is never read here.

Reads the feature tables from features.py (run it first):
    .venv/bin/python code/module2_classification/features.py --hide 0 15 30 45 60
Then:
    .venv/bin/python code/module2_classification/train.py                       # all dates, 4 models, seeds 0 1 2
    .venv/bin/python code/module2_classification/train.py --dates 2019-04-01 --models forest --seeds 0

Writes one file per date, model and seed to outputs/module2/preds/ (read the folder as one table:
pd.read_parquet("outputs/module2/preds")) with columns
    patch, field, fold, cutoff_date, model, seed, hidden_days, p_crop1 .. p_crop18
and a summary per run to outputs/module2/train_log.json. Files that exist are skipped unless --force.
"""

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "code" / "data_kit"))
from cutoff import cutoff_dates  # noqa: E402

FEAT = ROOT / "outputs" / "module2" / "features"
PREDS = ROOT / "outputs" / "module2" / "preds"
LOG = ROOT / "outputs" / "module2" / "train_log.json"
KEY = ["patch", "field"]
CROPS = np.arange(1, 19)                  # classes 1-18; 0 (background) and 19 (void) are never fields
PRACTICE = (15, 30, 45, 60)               # D-38
TEST_HIDE = 45                            # paired cloud test
TRAIN_FOLDS, EVAL_FOLD = (1, 2, 3), 4
P_COLS = [f"p_crop{c}" for c in CROPS]


def make_model(name, seed):
    """The four pilot families, with the pilot's settings. Linear is deterministic: only its practice copies vary."""
    prep = lambda: (SimpleImputer(strategy="median", add_indicator=True, keep_empty_features=True), StandardScaler())  # noqa: E731
    if name == "linear":
        return make_pipeline(*prep(), LogisticRegression(max_iter=300, C=0.1))
    if name == "forest":
        return make_pipeline(SimpleImputer(strategy="constant", fill_value=-99, keep_empty_features=True),
                             RandomForestClassifier(300, min_samples_leaf=3, n_jobs=-1, random_state=seed))
    if name == "boosting":
        return HistGradientBoostingClassifier(max_iter=80, learning_rate=0.1, max_leaf_nodes=31, random_state=seed)
    if name == "network":
        return make_pipeline(*prep(), MLPClassifier((128, 64), alpha=1e-3, early_stopping=True, max_iter=60, random_state=seed))
    raise ValueError(name)


MODELS = ("linear", "forest", "boosting", "network")


def full_probs(m, X):
    """Probabilities for all 18 crops, zero for a crop never seen in training."""
    p = np.zeros((len(X), len(CROPS)), dtype="float32")
    p[:, np.searchsorted(CROPS, m.classes_)] = m.predict_proba(X)
    return p


def practice_copy(tables, seed):
    """One copy of every field with a random amount of recent clear images hidden (same pick for every model)."""
    pick = np.random.default_rng(seed).integers(len(PRACTICE), size=len(tables[0]))
    out = tables[PRACTICE[0]].copy()
    for i, h in enumerate(PRACTICE[1:], start=1):
        out.loc[pick == i] = tables[h].loc[pick == i].to_numpy()
    return out


def fit_predict(name, seed, X_train, y_train, X_eval):
    m = make_model(name, seed)
    m.fit(X_train, y_train)
    return {h: full_probs(m, X) for h, X in X_eval.items()}


def read_features(t, h, fields):
    p = FEAT / f"{t.date()}_hide{h}.parquet"
    if not p.exists():
        sys.exit(f"Missing {p.name}. Run features.py with --hide 0 15 30 45 60 first.")
    X = pd.read_parquet(p).set_index(KEY)
    return X.reindex(pd.MultiIndex.from_frame(fields[KEY]))


def summary(fields_eval, age, probs):
    """Accuracy with and without the last 45 days, on fields that really had a recent clear image (pilot rule)."""
    y = fields_eval.crop.to_numpy()
    recent = (age <= 20).to_numpy()
    yhat = {h: CROPS[p.argmax(1)] for h, p in probs.items()}
    acc = {h: float((yhat[h][recent] == y[recent]).mean()) for h in yhat}
    return {"macro_f1": round(float(f1_score(y, yhat[0], average="macro")), 4),
            "accuracy_recent": round(acc[0], 4), "accuracy_recent_hidden45": round(acc[TEST_HIDE], 4),
            "cloud_cost_points": round(100 * (acc[0] - acc[TEST_HIDE]), 2), "n_recent": int(recent.sum())}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dates", nargs="*", help="cut-off dates (default: the D-21 grid from 1 October 2018)")
    ap.add_argument("--models", nargs="*", default=list(MODELS), choices=MODELS)
    ap.add_argument("--seeds", nargs="*", type=int, default=[0, 1, 2])
    ap.add_argument("--force", action="store_true", help="redo files that already exist")
    a = ap.parse_args(argv)
    dates = pd.to_datetime(a.dates) if a.dates else cutoff_dates()[2:]     # 1 and 15 Sept 2018 have no images

    fields = pd.read_parquet(ROOT / "outputs" / "fields.parquet", columns=KEY + ["fold", "crop"])
    fields = fields[fields.fold.isin(TRAIN_FOLDS + (EVAL_FOLD,))].sort_values(KEY).reset_index(drop=True)
    assert fields.crop.between(1, 18).all()
    tr, ev = fields.fold.isin(TRAIN_FOLDS).to_numpy(), (fields.fold == EVAL_FOLD).to_numpy()
    y_train = fields.crop.to_numpy()[tr]
    PREDS.mkdir(parents=True, exist_ok=True)
    log = json.loads(LOG.read_text()) if LOG.exists() else {}

    for t in dates:
        tables = {h: read_features(t, h, fields) for h in (0, *PRACTICE)}
        cols = list(tables[0].columns)
        X_eval = {0: tables[0][ev], TEST_HIDE: tables[TEST_HIDE][ev][cols]}
        for seed in a.seeds:
            practice = practice_copy({h: tables[h][cols] for h in (0, *PRACTICE)}, seed)
            X_train = pd.concat([tables[0][tr], practice[tr]])
            for name in a.models:
                path = PREDS / f"{t.date()}_{name}_s{seed}.parquet"
                if path.exists() and not a.force:
                    continue
                t0 = time.time()
                probs = fit_predict(name, seed, X_train, np.r_[y_train, y_train], X_eval)
                parts = []
                for h, p in probs.items():
                    d = fields.loc[ev, KEY + ["fold"]].reset_index(drop=True)
                    d["cutoff_date"], d["model"], d["seed"], d["hidden_days"] = t, name, seed, h
                    parts.append(pd.concat([d, pd.DataFrame(p, columns=P_COLS)], axis=1))
                pd.concat(parts, ignore_index=True).to_parquet(path, index=False)
                key = f"{t.date()}_{name}_s{seed}"
                log[key] = {**summary(fields[ev], X_eval[0]["age"], probs), "seconds": round(time.time() - t0)}
                LOG.write_text(json.dumps(log, indent=1))
                print(key, log[key], flush=True)


if __name__ == "__main__":
    main()
