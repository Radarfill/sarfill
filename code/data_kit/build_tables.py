"""Build the shared Data Kit v2 tables from PASTIS-R + cloud masks.

    .venv/bin/python code/data_kit/build_tables.py --patches 10000 10001   # quick check
    .venv/bin/python code/data_kit/build_tables.py                          # all patches

Writes (all under outputs/):
    fields.parquet   one row per kept field
    curves.parquet   one row per field x sensor x date (S2, S1A, S1D)
    gaps.parquet     one row per cloud gap in a field's S2 series
    build_summary.json

Decisions applied (docs/data_decisions.md):
    D-16 keep a field if its untrimmed size >= 25 px
    D-17 1-px 4-neighbour erosion; if < 10 px remain use the untrimmed field (eroded=False)
    D-18 S2 bands averaged over clear pixels only; observed if cloud_frac <= 0.10, else bands empty
    D-19 radar averaged in linear power, back to dB; ratio = VV - VH recomputed
    D-20 S1A and S1D kept as separate sensors
    D-22 S2 pixel invalid if any band < 0 or all bands 0 (counts as "not clear")
    D-23 is_winter_crop class list; region = tile (provisional)
    D-24 S1 field value empty if more than half the field's pixels are no-data
    D-25 NDVI / NDRE computed from the field-mean reflectances
    D-26 gap definition (see make_gaps)
    D-29 snow pixels (NDSI > 0.4 and NIR > 0.11) count as not clear, like cloud

Every value in a row dated t is computed from that date's image only, so the tables themselves
contain no future information. Past-only logic belongs to the cut-off function (cutoff.py).
"""

import argparse
import json
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from scipy import ndimage

from cloud_masks import CLEAR, MASK_DIR, invalid_pixels
from pastis_starter import CLASS_NAMES, DATA, OUT, load_metadata, parse_dates

MIN_PIX = 25            # D-16
MIN_ERODED = 10         # D-17
MAX_CLOUD = 0.10        # D-18
MAX_S1_MISSING = 0.5    # D-24
NDSI_SNOW = 0.4         # D-29
PIXEL_HA = 0.01         # 10 m x 10 m
WINTER_CROPS = {2, 4, 5, 10, 11, 17}   # D-23: soft wheat, winter barley, rapeseed, triticale, durum, mixed cereal
PERMANENT = {1, 8, 16}                 # meadow, grapevine, orchard
S2_BANDS = ["B2", "B3", "B4", "B5", "B6", "B7", "B8", "B8A", "B11", "B12"]
TILE_REGION = {   # D-23 (provisional): region = tile, labelled by where it lies
    "t30uxv": "Normandy (t30uxv)",
    "t31tfj": "Lower Rhone valley (t31tfj)",
    "t31tfm": "Saone and Ain (t31tfm)",
    "t32ulu": "Alsace-Lorraine (t32ulu)",
}
CURVE_COLS = (["patch", "field", "crop", "fold", "sensor", "date", "n_pix", "eroded", "cloud_frac",
               "missing_frac", "ndvi", "ndre"] + S2_BANDS + ["VV", "VH", "ratio"])


# ---------------------------------------------------------------- fields
def patch_fields(pid):
    """Field ids, crop, size, the pixels used for averaging (label map) and centroids."""
    sem = np.load(DATA / "ANNOTATIONS" / f"TARGET_{pid}.npy", mmap_mode="r")[0]
    inst = np.load(DATA / "INSTANCE_ANNOTATIONS" / f"INSTANCES_{pid}.npy")
    rows, used = [], np.full(inst.shape, -1, dtype=np.int32)
    for fid in np.unique(inst):
        if fid == 0:
            continue
        m = inst == fid
        classes, counts = np.unique(sem[m], return_counts=True)
        crop = int(classes[np.argmax(counts)])
        n = int(m.sum())
        if crop in (0, 19) or n < MIN_PIX:
            continue
        er = ndimage.binary_erosion(m, structure=ndimage.generate_binary_structure(2, 1), border_value=0)
        eroded = int(er.sum()) >= MIN_ERODED
        use = er if eroded else m
        k = len(rows)
        used[use] = k
        r, c = np.nonzero(m)
        rows.append(dict(field=int(fid), crop=crop, n_pix_field=n, n_pix=int(use.sum()), eroded=eroded,
                         row=float(r.mean()), col=float(c.mean())))
    return pd.DataFrame(rows), used


def pixel_to_lambert(geom, row, col, size=128):
    """Bilinear map from pixel centre to EPSG:2154 using the patch footprint's corners."""
    poly = geom.geoms[0] if geom.geom_type == "MultiPolygon" else geom   # both types occur in metadata
    pts = np.asarray(poly.exterior.coords, dtype=float)[:4]              # TL, TR, BR, BL (checked: all patches)
    tl, tr, br, bl = pts
    u, v = (col + 0.5) / size, (row + 0.5) / size
    top = tl + np.outer(u, tr - tl)
    bot = bl + np.outer(u, br - bl)
    return top + (bot - top) * v[:, None]


