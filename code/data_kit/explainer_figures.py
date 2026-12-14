"""Figures for docs/project_explained.md (the teacher-style explainer).

    .venv/bin/python code/data_kit/explainer_figures.py

Real data only. Module 1 and Module 2 panels are *first-look baselines* (carry-forward + Mondrian
conformal; a small gradient-boosting classifier). They use folds 1-4 only: train 1-2, calibrate 3,
show 4. Fold 5 (test) is not touched.
"""

import json

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import ListedColormap  # noqa: E402

from conformal import MondrianClassifier, MondrianRegressor, coverage_report, interval_covered, set_covered  # noqa: E402
from cutoff import cutoff, load_curves  # noqa: E402
from pastis_starter import CLASS_NAMES, DATA, GRID, INK, INK_MUTED, OUT, SLOTS, load_metadata, parse_dates  # noqa: E402

ROOT = OUT.parent
FIG = ROOT / "docs" / "figures"
PATCH = 40064
CLEAR_T, CLOUDY_T = "2019-06-29", "2019-07-09"
BLUE, ORANGE, GREEN, YELLOW = SLOTS[0], SLOTS[1], SLOTS[2], SLOTS[3]
plt.rcParams.update({"font.size": 9, "axes.edgecolor": GRID, "axes.labelcolor": INK_MUTED,
                     "xtick.color": INK_MUTED, "ytick.color": INK_MUTED, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
                     "axes.titlelocation": "left", "axes.titlecolor": INK, "axes.titlesize": 10})
MONTHS = mdates.DateFormatter("%b %y")
stats = {}


def rgb(img):
    return np.clip(img[[2, 1, 0]].transpose(1, 2, 0) / 3000, 0, 1)


# ------------------------------------------------------------------ 1. clouds vs radar
def fig_clouds_radar(meta):
    d2 = parse_dates(meta[PATCH]["dates-S2"])
    d1 = parse_dates(meta[PATCH]["dates-S1A"])
    s2 = np.load(DATA / "DATA_S2" / f"S2_{PATCH}.npy", mmap_mode="r")
    s1 = np.load(DATA / "DATA_S1A" / f"S1A_{PATCH}.npy", mmap_mode="r")
    tc, tz = d2.get_loc(pd.Timestamp(CLEAR_T)), d2.get_loc(pd.Timestamp(CLOUDY_T))
    p = int(np.flatnonzero(d1 <= pd.Timestamp(CLOUDY_T))[-1])          # last radar pass on or before
    sem = np.load(DATA / "ANNOTATIONS" / f"TARGET_{PATCH}.npy")[0]
    fig, ax = plt.subplots(1, 4, figsize=(12, 3.4), dpi=130)
    ax[0].imshow(rgb(np.asarray(s2[tc], float)))
    ax[0].set_title(f"Optical, {d2[tc]:%d %b %Y}\nclear day")
    ax[1].imshow(rgb(np.asarray(s2[tz], float)))
    ax[1].set_title(f"Optical, {d2[tz]:%d %b %Y}\nclouds hide most fields")
    stack = np.asarray(s1[p - 3:p + 1, :2], float)                    # last 4 passes up to the cloudy day
    lin = np.where(stack == 0, np.nan, 10 ** (stack / 10))
    db = 10 * np.log10(np.nanmean(lin, axis=0))                        # (2, H, W): VV, VH
    norm = lambda x, a, b: np.clip((x - a) / (b - a), 0, 1)  # noqa: E731
    ax[2].imshow(np.dstack([norm(db[0], -16, -4), norm(db[1], -24, -12), norm(db[0] - db[1], 4, 12)]))
    ax[2].set_title(f"Radar, 4 passes up to {d1[p]:%d %b %Y}\nsees through the clouds")
    shown = [c for c in np.unique(sem) if 0 < c < 19]
    top = sorted(shown, key=lambda c: -(sem == c).sum())[:4]
    lut = np.full(20, 5)
    for i, c in enumerate(top):
        lut[c] = i
    lut[0] = 4
    ax[3].imshow(lut[sem], cmap=ListedColormap([BLUE, ORANGE, GREEN, YELLOW, "#f0efec", "#9b9a94"]),
                 vmin=-0.5, vmax=5.5, interpolation="nearest")
    ax[3].set_title("Ground truth: crop of each field")
    from matplotlib.patches import Patch
    ax[3].legend(handles=[Patch(color=c, label=CLASS_NAMES[k]) for c, k in zip([BLUE, ORANGE, GREEN, YELLOW], top)]
                 + [Patch(color="#9b9a94", label="other crops")], fontsize=7, loc="upper left",
                 bbox_to_anchor=(1.0, 1.0), frameon=False)
    for a in ax:
        a.set_xticks([])
        a.set_yticks([])
        a.grid(False)
    fig.suptitle(f"One patch (1.28 km x 1.28 km, Alsace, patch {PATCH}) on two days ten days apart",
                 x=0.01, ha="left", color=INK, fontsize=11)
    fig.tight_layout()
    fig.savefig(FIG / "explain_1_clouds_vs_radar.png")
    plt.close(fig)


