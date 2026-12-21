"""Picture that explains how satellite photos become table rows, for one real corn field.
Writes docs/figures/explain_photo_to_table.png"""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "dataset/PASTIS-R"
PATCH, FIELD = 40064, 52
DAYS = ["2019-05-15", "2019-05-30", "2019-06-24", "2019-07-24"]
INK, SOFT, GRID, GREEN, GREY = "#0b0b0b", "#52514e", "#e4e3df", "#1baf7a", "#8a8984"
plt.rcParams.update({"font.family": "Noto Sans", "font.size": 10})

meta = json.loads((RAW / "metadata.geojson").read_text())
prop = next(f["properties"] for f in meta["features"] if int(f["properties"]["ID_PATCH"]) == PATCH)
dates = [pd.to_datetime(str(d)) for d in prop["dates-S2"].values()]
s2 = np.load(RAW / f"DATA_S2/S2_{PATCH}.npy", mmap_mode="r")
mask = np.load(RAW / f"INSTANCE_ANNOTATIONS/INSTANCES_{PATCH}.npy") == FIELD
ys, xs = np.where(mask)
cy, cx, h = int(ys.mean()), int(xs.mean()), 22
y0, x0 = np.clip(cy - h, 0, 128 - 2 * h), np.clip(cx - h, 0, 128 - 2 * h)
win = (slice(y0, y0 + 2 * h), slice(x0, x0 + 2 * h))
c = pd.read_parquet(ROOT / "outputs/curves.parquet", filters=[("patch", "==", PATCH), ("field", "==", FIELD), ("sensor", "==", "S2")]).sort_values("date")

fig = plt.figure(figsize=(10, 8.2))
fig.text(0.04, 0.965, "1.  The raw data is PHOTOS.  One corn field (pink outline) on four days", fontsize=12.5, fontweight="bold", color=INK)
for i, d in enumerate(DAYS):
    ax = fig.add_axes([0.04 + i * 0.236, 0.655, 0.212, 0.26])
    img = np.asarray(s2[dates.index(pd.Timestamp(d))][[2, 1, 0]], float).transpose(1, 2, 0)[win] / 10000
    ax.imshow(np.clip(img / 0.22, 0, 1) ** 0.8, interpolation="nearest")
    ax.contour(mask[win], [0.5], colors="#ff2d95", linewidths=2.4)
    ax.axis("off")
    ax.set_title(f"{pd.Timestamp(d).day} {pd.Timestamp(d):%B}", fontsize=11, color=INK)

fig.text(0.04, 0.585, "2.  We measure the field in each photo and write ONE ROW", fontsize=12.5, fontweight="bold", color=INK)
ax = fig.add_axes([0.04, 0.375, 0.92, 0.19])
ax.axis("off")
say = {"2019-05-15": "bare soil", "2019-05-30": "cloud, nothing to see", "2019-06-24": "corn is growing fast", "2019-07-24": "full green corn"}
rows = []
for d in DAYS:
    r = c[c.date == d].iloc[0]
    rows.append([PATCH, FIELD, d, f"{r.cloud_frac:.0%}", "(empty)" if np.isnan(r.ndvi) else f"{r.ndvi:.2f}", say[d]])
t = ax.table(cellText=rows, colLabels=["patch", "field", "date", "hidden by cloud", "greenness (ndvi)", "what it means"], loc="center", cellLoc="center",
             colWidths=[0.11, 0.09, 0.16, 0.18, 0.2, 0.26], bbox=[0, 0, 1, 1])
t.auto_set_font_size(False)
t.set_fontsize(10.5)
for (i, j), cell in t.get_celld().items():
    cell.set_edgecolor(GRID)
    cell.get_text().set_color(INK if j < 5 else SOFT)
    if i == 0:
        cell.set_facecolor("#f1eff8" if j < 5 else "white")
        cell.get_text().set_fontweight("bold")

fig.text(0.04, 0.315, "3.  All the rows of this field together show its whole year", fontsize=12.5, fontweight="bold", color=INK)
ax = fig.add_axes([0.085, 0.065, 0.875, 0.225])
ok = c.ndvi.notna()
ax.plot(c.date[ok], c.ndvi[ok], color=GREEN, lw=2, marker="o", ms=5, mec="white")
ax.plot(c.date[~ok], np.full((~ok).sum(), 0.03), "x", color=GREY, ms=6)
ax.text(pd.Timestamp("2018-10-02"), 0.09, "x = cloudy day, no value", color=SOFT, fontsize=9.5)
ax.text(pd.Timestamp("2019-03-10"), 0.27, "bare soil", color=INK)
ax.text(pd.Timestamp("2019-06-04"), 0.5, "corn grows", color=INK, ha="right")
ax.set(ylim=(0, 1.05), ylabel="greenness", xlim=(pd.Timestamp("2018-09-10"), pd.Timestamp("2019-10-20")))
ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%b %Y"))
ax.grid(axis="y", color=GRID, lw=0.7)
ax.spines[["top", "right"]].set_visible(False)
ax.spines[["left", "bottom"]].set_color(GRID)
ax.tick_params(colors=SOFT)
fig.savefig(ROOT / "docs/figures/explain_photo_to_table.png", dpi=170)