# ---------------------------------------------------------------- per-sensor averages
def label_sums(labels, k, values, keep):
    """Sum of values per field over pixels where keep is True. values: (C, H, W) -> (C, k)."""
    sel = keep & (labels >= 0)
    lab = labels[sel]
    return np.stack([np.bincount(lab, weights=v[sel], minlength=k) for v in values]), \
        np.bincount(lab, minlength=k)


def snow_pixels(img):
    """D-29: snow/ice test on one S2 image (10, H, W), raw x10000: NDSI > 0.4 and NIR > 0.11."""
    b3, b8, b11 = img[1], img[6], img[8]
    with np.errstate(invalid="ignore", divide="ignore"):
        ndsi = (b3 - b11) / (b3 + b11)
    return (ndsi > NDSI_SNOW) & (b8 > 1100)


def s2_rows(pid, fields, used, dates):
    k = len(fields)
    s2 = np.load(DATA / "DATA_S2" / f"S2_{pid}.npy", mmap_mode="r")
    mask = np.load(MASK_DIR / f"CM_{pid}.npz")["mask"]
    n_pix = np.bincount(used[used >= 0], minlength=k)
    out = []
    for t, date in enumerate(dates):
        img = np.asarray(s2[t], dtype=np.float64)
        clear = (mask[t] == CLEAR) & ~invalid_pixels(img[None])[0] & ~snow_pixels(img)
        sums, n_clear = label_sums(used, k, img, clear)
        cloud_frac = 1 - n_clear / n_pix
        with np.errstate(invalid="ignore", divide="ignore"):
            means = sums / n_clear
        obs = cloud_frac <= MAX_CLOUD
        means[:, ~obs] = np.nan
        d = pd.DataFrame(means.T / 10000.0, columns=S2_BANDS)
        d.insert(0, "cloud_frac", cloud_frac)
        d.insert(0, "date", date)
        out.append(d)
    df = pd.concat(out, ignore_index=True)
    with np.errstate(invalid="ignore", divide="ignore"):
        df["ndvi"] = (df.B8 - df.B4) / (df.B8 + df.B4)      # D-25: from field means
        df["ndre"] = (df.B8 - df.B5) / (df.B8 + df.B5)
    df["sensor"] = "S2"
    df["k"] = np.tile(np.arange(k), len(dates))
    return df


def s1_rows(pid, fields, used, dates, sensor):
    k = len(fields)
    s1 = np.load(DATA / f"DATA_{sensor}" / f"{sensor}_{pid}.npy", mmap_mode="r")
    n_pix = np.bincount(used[used >= 0], minlength=k)
    out = []
    for t, date in enumerate(dates):
        img = np.asarray(s1[t, :2], dtype=np.float64)          # VV, VH in dB
        valid = (img[0] != 0) & (img[1] != 0) & np.isfinite(img).all(axis=0)
        lin = np.power(10.0, img / 10.0)                       # D-19
        sums, n_valid = label_sums(used, k, lin, valid)
        missing = 1 - n_valid / n_pix
        with np.errstate(invalid="ignore", divide="ignore"):
            db = 10 * np.log10(sums / n_valid)
        db[:, missing > MAX_S1_MISSING] = np.nan              # D-24
        out.append(pd.DataFrame({"date": date, "missing_frac": missing, "VV": db[0], "VH": db[1]}))
    df = pd.concat(out, ignore_index=True)
    df["ratio"] = df.VV - df.VH
    df["sensor"] = sensor
    df["k"] = np.tile(np.arange(k), len(dates))
    return df


# ---------------------------------------------------------------- gaps
def season(ts):
    return {12: "winter", 1: "winter", 2: "winter", 3: "spring", 4: "spring", 5: "spring",
            6: "summer", 7: "summer", 8: "summer"}.get(ts.month, "autumn")


def make_gaps(s2):
    """D-26. A gap is a run of one or more S2 acquisitions that are not observed (cloud_frac > 0.10).
    gap_start = last observed date before the run, gap_end = next observed date after it,
    length_days = gap_end - gap_start (days without a clear view). Runs at the start or end of the
    series are kept as open gaps (gap_start or gap_end empty, `open` = 'start' / 'end')."""
    out = []
    for (pid, fid), g in s2.groupby(["patch", "field"], sort=False):
        dates = g.date.to_numpy()
        obs = (g.cloud_frac <= MAX_CLOUD).to_numpy()
        i, n = 0, len(obs)
        while i < n:
            if obs[i]:
                i += 1
                continue
            j = i
            while j < n and not obs[j]:
                j += 1
            start = dates[i - 1] if i > 0 else pd.NaT
            end = dates[j] if j < n else pd.NaT
            out.append((pid, fid, start, end, j - i, dates[i], dates[j - 1],
                        "start" if i == 0 else ("end" if j == n else "")))
            i = j
    gaps = pd.DataFrame(out, columns=["patch", "field", "gap_start", "gap_end", "n_missed",
                                      "first_missed", "last_missed", "open"])
    gaps["length_days"] = (gaps.gap_end - gaps.gap_start).dt.days.astype("Int64")
    mid = gaps.first_missed + (gaps.last_missed - gaps.first_missed) / 2
    gaps["season"] = mid.map(season)
    return gaps