# ------------------------------------------------------------------ 2. one field's year
def pick_field(c, crop, fold_max=4):
    s2 = c[(c.sensor == "S2") & (c.crop == crop) & (c.patch == PATCH)]
    best = s2.groupby("field").ndvi.apply(lambda x: x.notna().sum()).idxmax()
    return best


def fig_field_story(c, rain):
    fid = pick_field(c, 2)
    f = c[(c.patch == PATCH) & (c.field == fid)]
    s2, s1 = f[f.sensor == "S2"], f[f.sensor == "S1A"]
    fig, ax = plt.subplots(3, 1, figsize=(10, 6.4), dpi=130, sharex=True,
                           gridspec_kw={"height_ratios": [2.2, 1.6, 0.9]})
    obs = s2[s2.ndvi.notna()]
    hid = s2[s2.ndvi.isna()]
    ax[0].plot(obs.date, obs.ndvi, color=GREEN, lw=2, marker="o", ms=4, label="clear view (observed NDVI)")
    for d in hid.date:
        ax[0].axvline(d, color="#9b9a94", lw=1.2, alpha=0.5)
    ax[0].plot([], [], color="#9b9a94", lw=1.2, label="cloudy date (no NDVI)")
    ax[0].set_ylabel("NDVI (greenness)")
    ax[0].set_ylim(0, 1)
    ax[0].legend(frameon=False, loc="upper left", ncol=2, bbox_to_anchor=(0, 1.0))
    ax[0].set_ylim(0, 1.08)
    ax[0].set_title(f"A soft winter wheat field (patch {PATCH}, field {fid}): its whole year")
    for k, d in {"sown + emerging": "2018-10-25", "growing": "2019-03-15", "harvest": "2019-07-15"}.items():
        ax[0].annotate(k, (pd.Timestamp(d), 0.03), fontsize=8, color=INK_MUTED, ha="center", va="bottom")
    ax[1].plot(s1.date, s1.VV, color=BLUE, lw=1.6, label="VV")
    ax[1].plot(s1.date, s1.VH, color=ORANGE, lw=1.6, label="VH")
    ax[1].set_ylabel("radar (dB)")
    ax[1].legend(frameon=False, loc="upper left", ncol=2)
    ax[1].set_title("Radar for the same field: a value every few days, cloud or not")
    r = rain[rain.patch == PATCH]
    ax[2].bar(r.date, r.rain_mm, color=BLUE, width=1)
    ax[2].set_ylabel("rain (mm/day)")
    ax[2].set_title("Daily rainfall (wet soil also changes radar)")
    ax[2].xaxis.set_major_formatter(MONTHS)
    ax[2].set_xlim(pd.Timestamp("2018-09-10"), pd.Timestamp("2019-11-05"))
    fig.tight_layout()
    fig.savefig(FIG / "explain_2_one_field_year.png")
    plt.close(fig)
    stats["story_field"] = dict(field=int(fid), s2_dates=len(s2), clear=len(obs), s1_passes=len(s1))


