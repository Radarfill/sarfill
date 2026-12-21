"""Module 2 pilot, step 3: does practising with hidden images make every classifier cope better with cloud?

Plain training sees each training field once, as it was. Practice training adds a second copy of each field
with its last 15, 30, 45 or 60 days of clear images removed. Tested on fold 4: the same fields, as they were
and with the last 45 days hidden. Also without radar. Train folds 1-2. Fold 5 is never read.

    .venv/bin/python code/module2_classification/pilot_gaps.py     # about 15 minutes
Writes outputs/module2/pilot_gaps.json
"""
import json

import numpy as np
import pandas as pd

from pilot import KEY, OPT, RES, SAR, features, load_curves, models

HIDES = [15, 30, 45, 60]
curves = load_curves(folds=[1, 2, 4], columns=KEY + ["sensor", "date", "cloud_frac"] + OPT + SAR)
f = pd.read_parquet(RES / "pilot_fields.parquet")
f = f[f.fold != 3].reset_index(drop=True)
idx, y = pd.MultiIndex.from_frame(f[KEY]), f.crop.to_numpy()
tr, ev = (f.fold <= 2).to_numpy(), (f.fold == 4).to_numpy()
out = []
for t in ["2019-02-01", "2019-04-01", "2019-06-01"]:
    X = features(curves, t).reindex(idx)
    H = {h: features(curves, t, h).reindex(idx)[X.columns] for h in HIDES}
    pick = np.random.default_rng(0).integers(len(HIDES), size=len(f))
    Xg = sum(H[h].fillna(0).mul(pick == i, axis=0) for i, h in enumerate(HIDES))
    Xg = Xg.where(~sum((H[h].isna()).mul(pick == i, axis=0).astype(int) for i, h in enumerate(HIDES)).astype(bool))
    recent = ev & (X["age"] <= 20).to_numpy()                     # fields that really had a recent clear image
    optical = [c for c in X.columns if not c.startswith("S1")]
    for name in models():
        for mode, cols in [("plain", list(X.columns)), ("practice", list(X.columns)), ("practice, no radar", optical)]:
            m = models()[name]
            if mode == "plain":
                m.fit(X[tr][cols], y[tr])
            else:
                m.fit(pd.concat([X[tr][cols], Xg[tr][cols]]), np.r_[y[tr], y[tr]])
            seen, hid = m.predict(X[recent][cols]), m.predict(H[45][recent][cols])
            out.append(dict(t=t, model=name, mode=mode, n=int(recent.sum()), seen=round(float((seen == y[recent]).mean()), 4),
                            hidden=round(float((hid == y[recent]).mean()), 4)))
            print(out[-1], flush=True)
(RES / "pilot_gaps.json").write_text(json.dumps(out, indent=1))
