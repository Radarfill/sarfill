# SARFill dataset overview: PASTIS-R and the Data Kit v2 tables

_Built 14 December 2026 from `dataset/PASTIS-R` with decisions D-01 to D-29 ([data_decisions.md](data_decisions.md)). Every number here is computed by `code/data_kit/overview.py` and saved in `outputs/overview_stats.json`._

**In one paragraph.** PASTIS-R covers **2,433 square patches** (1.28 km × 1.28 km each) of French farmland over **one crop season, September 2018 to October 2019**. Each patch has three image time series: **Sentinel-2** optical (10 bands, about 47 dates), **Sentinel-1 ascending** radar and **Sentinel-1 descending** radar (VV and VH, about 70 passes each). Every pixel is labelled with a crop class and a field ID. We turned the images into one table of **field-level curves**: **84,348 fields**, **15.7 million rows**. Next to it sit a fields table, a cloud-gaps table and a rainfall table. Clouds hide **31% of the optical field-dates**; the typical cloud gap is **20 days** and winter gaps are often **over a month**. That is the problem the three modules work on.

---

## 1. Where the data comes from

| | |
|---|---|
| Dataset | PASTIS-R (Garnot et al., 2022), the radar-extended version of PASTIS |
| Place | France; 4 Sentinel-2 tiles, in 4 different farming regions |
| Season | S2: 2018-09-17 → 2019-10-27; S1: 2018-10-01 → 2019-12-04 |
| Patches | 2,433, each 128 × 128 pixels at 10 m (1.64 km²) |
| Labels | French Land Parcel Identification System (LPIS / RPG) 2019 declarations |
| Folds | 5 official folds, split by patch (train 1–3, validate 4, test 5; rotate) |
| Size on disk | 69 GB (read-only, never modified) |

### The four tiles

| Tile | Region (approx.) | Centre (lon, lat) | Patches | Fields | Area (ha) | Winter-crop share | Clear field-dates |
|---|---|---|---|---|---|---|---|
| t30uxv | Normandy | −0.96, 49.05 | 531 | 18,988 | 54,192 | 24% | **52%** (cloudiest) |
| t31tfj | Lower Rhône valley | 4.93, 43.91 | 623 | 20,216 | 35,693 | 12% | **82%** (sunniest) |
| t31tfm | Saône and Ain | 4.98, 46.43 | 723 | 22,520 | 62,846 | 21% | 67% |
| t32ulu | Alsace-Lorraine | 7.22, 48.35 | 556 | 22,624 | 48,079 | 21% | 66% |

The tiles differ a lot in climate. Normandy is cloudy all year; the south (t31tfj) is mostly clear. That difference is useful: gap-aware methods can be tested where gaps are rare and where they are common.

---

## 2. The raw files (what is inside `dataset/PASTIS-R`)

| Folder / file | One file per patch, shape | Type | What it holds |
|---|---|---|---|
| `DATA_S2/S2_<id>.npy` | (T ≈ 38–61, 10, 128, 128) | int16 | Sentinel-2 reflectance × 10,000; bands B2, B3, B4, B5, B6, B7, B8, B8A, B11, B12 |
| `DATA_S1A/S1A_<id>.npy` | (T ≈ 70, 3, 128, 128) | float16 | Ascending radar in dB: VV, VH, VV − VH. **Exact 0 = no data** |
| `DATA_S1D/S1D_<id>.npy` | (T ≈ 70, 3, 128, 128) | float16 | Same for descending passes |
| `ANNOTATIONS/TARGET_<id>.npy` | (3, 128, 128) | uint8 | Layer 0 = crop class per pixel (0 background, 1–18 crops, 19 void) |
| `INSTANCE_ANNOTATIONS/INSTANCES_<id>.npy` | (128, 128) | | Field ID per pixel (0 = no field) |
| `metadata.geojson` | one feature per patch | | Patch outline (EPSG:2154), fold, tile, and the date of every image |

**There is no cloud mask in the dataset.** We made one (section 5).

---

## 3. The crop classes

![Fields per crop class](figures/overview_classes.png)