# ------------------------------------------------------------------ 3. Module 1 baseline
def carry_forward_rows(c):
    """For every observed S2 date: the last observed NDVI strictly before it (past only) and the gap."""
    s = c[(c.sensor == "S2") & c.ndvi.notna()].sort_values(["patch", "field", "date"])
    g = s.groupby(["patch", "field"])
    s = s.assign(prev_ndvi=g.ndvi.shift(), prev_date=g.date.shift()).dropna(subset=["prev_ndvi"])
    s["gap"] = (s.date - s.prev_date).dt.days
    s["bucket"] = pd.cut(s.gap, [0, 10, 20, 40, 400], labels=["5-10 d", "11-20 d", "21-40 d", "41+ d"])
    return s


def fig_module1(c):
    s = carry_forward_rows(c)
    cal, ev = s[s.fold == 3], s[s.fold == 4]
    m = MondrianRegressor(0.10).fit(np.abs(cal.ndvi - cal.prev_ndvi), cal.bucket.astype(str))
    lo, hi = m.interval(ev.prev_ndvi.to_numpy(), ev.bucket.astype(str))
    rep = coverage_report(interval_covered(ev.ndvi, lo, hi), hi - lo, ev.bucket.astype(str), 0.10)
    stats["module1_carry_forward"] = rep.round(3).to_dict("records")

    order = ["5-10 d", "11-20 d", "21-40 d", "41+ d"]
    rep = rep.set_index("group").loc[order].reset_index()

    # example: the corn field from figure 5's patch region, whole season, its two longest gaps
    ex = c[(c.fold == 4) & (c.crop == 3) & (c.sensor == "S2")]
    obs = ex[ex.ndvi.notna() & ex.date.between("2019-03-01", "2019-10-15")]
    longest = obs.sort_values("date").groupby(["patch", "field"]).date.apply(lambda d: d.diff().dt.days.max())
    key = longest[(longest >= 35) & (longest <= 60)].index[0]
    f = ex[(ex.patch == key[0]) & (ex.field == key[1]) & ex.date.between("2019-02-01", "2019-10-15")]
    f = f.sort_values("date")
    o = f[f.ndvi.notna()].reset_index(drop=True)
    gap_len = o.date.diff().dt.days.fillna(0)
    ends = gap_len.nlargest(2).index.sort_values()

    fig, ax = plt.subplots(1, 2, figsize=(12, 3.9), dpi=130, gridspec_kw={"width_ratios": [1.6, 1]})
    a = ax[0]
    a.plot(o.date, o.ndvi, color=GREEN, lw=1.5, marker="o", ms=4, label="clear views (what really happened)")
    first = True
    for e in ends:
        last, nxt = o.iloc[e - 1], o.iloc[e]
        hidden = f[(f.date > last.date) & (f.date < nxt.date)]
        days = (hidden.date - last.date).dt.days
        q = m.quantile(pd.cut(days, [0, 10, 20, 40, 400], labels=order).astype(str))
        a.axvspan(last.date, nxt.date, color="#9b9a94", alpha=0.12, lw=0)
        a.plot(hidden.date, np.full(len(hidden), last.ndvi), color=BLUE, lw=2, marker="s", ms=4,
               label="fill on each cloudy date (carry-forward)" if first else None)
        a.fill_between(hidden.date, last.ndvi - q, last.ndvi + q, color=BLUE, alpha=0.18, lw=0,
                       label="90 % band (Mondrian conformal)" if first else None)
        first = False
        inside = abs(nxt.ndvi - last.ndvi) <= q[-1] if len(q) else True
        a.annotate("band holds" if inside else "missed: the field changed\ninside the gap (an 'event gap')",
                   (nxt.date, nxt.ndvi), textcoords="offset points", xytext=(6, -22 if nxt.ndvi > 0.5 else 8),
                   fontsize=8, color=INK)
    a.set_ylim(0, 1.05)
    a.set_ylabel("NDVI")
    a.xaxis.set_major_formatter(MONTHS)
    a.legend(frameon=False, loc="upper left", fontsize=8)
    a.set_title("A corn field (fold 4) and its two longest cloud gaps: past-only fill + band")
    b = ax[1]
    x = np.arange(len(rep))
    b.bar(x, rep.coverage * 100, color=BLUE, width=0.6)
    b.axhline(90, color=INK, lw=1)
    b.text(len(rep) - 0.5, 91, "target 90 %", ha="right", fontsize=8, color=INK)
    for k, r in rep.iterrows():
        b.text(k, r.coverage * 100 - 6, f"{r.coverage * 100:.0f} %\n±{r.mean_size / 2:.2f}", ha="center",
               color="white", fontsize=8, va="top")
    b.set_xticks(x, rep.group)
    b.set_ylim(0, 100)
    b.set_xlabel("days since the last clear view")
    b.set_ylabel("% of true values inside the band")
    b.set_title("Band holds 90 % in every gap group\n(width ± grows with the gap)")
    fig.tight_layout()
    fig.savefig(FIG / "explain_3_module1.png")
    plt.close(fig)


