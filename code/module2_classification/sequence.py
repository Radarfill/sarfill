"""Module 2, step 2: the fifth classifier, a sequence model made for satellite time series (guide, step 2).

The four models in train.py read monthly summaries. This one reads every observation in date order: each clear
optical image and each radar pass is one "page" (token) with its date. It is a small Lightweight Temporal
Attention Encoder (L-TAE; Garnot & Landrieu 2020, from the PASTIS authors): learned "master queries" pick the
dates that matter, which is cheap enough for a laptop CPU.

Past only (CLAUDE.md rule 2, D-44):
  - At cut-off t a field's pages dated after t are masked out; with `hide`, its clear optical pages of the last
    `hide` days are masked too (radar never is). Masked pages get attention weight exactly zero, and the batch is
    cut to the longest past sequence, so values after t never enter the computation.
  - The model is trained date by date. At the first date it learns from scratch; at each later date it starts
    from the previous date's weights and trains a few more epochs on data up to that date. The model used at t has
    therefore never seen anything dated after t, even from other fields.
  - Scaling uses fixed constants written below (typical ranges for cropland), not statistics of the data.
Cloud practice (D-38, as for the other models): in every epoch each training field is seen as it was (half the
time) or with the clear images of its last 15, 30, 45 or 60 days hidden.

Prediction and output are exactly as in train.py: fold 4 as-is and with 45 days hidden, one file per date and
seed in outputs/module2/preds/ (model name "sequence"), summary in outputs/module2/train_log.json.

    .venv/bin/python code/module2_classification/sequence.py                 # all dates, seeds 0 1 2
    .venv/bin/python code/module2_classification/sequence.py --seeds 0 --dates 2018-10-01 2018-10-15

Each (seed, date) model is saved in outputs/module2/sequence/ so an interrupted run continues where it stopped.
Fold 5 is never read here.
"""

import argparse
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from torch import nn

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "code" / "data_kit"))
sys.path.insert(0, str(HERE))
from cutoff import SEASON_END, SEASON_START, cutoff_dates, load_curves  # noqa: E402
from features import MAX_CLOUD, OPT, SAR  # noqa: E402
from train import CROPS, EVAL_FOLD, KEY, LOG, P_COLS, PRACTICE, PREDS, TEST_HIDE, TRAIN_FOLDS, read_features, summary  # noqa: E402

OUT = ROOT / "outputs" / "module2" / "sequence"
SENSORS = ("S2", "S1A", "S1D")
CHANNELS = [f"S2_{c}" for c in OPT] + [f"{o}_{c}" for o in SENSORS[1:] for c in SAR]
# Fixed scaling (centre, spread), chosen from typical cropland values, not from the data (D-44).
SCALE = {"ndvi": (0.4, 0.3), "ndre": (0.25, 0.2), "B4": (0.08, 0.06), "B8": (0.3, 0.12), "B11": (0.22, 0.08),
         "B12": (0.14, 0.07), "VV": (-11.0, 4.0), "VH": (-18.0, 4.0), "ratio": (7.0, 3.0)}
FIRST_EPOCHS, NEXT_EPOCHS = 10, 3
BATCH, LR = 256, 1e-3


# ----------------------------------------------------------------------------------------------- pages
def day_of(t):
    return (pd.Timestamp(t) - SEASON_START).days


def pages(curves, fields):
    """Every field's observations in date order, padded: values (N, L, 12), day (N, L), sensor (N, L; -1 = pad).
    Optical pages are clear images only (D-18). Uses the whole table: cut-off and hiding are applied by masks."""
    s2 = curves[(curves.sensor == "S2") & (curves.cloud_frac <= MAX_CLOUD) & curves.ndvi.notna()]
    s1 = curves[curves.sensor.isin(SENSORS[1:])].dropna(subset=SAR)
    d = pd.concat([s2, s1], ignore_index=True)
    d = d[d.date <= SEASON_END]
    row = pd.Series(np.arange(len(fields)), index=pd.MultiIndex.from_frame(fields[KEY]))
    d = d.assign(row=row.reindex(pd.MultiIndex.from_frame(d[KEY])).to_numpy())
    d = d[d.row.notna()]
    d["sid"] = d.sensor.map({s: i for i, s in enumerate(SENSORS)}).astype("int8")
    d = d.sort_values(["row", "date", "sid"], kind="stable")
    d["pos"] = d.groupby("row").cumcount()
    n, L = len(fields), int(d.pos.max()) + 1 if len(d) else 1
    X = np.zeros((n, L, len(CHANNELS)), dtype="float16")
    day = np.zeros((n, L), dtype="int16")
    sensor = np.full((n, L), -1, dtype="int8")
    r, p = d.row.to_numpy().astype(int), d.pos.to_numpy()
    day[r, p] = (d.date - SEASON_START).dt.days.to_numpy()
    sensor[r, p] = d.sid.to_numpy()
    for i, s in enumerate(SENSORS):
        m = (d.sid == i).to_numpy()
        cols = OPT if s == "S2" else SAR
        first = 0 if s == "S2" else len(OPT) + (i - 1) * len(SAR)
        for j, c in enumerate(cols):
            centre, spread = SCALE[c]
            # a band missing on an otherwise good page is set to its typical value (0 after scaling)
            X[r[m], p[m], first + j] = np.nan_to_num(np.clip((d[c].to_numpy()[m] - centre) / spread, -10, 10))
    return {"X": X, "day": day, "sensor": sensor}