# ---------------------------------------------------------------- one patch
def build_patch(args):
    pid, props = args
    fields, used = patch_fields(pid)
    if fields.empty:
        return None
    parts = [s2_rows(pid, fields, used, parse_dates(props["dates-S2"]))]
    for sensor in ("S1A", "S1D"):
        parts.append(s1_rows(pid, fields, used, parse_dates(props[f"dates-{sensor}"]), sensor))
    curves = pd.concat(parts, ignore_index=True)
    f = fields.reset_index().rename(columns={"index": "k"})
    curves = curves.merge(f[["k", "field", "crop", "n_pix", "eroded"]], on="k").drop(columns="k")
    curves["patch"] = pid
    curves["fold"] = int(props["Fold"])
    for c in CURVE_COLS:
        if c not in curves:
            curves[c] = np.nan
    curves = curves[CURVE_COLS].sort_values(["field", "sensor", "date"], kind="stable")
    fields["patch"] = pid
    gaps = make_gaps(curves[curves.sensor == "S2"])
    return fields, curves, gaps


def to_arrow(curves):
    float_cols = [c for c in CURVE_COLS if c not in ("patch", "field", "crop", "fold", "sensor", "date",
                                                       "n_pix", "eroded")]
    c = curves.astype({"patch": "int32", "field": "int32", "crop": "int8", "fold": "int8",
                       "n_pix": "int32", **{k: "float32" for k in float_cols}})
    c["date"] = c.date.astype("datetime64[ms]")   # one fixed unit for every patch's batch
    return pa.Table.from_pandas(c, preserve_index=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--patches", type=int, nargs="*")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    assert "dataset" not in out.resolve().parts, "never write inside dataset/"

    meta = load_metadata()
    pids = args.patches or sorted(meta)
    missing = [p for p in pids if not (MASK_DIR / f"CM_{p}.npz").exists()]
    if missing:
        raise SystemExit(f"{len(missing)} patches have no cloud mask yet (e.g. {missing[:3]}); run cloud_masks.py")

    import geopandas as gpd
    geo = gpd.read_file(DATA / "metadata.geojson", columns=["ID_PATCH"]).set_index("ID_PATCH").geometry

    t0 = time.time()
    all_fields, all_gaps, writer, n_rows = [], [], None, 0
    curves_path = out / "curves.parquet"
    with Pool(args.workers) as pool:
        for i, res in enumerate(pool.imap(build_patch, [(p, meta[p]) for p in pids], chunksize=4), 1):
            if res is None:
                continue
            fields, curves, gaps = res
            tbl = to_arrow(curves)
            if writer is None:
                writer = pq.ParquetWriter(curves_path, tbl.schema, compression="zstd")
            writer.write_table(tbl)
            n_rows += len(curves)
            all_fields.append(fields)
            all_gaps.append(gaps)
            if i % 200 == 0:
                print(f"{i}/{len(pids)} patches, {n_rows:,} curve rows, {time.time() - t0:.0f} s", flush=True)
    writer.close()

    fields = pd.concat(all_fields, ignore_index=True)
    xy = np.concatenate([
        pixel_to_lambert(geo.loc[pid], g.row.to_numpy(), g.col.to_numpy())
        for pid, g in fields.groupby("patch", sort=False)])
    pts = gpd.GeoSeries(gpd.points_from_xy(xy[:, 0], xy[:, 1]), crs=2154).to_crs(4326)
    fields["x_l93"], fields["y_l93"] = xy[:, 0], xy[:, 1]
    fields["lon"], fields["lat"] = pts.x.to_numpy(), pts.y.to_numpy()
    fields["fold"] = fields.patch.map(lambda p: int(meta[p]["Fold"]))
    fields["tile"] = fields.patch.map(lambda p: meta[p]["TILE"])
    fields["region"] = fields.tile.map(TILE_REGION)
    fields["crop_name"] = fields.crop.map(lambda c: CLASS_NAMES[c])
    fields["area_ha"] = fields.n_pix_field * PIXEL_HA
    fields["is_winter_crop"] = fields.crop.isin(WINTER_CROPS)
    fields["is_permanent"] = fields.crop.isin(PERMANENT)
    fields = fields[["patch", "field", "crop", "crop_name", "fold", "tile", "region", "area_ha", "n_pix_field",
                     "n_pix", "eroded", "lon", "lat", "x_l93", "y_l93", "is_winter_crop", "is_permanent"]]
    fields.to_parquet(out / "fields.parquet", index=False)

    gaps = pd.concat(all_gaps, ignore_index=True)
    gaps.to_parquet(out / "gaps.parquet", index=False)

    summary = dict(patches=len(pids), fields=len(fields), curve_rows=n_rows, gaps=len(gaps),
                   seconds=round(time.time() - t0), decisions="D-16..D-29")
    (out / "build_summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