# ------------------------------------------------------------------ 4. Module 2 baseline
def features_at(c, t):
    """Monthly mean NDVI, VV, VH from data dated <= t only, plus days since last clear view."""
    s = cutoff(c, t)
    s = s.assign(m=s.date.dt.to_period("M").astype(str))
    s2 = s[s.sensor == "S2"]
    s1 = s[s.sensor == "S1A"]
    nd = s2.pivot_table(index=["patch", "field"], columns="m", values="ndvi", aggfunc="mean")
    vv = s1.pivot_table(index=["patch", "field"], columns="m", values="VV", aggfunc="mean").add_prefix("VV_")
    vh = s1.pivot_table(index=["patch", "field"], columns="m", values="VH", aggfunc="mean").add_prefix("VH_")
    last = s2[s2.ndvi.notna()].groupby(["patch", "field"]).date.max()
    X = nd.add_prefix("ND_").join([vv, vh], how="outer")
    X["days_since_clear"] = (pd.Timestamp(t) - last).dt.days
    return X


def fig_module2(c, fields):
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.metrics import f1_score

    lab = fields.set_index(["patch", "field"])[["crop", "fold"]]
    dates = pd.date_range("2018-11-01", "2019-09-01", freq="MS")
    cols_all, res, sets_by_gap = None, [], []
    for t in dates:
        X = features_at(c, t)
        cols_all = sorted(set(X.columns)) if cols_all is None else sorted(set(cols_all) | set(X.columns))
        X = X.reindex(columns=sorted(X.columns)).join(lab, how="inner")
        feat = [k for k in X.columns if k not in ("crop", "fold")]
        tr, ca, ev = X[X.fold <= 2], X[X.fold == 3], X[X.fold == 4]
        clf = HistGradientBoostingClassifier(max_iter=150, learning_rate=0.1, class_weight="balanced",
                                             random_state=0).fit(tr[feat], tr.crop)
        classes = list(clf.classes_)
        y_ca = np.array([classes.index(v) for v in ca.crop])
        y_ev = np.array([classes.index(v) for v in ev.crop])
        p_ca, p_ev = clf.predict_proba(ca[feat]), clf.predict_proba(ev[feat])
        bucket = lambda d: pd.cut(d.fillna(999), [-1, 15, 45, 10000], labels=["0-15 d", "16-45 d", "46+ d"]).astype(str)  # noqa: E731
        mc = MondrianClassifier(0.10, "lac").fit(p_ca, y_ca, bucket(ca.days_since_clear))
        S = mc.predict_sets(p_ev, bucket(ev.days_since_clear))
        rep = coverage_report(set_covered(S, y_ev), S.sum(1), bucket(ev.days_since_clear), 0.10)
        f1 = f1_score(ev.crop, np.array(classes)[p_ev.argmax(1)], average="macro")
        res.append(dict(date=t, macro_f1=f1, mean_set=S.sum(1).mean(), coverage=set_covered(S, y_ev).mean(),
                        singleton=(S.sum(1) == 1).mean()))
        for _, r in rep.iterrows():
            sets_by_gap.append(dict(date=t, bucket=r.group, set_size=r.mean_size, coverage=r.coverage, n=r.n))
        print(f"  module 2 baseline {t.date()}: macro-F1 {f1:.3f}, mean set {S.sum(1).mean():.2f}", flush=True)
    res, sg = pd.DataFrame(res), pd.DataFrame(sets_by_gap)
    stats["module2_baseline"] = res.assign(date=res.date.astype(str)).round(3).to_dict("records")
    stats["module2_sets_by_gap"] = sg.assign(date=sg.date.astype(str)).round(3).to_dict("records")

    fig, ax = plt.subplots(1, 2, figsize=(12, 3.8), dpi=130)
    ax[0].plot(res.date, res.macro_f1, color=BLUE, lw=2, marker="o", ms=5)
    for _, r in res.iloc[[0, 4, 7, -1]].iterrows():
        ax[0].annotate(f"{r.macro_f1:.2f}", (r.date, r.macro_f1), textcoords="offset points", xytext=(0, 7),
                       ha="center", fontsize=8, color=INK)
    for a in ax:
        a.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[11, 1, 3, 5, 7, 9]))
    ax[0].set_ylim(0, 1)
    ax[0].set_ylabel("macro-F1 (all 18 crops weighted equally)")
    ax[0].xaxis.set_major_formatter(MONTHS)
    ax[0].set_title("How well can we name the crop, using data up to each date?")
    ax[1].plot(res.date, res.mean_set, color=ORANGE, lw=2, marker="o", ms=5)
    for _, r in res.iloc[[0, 4, 7, -1]].iterrows():
        ax[1].annotate(f"{r.mean_set:.1f} crops\n({r.singleton * 100:.0f} % sure of one)", (r.date, r.mean_set),
                       textcoords="offset points", xytext=(0, 8), ha="center", fontsize=7.5, color=INK)
    ax[1].axhline(1, color=INK, lw=1)
    ax[1].text(res.date.iloc[0], 1.1, "1 = a single crop", fontsize=8, color=INK)
    ax[1].set_ylim(0, 8)
    ax[1].set_ylabel("average number of crops in the set")
    ax[1].xaxis.set_major_formatter(MONTHS)
    ax[1].set_title(f"Honest answer: a set of crops that holds the truth\n90 % of the time "
                    f"(measured: {res.coverage.min() * 100:.0f}-{res.coverage.max() * 100:.0f} %)")
    fig.tight_layout()
    fig.savefig(FIG / "explain_4_module2.png")
    plt.close(fig)


