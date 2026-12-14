<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="branding/banner.png">
    <img src="branding/banner-light.png" alt="SARFill: seeing crops through the clouds" width="720">
  </picture>
</p>

# SARFill

**Cloud-robust crop monitoring with Sentinel-1 radar and past optical observations.**

Clouds hide each field's optical (Sentinel-2) greenness curve, often for weeks and often exactly when the crop changes fastest. Radar (Sentinel-1) sees through clouds. SARFill uses radar and **past data only** to fill the hidden greenness with honest uncertainty bands, name crops early with confidence that can be trusted, and flag sowing as it happens.

Final-year research project by Team Outliers, BSc (Hons) IT, Faculty of Information Technology, University of Moratuwa (Nov 2026 – Jun 2027).
Supervisors: Dr. M. F. M. Firdhous and Mrs. K. A. Dilini T. Kulawansa.

## Project structure

| Layer | When | What |
|---|---|---|
| **0: Data Kit** | Nov – Dec | Shared field curves, fields and gaps tables, folds, cut-off function, leak test, conformal tools |
| **1: Research modules** | Dec – mid-Apr | Three independent modules, one paper each |
| **2: SARFill app** | mid-Apr – May | FastAPI + React/MapLibre; each member builds the view for their module |

The three modules:

| Module | Owner | Question |
|---|---|---|
| **1: Reconstruction** | Gunawardana T.U.D. | Fill cloud-hidden NDVI/NDRE from radar and past optical data only, with uncertainty bands that stay honest per gap length, growth stage, crop and hidden events, and refuse when unsure |
| **2: Classification and trust** | Gurusinghe W.A.L.M. (lead) | Recognise crops early (fill vs fuse, observation-aware classifier, earliest reliable date) with gap-aware calibrated confidence and conformal prediction sets |
| **3: Live sowing detection** | Gunathunga G.A.J.H. | Flag sowing at every Sentinel-1 pass from past passes only, and roll field flags up into weekly regional "% sown" checked against official surveys |

The full plan is in [docs/project_plan.md](docs/project_plan.md). The dataset and the shared Data Kit tables are described in [docs/dataset_overview.md](docs/dataset_overview.md). New to the project? Start with [docs/project_explained.md](docs/project_explained.md).

## Repository layout

```
code/data_kit/                 shared Layer-0 code (loading, checks, curves, folds, cut-off, leak test)
code/module1_reconstruction/   Module 1
code/module2_classification/   Module 2
code/module3_sowing/           Module 3
code/app/                      Layer-2 application
docs/                          data card, data decisions log, project plan
notebooks/                     exploration
outputs/                       generated tables and figures (not committed)
dataset/                       raw data (not committed; see below)
```

## Getting started

```bash
# 1. Python environment (uv: https://docs.astral.sh/uv/)
uv venv --seed .venv
uv pip install -r requirements.txt

# 2. Data: download PASTIS-R from its official release and extract it to dataset/PASTIS-R/

# 3. Sanity checks
.venv/bin/python code/data_kit/pastis_starter.py --n 5
.venv/bin/python code/data_kit/scan_validity.py
```

## Data

We use **PASTIS-R**: 2,433 patches over France, Sept 2018 – Oct 2019, with Sentinel-2 plus Sentinel-1 ascending and descending, and 18 crop classes. The raw data is **not** in this repository. See [docs/data_card.md](docs/data_card.md) for what we verified, and [docs/data_decisions.md](docs/data_decisions.md) for every data choice we made.

## Research rules

1. **No peeking at the future.** At cut-off date *t*, only observations dated ≤ *t* are used.
2. **Folds:** train 1–3, validate 4, test 5 (rotated ×5). The test fold is touched once.
3. **The leak test must pass.** Scrambling data after *t* must not change any output at *t*.
4. **Every data decision is logged** in `docs/data_decisions.md`.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

## Citation

See [CITATION.cff](CITATION.cff). Please also cite the PASTIS-R dataset authors.

## Licence

Code: [MIT](LICENSE). The PASTIS-R dataset is under its own licence.