def pages_by_fold(fields):
    """pages() for every field, reading the curves one fold at a time to keep memory low. Same result."""
    cols = KEY + ["sensor", "date", "cloud_frac"] + OPT + SAR
    parts = {}
    for f in sorted(fields.fold.unique()):
        sub = fields[fields.fold == f]
        parts[f] = (sub.index.to_numpy(), pages(load_curves(folds=[int(f)], columns=cols), sub.reset_index(drop=True)))
    L = max(p["day"].shape[1] for _, p in parts.values())
    n = len(fields)
    P = {"X": np.zeros((n, L, len(CHANNELS)), "float16"), "day": np.zeros((n, L), "int16"),
         "sensor": np.full((n, L), -1, "int8")}
    for rows, p in parts.values():
        w = p["day"].shape[1]
        for k in P:
            P[k][rows, :w] = p[k]
    return P


def valid_mask(day, sensor, t, hide):
    """Pages known at cut-off t; with `hide` (one value or one per field), recent clear optical pages removed."""
    td = day_of(t)
    hide = np.broadcast_to(np.asarray(hide), (day.shape[0],))[:, None]
    return (sensor >= 0) & (day <= td) & ~((sensor == 0) & (day > td - hide))


def past_length(day, sensor, t):
    """Pages are in date order, so everything dated <= t sits in the first `past_length` columns."""
    known = (sensor >= 0) & (day <= day_of(t))
    return max(1, int(known.sum(1).max())) if known.size else 1