# ------------------------------------------------------------------ 5. Module 3
def greenup(o, lo, hi):
    w = o[(o.date >= lo) & (o.date <= hi)]
    if len(w) < 3:
        return None
    k = int(w.ndvi.values.argmin())
    base = w.ndvi.values[k]
    thr = base + max(0.1, 0.2 * max(o.ndvi.max() - base, 0.2))
    after = w.iloc[k + 1:]
    hit = np.flatnonzero(after.ndvi.values >= thr)
    if not len(hit):
        return None
    return w.date.iloc[k + hit[0]], after.date.iloc[hit[0]]


def fig_module3(c, rain, fields):
    s2 = c[(c.sensor == "S2") & (c.crop == 3) & c.ndvi.notna()]
    lo, hi = pd.Timestamp("2019-03-01"), pd.Timestamp("2019-07-15")
    rows = []
    for (pid, fid), o in s2.groupby(["patch", "field"]):
        g = greenup(o.sort_values("date"), lo, hi)
        if g:
            rows.append((pid, fid, g[0], g[1]))
    gu = pd.DataFrame(rows, columns=["patch", "field", "before", "after"])
    gu["width"] = (gu.after - gu.before).dt.days
    tight = gu[gu.width <= 15].merge(fields[["patch", "field", "tile"]], on=["patch", "field"])
    stats["module3_corn_greenup"] = dict(found=len(gu), within_15d=len(tight))

    # example field: tight interval, in the example patch if possible
    ex = tight[tight.patch == PATCH]
    ex = (ex if len(ex) else tight).iloc[0]
    f = c[(c.patch == ex.patch) & (c.field == ex.field)]
    s1 = f[(f.sensor == "S1A") & f.date.between("2019-02-15", "2019-08-15")]
    o = f[(f.sensor == "S2") & f.ndvi.notna() & f.date.between("2019-02-15", "2019-08-15")]
    r = rain[(rain.patch == ex.patch) & rain.date.between("2019-02-15", "2019-08-15")]
    fig = plt.figure(figsize=(12, 5.6), dpi=130)
    gs = fig.add_gridspec(3, 2, width_ratios=[1.5, 1], height_ratios=[1.5, 1.3, 0.8])
    a0 = fig.add_subplot(gs[0, 0])
    a1 = fig.add_subplot(gs[1, 0], sharex=a0)
    a2 = fig.add_subplot(gs[2, 0], sharex=a0)
    for a in (a0, a1):
        a.axvspan(ex.before, ex.after, color=GREEN, alpha=0.15, lw=0)
    a0.plot(s1.date, s1.VV, color=BLUE, lw=1.6, marker="o", ms=3, label="VV")
    a0.plot(s1.date, s1.VH, color=ORANGE, lw=1.6, marker="o", ms=3, label="VH")
    a0.set_ylabel("radar (dB)")
    a0.legend(frameon=False, ncol=2, loc="upper right", fontsize=8)
    a0.set_title(f"A corn field in spring 2019 (patch {ex.patch}, field {ex.field}): radar pass by pass")
    a1.plot(o.date, o.ndvi, color=GREEN, lw=1.6, marker="o", ms=4)
    a1.set_ylabel("NDVI")
    a1.set_ylim(0, 1)
    a1.text(ex.after, 0.85, "  green-up seen here\n  (sowing was weeks earlier)", fontsize=8, color=INK)
    a2.bar(r.date, r.rain_mm, color=BLUE, width=1)
    a2.set_ylabel("rain (mm)")
    a2.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    for a in (a0, a1):
        plt.setp(a.get_xticklabels(), visible=False)

    b = fig.add_subplot(gs[:, 1])
    weeks = pd.date_range("2019-04-01", "2019-07-29", freq="7D")
    for i, (tile, d) in enumerate(tight.groupby("tile")):
        share = [(d.after <= w).mean() * 100 for w in weeks]
        b.plot(weeks, share, color=SLOTS[i], lw=2, label=f"{tile} ({len(d):,} fields)")
    b.set_ylim(0, 100)
    b.set_ylabel("% of corn fields already green")
    b.xaxis.set_major_locator(mdates.MonthLocator())
    b.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
    b.legend(frameon=False, fontsize=8, loc="upper left")
    b.set_title("Region-level view: cumulative green-up\n(the shape Module 3's '% sown' curve will have,\n"
                "but shifted several weeks earlier)")
    fig.tight_layout()
    fig.savefig(FIG / "explain_5_module3.png")
    plt.close(fig)


def main():
    FIG.mkdir(parents=True, exist_ok=True)
    meta = load_metadata()
    fields = pd.read_parquet(OUT / "fields.parquet")
    rain = pd.read_parquet(OUT / "rain.parquet")
    c = load_curves(columns=["patch", "field", "crop", "fold", "sensor", "date", "ndvi", "VV", "VH"],
                    folds=[1, 2, 3, 4])
    print("1 clouds vs radar")
    fig_clouds_radar(meta)
    print("2 one field")
    fig_field_story(c, rain)
    print("3 module 1")
    fig_module1(c)
    print("5 module 3")
    fig_module3(c, rain, fields)
    print("4 module 2")
    fig_module2(c, fields)
    (OUT / "explainer_stats.json").write_text(json.dumps(stats, indent=1, default=str))
    print(json.dumps({k: v for k, v in stats.items() if k != "module2_sets_by_gap"}, indent=1, default=str)[:3000])


if __name__ == "__main__":
    main()