| # | Class | Fields | Area (ha) | Median field (ha) | Share | Winter crop | Permanent |
|---|---|---|---|---|---|---|---|
| 1 | Meadow | 30,677 | 72,761 | 1.40 | 36.4% | | ✓ |
| 2 | Soft winter wheat | 8,174 | 27,333 | 2.23 | 9.7% | ✓ | |
| 3 | Corn | 13,044 | 34,498 | 1.76 | 15.5% | | |
| 4 | Winter barley | 2,755 | 8,107 | 2.01 | 3.3% | ✓ | |
| 5 | Winter rapeseed | 1,763 | 7,052 | 2.91 | 2.1% | ✓ | |
| 6 | Spring barley | 895 | 2,544 | 1.70 | 1.1% | | |
| 7 | Sunflower | 1,350 | 3,954 | 1.77 | 1.6% | | |
| 8 | Grapevine | 10,102 | 10,974 | 0.68 | 12.0% | | ✓ |
| 9 | Beet | 869 | 3,248 | 2.85 | 1.0% | | |
| 10 | Winter triticale | 1,205 | 2,940 | 1.82 | 1.4% | ✓ | |
| 11 | Winter durum wheat | 1,686 | 4,194 | 1.57 | 2.0% | ✓ | |
| 12 | Fruits, vegetables, flowers | 2,540 | 3,716 | 0.93 | 3.0% | | |
| 13 | Potatoes | 541 | 1,114 | 1.28 | 0.6% | | |
| 14 | Leguminous fodder | 3,125 | 6,345 | 1.33 | 3.7% | | |
| 15 | Soybeans | 1,209 | 4,200 | 2.40 | 1.4% | | |
| 16 | Orchard | 2,871 | 4,095 | 0.89 | 3.4% | | ✓ |
| 17 | Mixed cereal | 842 | 2,069 | 1.92 | 1.0% | ✓ (D-23) | |
| 18 | Sorghum | 700 | 1,668 | 1.54 | 0.8% | | |
| | **Total** | **84,348** | **200,810** | **1.42** | | **16,425** | **43,650** |

**What this means for us:**
- **Imbalance is 57 : 1** (meadow vs potatoes). Accuracy alone would be misleading: a model that always says "meadow" is right 36% of the time. Module 2 reports **macro-F1 and per-class F1** (CLAUDE.md rule 4).
- **More than half the fields are permanent** (meadow, vines, orchards), which barely change from year to year. Module 3's realistic denominator removes them (project plan, P5).
- **Every class appears in every fold.** The smallest fold count is 88 (potatoes, fold 1), so per-class results on the test fold are meaningful.

| Fold | Patches | Fields | Role (default rotation) |
|---|---|---|---|
| 1 | 487 | 16,959 | train |
| 2 | 494 | 17,188 | train |
| 3 | 474 | 16,665 | train |
| 4 | 482 | 17,164 | validate and calibrate (incl. conformal) |
| 5 | 496 | 16,372 | test, touched once |

---

## 4. From pixels to fields: how many we keep and why

| Step | Fields | Rule |
|---|---|---|
| Field IDs in `INSTANCES` | 121,868 | (the docs say 124,422; we use what is in the files, D-15) |
| minus void label (class 19) | 85,951 | usable crop fields |
| minus fields under 25 px (0.25 ha) | **84,348** | D-16; the worst-hit class, grapevine, loses 5.1% |

- **Field size:** median 1.42 ha, 10% under 0.44 ha, 10% over 5.4 ha, largest 104 ha.
- **Edge trimming (D-17):** 97.6% of fields are averaged over their interior (1-pixel border removed), so mixed edge pixels don't blur the curve. The 2,053 smallest fields keep their edges (`eroded = False`).

---

## 5. Clouds: the problem SARFill exists for

### How we detect clouds
- **OmniCloudMask v1.8.1** classifies every pixel of every S2 image (**114,282 images**) as clear, thick cloud, thin cloud or cloud shadow (D-27). It ran on the laptop CPU in 35 minutes and is stored as 26 MB of compressed masks.
- Each image is masked on its own, so no future information enters.
- **Snow** is removed with the standard test NDSI > 0.4 and NIR > 0.11 (D-29). Without it, a snowy day in Alsace (16 Dec 2018) looked "clear" and pulled winter NDVI to 0.
- A field-date counts as **observed** if no more than 10% of the field is hidden (D-18).