# ----------------------------------------------------------------------------------------------- model
class Student(nn.Module):
    """Lightweight temporal attention: per head, one learned query scores every page; the pages' values are
    averaged with those weights; a small network turns the result into 18 crop scores."""

    def __init__(self, n_in=len(CHANNELS), d=64, heads=4, dk=8, n_cls=len(CROPS)):
        super().__init__()
        self.d, self.heads, self.dk = d, heads, dk
        self.inp = nn.Linear(n_in + len(SENSORS), d)
        self.norm = nn.LayerNorm(d)
        self.key = nn.Linear(d, heads * dk)
        self.query = nn.Parameter(torch.randn(heads, dk) * 0.1)
        self.head = nn.Sequential(nn.LayerNorm(d), nn.Linear(d, 128), nn.ReLU(), nn.Dropout(0.2), nn.Linear(128, n_cls))
        freq = torch.exp(-math.log(1000.0) * torch.arange(0, d, 2) / d)
        self.register_buffer("freq", freq)

    def position(self, day):
        a = day.float()[..., None] * self.freq
        return torch.cat([a.sin(), a.cos()], -1)

    def forward(self, x, sensor, day, valid):
        # pages not known at t (future, hidden, padding) are wiped before any arithmetic, so their values
        # cannot reach the output or the gradients (0 * NaN would otherwise give NaN)
        x = x.masked_fill(~valid[..., None], 0.0)
        day = day.masked_fill(~valid, 0)
        sensor = sensor.masked_fill(~valid, -1)
        onehot = nn.functional.one_hot(sensor.clamp(min=0).long(), len(SENSORS)).float()
        h = self.norm(self.inp(torch.cat([x, onehot], -1))) + self.position(day)
        B, L, _ = h.shape
        score = (self.key(h).view(B, L, self.heads, self.dk) * self.query).sum(-1) / math.sqrt(self.dk)
        score = score.masked_fill(~valid[..., None], float("-inf"))
        w = torch.softmax(score, dim=1).nan_to_num(0.0)           # a field with no page yet: all weights zero
        v = h.masked_fill(~valid[..., None], 0.0).view(B, L, self.heads, self.d // self.heads)
        return self.head((w[..., None] * v).sum(1).reshape(B, self.d))


def _tensors(P, idx, L, t, hide):
    x = torch.from_numpy(P["X"][idx, :L].astype("float32"))
    day = torch.from_numpy(P["day"][idx, :L].astype("int64"))
    sensor = torch.from_numpy(P["sensor"][idx, :L].astype("int64"))
    valid = torch.from_numpy(valid_mask(P["day"][idx, :L], P["sensor"][idx, :L], t, hide))
    return x, sensor, day, valid


def train_at(model, P, y, train_idx, t, epochs, seed):
    """A few epochs on the training fields, with pages up to t only, half of them with a practice hide."""
    L = past_length(P["day"][train_idx], P["sensor"][train_idx], t)
    known = valid_mask(P["day"][train_idx, :L], P["sensor"][train_idx, :L], t, 0).any(1)
    idx = train_idx[known]                                        # fields with at least one page by t
    if len(idx) == 0:
        return model
    rng = np.random.default_rng([seed, day_of(t)])
    torch.manual_seed(int(rng.integers(2**31)))
    opt = torch.optim.AdamW(model.parameters(), lr=LR, weight_decay=1e-4)
    loss_fn = nn.CrossEntropyLoss()
    target = torch.from_numpy(np.searchsorted(CROPS, y[idx]).astype("int64"))
    model.train()
    for _ in range(epochs):
        order = rng.permutation(len(idx))
        hide = np.where(rng.random(len(idx)) < 0.5, 0, rng.choice(PRACTICE, len(idx)))
        for b in range(0, len(idx), BATCH):
            k = order[b:b + BATCH]
            out = model(*_tensors(P, idx[k], L, t, hide[k]))
            loss = loss_fn(out, target[k])
            opt.zero_grad()
            loss.backward()
            opt.step()
    return model


@torch.no_grad()
def predict(model, P, idx, t, hide):
    model.eval()
    L = past_length(P["day"][idx], P["sensor"][idx], t)
    out = [torch.softmax(model(*_tensors(P, idx[b:b + 4096], L, t, hide)), -1) for b in range(0, len(idx), 4096)]
    return torch.cat(out).numpy().astype("float32") if out else np.zeros((0, len(CROPS)), "float32")


def run_chain(P, y, train_idx, eval_idx, dates, seed, model=None, start=0, on_date=None):
    """Train date by date (each date continues from the previous one) and predict at every date."""
    torch.manual_seed(seed)
    model = model or Student()
    results = {}
    for k, t in enumerate(dates):
        if k < start:
            continue
        train_at(model, P, y, train_idx, t, FIRST_EPOCHS if k == 0 else NEXT_EPOCHS, seed)
        results[t] = {h: predict(model, P, eval_idx, t, h) for h in (0, TEST_HIDE)}
        if on_date:
            on_date(t, model, results[t])
    return results


# ----------------------------------------------------------------------------------------------- run
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dates", nargs="*", help="cut-off dates, in order (default: the D-21 grid from 1 October 2018)")
    ap.add_argument("--seeds", nargs="*", type=int, default=[0, 1, 2])
    ap.add_argument("--threads", type=int, default=8)
    a = ap.parse_args(argv)
    torch.set_num_threads(a.threads)
    dates = sorted(pd.to_datetime(a.dates)) if a.dates else list(cutoff_dates()[2:])

    fields = pd.read_parquet(ROOT / "outputs" / "fields.parquet", columns=KEY + ["fold", "crop"])
    fields = fields[fields.fold.isin(TRAIN_FOLDS + (EVAL_FOLD,))].sort_values(KEY).reset_index(drop=True)
    OUT.mkdir(parents=True, exist_ok=True)
    cache = OUT / "pages.npz"
    if cache.exists():
        P = dict(np.load(cache))
    else:
        P = pages_by_fold(fields)
        np.savez(cache, **P)
    print("pages:", P["X"].shape, flush=True)
    y = fields.crop.to_numpy()
    train_idx = np.flatnonzero(fields.fold.isin(TRAIN_FOLDS).to_numpy())
    eval_idx = np.flatnonzero((fields.fold == EVAL_FOLD).to_numpy())
    ev = fields.iloc[eval_idx].reset_index(drop=True)
    PREDS.mkdir(parents=True, exist_ok=True)
    log = json.loads(LOG.read_text()) if LOG.exists() else {}

    for seed in a.seeds:
        # continue after the last date whose model and predictions are both saved
        start, model = 0, None
        for k, t in enumerate(dates):
            ck, pr = OUT / f"s{seed}_{t.date()}.pt", PREDS / f"{t.date()}_sequence_s{seed}.parquet"
            if ck.exists() and pr.exists():
                start, model = k + 1, Student()
                model.load_state_dict(torch.load(ck))
        clock = [time.time()]

        def save(t, model, probs, seed=seed, clock=clock):
            torch.save(model.state_dict(), OUT / f"s{seed}_{t.date()}.pt")
            parts = []
            for h, p in probs.items():
                d = ev[KEY + ["fold"]].copy()
                d["cutoff_date"], d["model"], d["seed"], d["hidden_days"] = t, "sequence", seed, h
                parts.append(pd.concat([d, pd.DataFrame(p, columns=P_COLS)], axis=1))
            pd.concat(parts, ignore_index=True).to_parquet(PREDS / f"{t.date()}_sequence_s{seed}.parquet", index=False)
            age = read_features(t, 0, ev)["age"]
            key = f"{t.date()}_sequence_s{seed}"
            log[key] = {**summary(ev, age, probs), "seconds": round(time.time() - clock[0])}
            clock[0] = time.time()
            LOG.write_text(json.dumps(log, indent=1))
            print(key, log[key], flush=True)

        if start < len(dates):
            run_chain(P, y, train_idx, eval_idx, dates, seed, model=model, start=start, on_date=save)


if __name__ == "__main__":
    main()
