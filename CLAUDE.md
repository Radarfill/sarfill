# SARFill — Final Year Research Project (UoM FIT, BSc (Hons) IT)

## What this project is
Cloud-robust crop monitoring with Sentinel-1 radar and past optical observations.
Clouds hide each field's Sentinel-2 greenness (NDVI) curve; Sentinel-1 radar sees through them.
Everything uses **past data only**: at date t, nothing dated after t.

Team Outliers, 3 members, Nov 2026 – Jun 2027. Supervisors: Dr. M. F. M. Firdhous, Mrs. K. A. Dilini T. Kulawansa.
GitHub: https://github.com/Radarfill/sarfill (org kept as "Radarfill").

- Layer 0 (Nov – Dec, all): shared Data Kit — field curves, fields/gaps tables, folds, cut-off function, leak test, conformal tools.
- Layer 1 (Dec – mid-Apr): three independent research modules, one paper each
  - **Module 1 — Reconstruction** (Gunawardana T.U.D., 224063X; approach approved 15 Dec 2026, docs/module1_approach.md):
    past-only reconstruction of cloud-gapped NDVI/NDRE whose 90% band holds even when the cloud hides a sudden
    change (|ΔNDVI| ≥ 0.3). Event-aware = label-conditional conformal over drop / no big change / rise; compared with
    one band, CQR, grouped CQR, CP-MDA. Also: price of past-only, unseen-region test, fill-or-abstain. Coverage is
    reported by gap, stage, crop and region separately (no guarantee per combination). Baseline ladder: carry-forward →
    crop curve → single-date radar → past-only without radar → past-only with radar → two-sided (+ AGFlow's numbers).
  - **Module 2 — Classification and trust** (Gurusinghe W.A.L.M., 224066J, lead): early crop recognition
    (fill vs fuse, observation-aware classifier, earliest reliable date) **plus** gap-aware trust (moved here from
    the old Track C): calibration by gap bucket (ECE, gap-conditional temperature scaling) and gap-stratified
    Mondrian conformal **prediction sets** over crop labels; safe set; risk–coverage for classification.
    Delivers the crop map Module 3 needs from ~March.
    **Upgrade approved 21 Dec 2026** (docs/module2_approach.md, build steps docs/module2_guide.md; crop groups and pass marks still to confirm in writing): classifier = swappable part; trust layer
    answers crop / crop group / "not sure yet"; main test = unseen region; exam with pass marks fixed before fold 5.
  - **Module 3 — Live sowing detection** (Gunathunga G.A.J.H., 224062T; approach approved 21 Dec 2026,
    docs/module3_approach.md, docs/proposals/SARFill_Module3_Proposal.pdf): main result = live share of a region
    sown, from past radar passes only, tested leave-one-region-out against the plain calendar, the **crop-mix
    calendar** (must beat it before claiming radar sees sowing) and past clear images; then vs Céré'Obs.
    Main signal = VV/VH ratio (rain-robust). Field answer = sown / not sown / "not sure yet". Baselines: ratio rule,
    CuSum, Bayesian change detection. Two seasons: spring 2019 corn (dates from heat counted back from green-up,
    always 3 heat values, D-35, D-41) and autumn 2018 cereals (needs Céré'Obs). Final test = fold 5 of the
    held-out region only (D-40). Also: cost of live vs full season; does Module 1's filled optical help (E2)?
- Layer 2 (mid-Apr – May, all): SARFill app (FastAPI + React/MapLibre), each member builds the view for their module.

### Boundary between Module 1 and Module 2 (both use conformal prediction)
Module 1 claims **bands on NDVI values** (regression), calibrated per hidden change (drop / none / rise).
Module 2 claims **sets of crop labels** (classification), grouped by gap bucket, and uses them to define the
earliest reliable date. Shared code lives in `code/data_kit/conformal.py`; each paper cites the other.

Source notes (team Drive): SARFill_Module1_Explained.pdf (25 Nov 2026), Module3_Live_Sowing_Detection_Full.pdf (6 Dec 2026).
Full plan: docs/project_plan.md.

## Folder layout (keep it like this)
```
FYP/
  dataset/PASTIS-R/              # RAW DATA — READ ONLY, never modify, move or delete
  dataset/external/              # ERA5 rainfall, Céré'Obs, DWD, SICKLE (added later, not committed)
  code/data_kit/                 # shared Layer-0 code
  code/module1_reconstruction/  code/module2_classification/  code/module3_sowing/
  code/app/                      # Layer 2
  outputs/                       # generated tables (curves.parquet, fields, gaps, figures)
  notebooks/
  docs/                          # data card, decisions log, project plan
  branding/                      # logo files
```

## PASTIS-R facts (verified locally — see docs/data_card.md)
- 2,433 patches, 128x128 px at 10 m, France, 4 tiles (t30uxv, t31tfj, t31tfm, t32ulu), EPSG:2154
- S2: 2018-09-17 → 2019-10-27 (38–61 dates/patch); S1A/S1D: 2018-10-01/02 → 2019-12-04 (~70 passes each)
- Fields: 121,868 in INSTANCES (docs say 124,422); 35,917 void → **85,951 usable crop fields**; 84,348 after the 25 px rule
- metadata.geojson: ID_PATCH, Fold (1–5), TILE, N_Parcel, dates-S2 / dates-S1A / dates-S1D (dict of YYYYMMDD)
- DATA_S2/S2_<id>.npy (T,10,128,128) int16 reflectance×10000, bands B2,B3,B4,B5,B6,B7,B8,B8A,B11,B12 (verified)
- DATA_S1A, DATA_S1D (T,3,128,128) float16 dB: VV, VH, VV−VH; exact 0 = no data
- ANNOTATIONS/TARGET_<id>.npy layer 0 = class (0 background, 1–18 crops, 19 void)
- INSTANCE_ANNOTATIONS/INSTANCES_<id>.npy = field ID per pixel
- No cloud mask is provided. NDVI = (ch6-ch2)/(ch6+ch2); NDRE = (ch6-ch3)/(ch6+ch3) (B5 is 20 m resampled)
- Reference date used by official loader: 2018-09-01

## Rules (important)
1. Never write inside dataset/. All outputs go to outputs/ or code/.
2. No peeking at the future: at cut-off date t use only observations dated <= t (filling, scaling, features,
   smoothing, normalisation, stage definitions). Radar paired with an optical date must be on or before that date.
   Module 3's live replay obeys the same rule per radar pass.
3. Folds: train 1–3, validate 4, test 5 (rotate x5). Scaling stats from training folds only.
   Tune / calibrate (incl. conformal) on validation only. Test fold is touched once.
4. Skip classes 0 (background) and 19 (void). Report macro-F1 and per-class results (imbalance ~57:1).
5. Leak test must pass: scrambling data after t must not change any output at t.
6. Log every data decision (thresholds, min field size, class mapping) in docs/data_decisions.md.

## Agreed file formats
- outputs/curves.parquet (Data Kit): patch, field, crop, fold, sensor (S2/S1A/S1D), date, n_pix, eroded, cloud_frac,
  missing_frac, ndvi, ndre, B2..B12 (reflectance 0–1) | VV, VH, ratio (dB)
- outputs/fields.parquet (Data Kit): patch, field, crop, crop_name, fold, tile, region, area_ha, n_pix_field, n_pix,
  eroded, lon, lat, x_l93, y_l93, is_winter_crop, is_permanent
- outputs/gaps.parquet (Data Kit): patch, field, gap_start, gap_end, n_missed, first_missed, last_missed, open,
  length_days, season
- outputs/rain.parquet (Data Kit): patch, date, rain_mm, cell_lat, cell_lon
- outputs/temperature.parquet (Data Kit): patch, date, t_mean, t_min, t_max, cell_lat, cell_lon (°C)
- fills.parquet (Module 1): field, cutoff_date, date, method, mean, lo90, hi90, lo90_b, hi90_b (second piece of the band,
  empty if one piece), p_event, event_flag (a change is possible, known on the day), abstain
- preds.parquet (Module 2): patch, field, fold, cutoff_date, model, seed, hidden_days, p_crop1..p_crop18 (D-43; folder outputs/module2/preds/)
- calibrated.parquet (Module 2): field, cutoff_date, gap_bucket, p_calibrated..., conformal_set, set_size
- sowing.parquet (Module 3): field, pass_date, orbit, p_sown, flag, date_lo, date_hi
- progress.parquet (Module 3): region, week, pct_sown, n_fields, area_ha

## Current phase: Layer 0 v2 built (Dec 2026) → Layer 1 starts
Done: dataset verified, data card, decisions D-01..D-39, repo + CI, cloud masks (OmniCloudMask, all S2 images),
fields/curves/gaps/rain tables, cutoff.py + leak test, conformal.py (tests run in CI). Overview: docs/dataset_overview.md.
Rebuild: cloud_masks.py → build_tables.py → rainfall.py → temperature.py → overview.py (all in code/data_kit/).
Every module reads curves through cutoff.py and must pass leak_test() before reporting results.
Open: OQ-05 (negative S2 values), OQ-08 (licence details), OQ-09 (spatial leakage), OQ-10 (admin regions).

## Environment
Python 3.12 venv in FYP/.venv managed with uv (`uv pip install -r requirements.txt`).
Packages: requirements.txt (numpy, pandas, geopandas, matplotlib, pyarrow, scipy, scikit-learn, pytest);
requirements-cloudmask.txt (omnicloudmask + CPU torch) for the cloud-mask step and the Module 2 sequence model (CI installs CPU torch too). Tests: `.venv/bin/python -m pytest`.
Explain commands briefly before running long jobs.