![Cloud mask check](figures/cloud_mask_qc.png)
_Check by eye: each pair is the true-colour image and its mask (grey clear, dark blue thick cloud, light blue thin cloud, red shadow)._

### How much is hidden

![Observed share by month](figures/overview_observed_by_month.png)

- **68.6%** of S2 field-dates are observed; **31.4% are hidden.**
- A field has 47 S2 dates on average, of which **32 are clear**. That ranges from 22 (10th percentile) to 51 (90th).
- The worst months are Nov–Jan and October 2019, as expected for France.
- **Normandy has no S2 images at all from 23 Nov 2018 to 17 Jan 2019.** That gives every Normandy field a forced gap of about 55 days in the middle of winter-crop emergence.

### The gaps table

![Gap lengths](figures/overview_gap_lengths.png)

A **gap** is a run of hidden S2 dates between two clear views (D-26). There are **778,699 gaps**: 705,437 between two clear views, plus 73,262 "open" gaps at the start or end of a series.

| | Median length | Share | Longest |
|---|---|---|---|
| All closed gaps | **20 days** | 20.5% are over 30 days; 4.3% over 60 days | 225 days |
| Autumn (Sep–Nov) | 15 days | 229,505 gaps | 140 |
| Winter (Dec–Feb) | **35 days** | 122,036 gaps | 225 |
| Spring (Mar–May) | 20 days | 161,890 gaps | 140 |
| Summer (Jun–Aug) | 15 days | 192,006 gaps | 130 |

**The typical field's longest gap is 50 days.** For Module 1, this table is where the **realistic artificial gaps** come from: hide clear dates in the same lengths and seasons as real clouds do. For Module 2, it defines the **gap buckets** (for example 0–15, 15–30, 30–60, 60+ days since the last clear view) used for calibration and conformal sets.

---

## 6. What the crops look like

![NDVI by crop](figures/overview_ndvi_by_crop.png)

The curves match the farming calendar, which confirms the bands, the masks and the averaging:
- **Winter cereals** (wheat, barley) are green from autumn, peak in **April–May** (NDVI ≈ 0.9) and drop at the **July harvest**. Barley peaks about two weeks earlier than wheat.
- **Corn** is bare until **May**, peaks in **August**, and is harvested in **September–October**.
- **Meadow, orchard and grapevine** stay fairly flat all year. Vines are green in summer only.

**Radar** sees through clouds but is less direct. Median values across all passes: VV ≈ −11 dB, VH ≈ −18 dB.
- Broad-leaf crops (beet −8.6, rapeseed −9.0, potatoes −9.5 dB VV) are brighter than cereals (wheat −11.0, durum −11.4 dB).
- Radar responds to **structure and moisture**: ploughing, sowing, growth and rain all change it. That is why Module 3 needs rainfall and why radar alone does not reproduce NDVI exactly.

---

## 7. The Data Kit v2 tables (what every module reads)

All tables are in `outputs/` (git-ignored, rebuilt by the scripts). One row of `curves` at date *t* is computed from that date's image only; past-only logic lives in `cutoff.py`.

### `curves.parquet`: one row per field × sensor × date (**15,698,554 rows**, 355 MB)

| Sensor | Rows | Dates per patch | Empty rows |
|---|---|---|---|
| S2 | 3,945,292 | 38–61 | 31.4% (hidden by cloud, shadow, snow or invalid; kept so the gap is visible) |
| S1A | 5,871,422 | ~70 (207 distinct pass dates) | 0.01% |
| S1D | 5,881,840 | ~70 (209 distinct pass dates) | 0.01% |

| Column | Meaning |
|---|---|
| `patch`, `field` | Patch ID and field ID; together they identify a field |
| `crop`, `fold` | Class 1–18 and fold 1–5 (copied in, for easy filtering) |
| `sensor`, `date` | `S2`, `S1A` or `S1D`; acquisition date |
| `n_pix`, `eroded` | Pixels averaged; whether the 1-px border was trimmed |
| `cloud_frac` | S2 only: share of the field not clearly visible. Observed if ≤ 0.10 |
| `missing_frac` | S1 only: share of the field with radar no-data. Empty if > 0.5 |
| `ndvi`, `ndre` | S2 only: from the field-mean bands (D-25) |
| `B2` … `B12` | S2 only: field-mean reflectance, 0–1 |
| `VV`, `VH`, `ratio` | S1 only: field-mean backscatter in dB (averaged in linear power, D-19); ratio = VV − VH |

### `fields.parquet`: one row per field (84,348 rows)

`patch, field, crop, crop_name, fold, tile, region, area_ha, n_pix_field, n_pix, eroded, lon, lat, x_l93, y_l93, is_winter_crop, is_permanent`

The centre coordinates are in both WGS84 (lon/lat) and Lambert-93 metres. `region` is the tile for now (D-23). Administrative regions for the Céré'Obs comparison are still open (OQ-10).

### `gaps.parquet`: one row per cloud gap (778,699 rows)

`patch, field, gap_start, gap_end, length_days, n_missed, first_missed, last_missed, open, season`

### `rain.parquet`: one row per patch × day (1,184,871 rows)

`patch, date, rain_mm, cell_lat, cell_lon`. ERA5 daily rainfall, 1 Sep 2018 to 31 Dec 2019, from 115 grid cells (D-28). Annual totals per tile are 700–910 mm. For a radar pass on day *d*, use rain up to day *d* − 1.

### `temperature.parquet`: one row per patch × day (1,184,871 rows)

`patch, date, t_mean, t_min, t_max, cell_lat, cell_lon`, in °C. Same source, days and 115 grid cells as the rain (D-34). Values are the average of a 0.25° cell, so valley fields near mountains are warmer than shown. Same past-only rule: on day *d*, use up to day *d* − 1.

### Code

| File | What it does |
|---|---|
| `cloud_masks.py` | OmniCloudMask on every S2 image → `outputs/cloud_masks/` |
| `build_tables.py` | fields, curves, gaps (all decisions applied) |
| `rainfall.py` | ERA5 rainfall per patch |
| `temperature.py` | ERA5 daily temperature per patch |
| `cutoff.py` | `cutoff(df, t)`, `cutoff_dates()` (1st and 15th, 28 dates), `s1_passes()`, **`leak_test()`** |
| `conformal.py` | Split and CQR intervals, Mondrian (group-wise) intervals and sets, LAC/APS scores, coverage report |
| `overview.py` | the numbers and figures in this document |
| `tests/` | 13 tests, run in CI on every pull request |

**The leak test.** `leak_test(pipeline, curves, t)` runs a module's whole pipeline twice: once on the real table, and once with every value after *t* shuffled, noised and partly deleted. The output at *t* must not change. The tests confirm it catches whole-season normalisation, centred smoothing windows and counting future dates. It passed on the real table with a realistic feature pipeline at 1 Nov 2018, 1 Mar 2019 and 1 Jul 2019.

---

## 8. How each module uses this

| Module | Reads | Main use |
|---|---|---|
| 1 Reconstruction | curves (S2 + S1 up to each date), gaps, fields | Hide clear dates in realistic gap shapes; predict NDVI/NDRE with 90% intervals; group coverage by gap length × stage × crop |
| 2 Classification and trust | curves through `cutoff()` at the 28 cut-off dates, gaps | Early classification; calibration and conformal sets per gap bucket; earliest reliable date |
| 3 Live sowing | S1A/S1D curves pass by pass, rain, fields (`is_winter_crop`, `is_permanent`, `region`, area) | Sown-or-not flags per pass; weekly % sown per region |

---

## 9. Things to keep in mind

1. **Radar starts 1–2 October 2018,** after some sowing has begun (project plan P1). Rapeseed is mostly sown before radar exists.
2. **Normandy has no S2 from 23 Nov to 17 Jan.** Report Normandy separately when gaps matter.
3. **Labels are farmer declarations (RPG)** and contain some errors. "Mixed cereal" can be autumn- or spring-sown.
4. **Residual cloud.** Thin haze that OmniCloudMask misses can still lower NDVI on single dates (for example a March dip in winter barley). Models should be robust to single bad points. Module 1 could flag points far from both neighbours.
5. **Spatial neighbours** can fall in different folds (patches in the same tile; OQ-09). Reporting per tile is a cheap check.
6. **Field counts:** always quote **84,348 fields (85,951 before the size rule)**, not the 124,422 in the official documentation.
