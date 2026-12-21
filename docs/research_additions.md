# What the literature suggests adding to Modules 1, 2 and 3

_15 December 2026. Based on 12 Consensus searches, about 180 results including repeats. **Only abstracts were read**, so open the full paper before citing a number. These are proposals: nothing in [project_plan.md](project_plan.md) has changed._

**Priority:** **Must** = affects whether the paper is publishable. **Should** = clear gain for modest work. **Optional** = only if time allows.

## Summary

| # | Module | Add | Priority |
|---|---|---|---|
| 1.1 | 1 | Rewrite the novelty claim: conformal NDVI gap-filling with radar now exists | **Must** |
| 1.2 | 1 | Use the theory of conformal prediction with missing values | **Must** |
| 1.3 | 1 | Report coverage per region, and hold a region out | **Must** |
| 1.4 | 1 | Predict the change from a baseline, not NDVI directly | Should |
| 1.5 | 1 | Widen the band when radar sees a sudden change | Should |
| 1.6 | 1 | Interval (Winkler) score, whole-curve coverage, simple strong baselines | Should |
| 3.1 | 3 | Two-scale rain filter: compare each field with its neighbours | **Must** |
| 3.2 | 3 | Corn sowing dates from green-up and temperature | **Must** |
| 3.3 | 3 | CuSum and Bayesian online change detection as baselines | **Must** |
| 3.4 | 3 | Delay vs false-alarm curve | Should |
| 3.5 | 3 | Compare VH, VV and VH/VV | Should |
| 3.6 | 3 | Error bars on "% sown", and a "not sure yet" answer | Should |
| 3.7 | 3 | Radar coherence on a small sample | Optional |
| 2.1 | 2 | Leave-one-region-out test on PASTIS | **Must** |
| 2.2 | 2 | Thermal time instead of calendar time | Should |
| 2.3 | 2 | Fall back to a crop group when the crop is unclear | Should |

## Module 1: Reconstruction

### 1.1 The novelty claim has to be narrower (Must)
- [You et al., 27 Nov 2026](https://doi.org/10.1080/10106049.2026.2769677) fill NDVI cloud gaps with a transformer, test with and without radar, and calibrate with **split conformal prediction**. "Conformal intervals for radar-assisted NDVI filling" is no longer new by itself.
- [Scarpa et al., 2018](https://consensus.app/papers/details/w:c2cfd65e-f551-4f47-b951-8fdcb9f15957/) already compared **causal and non-causal** radar–optical NDVI estimation. We can't claim to be first on "past-only vs two-sided".
- [Huang, 2026](https://consensus.app/papers/details/w:f9875f8e-dd0d-411f-9bf8-9592dddc58e3/) uses past-only radar features for 502 rice fields.
- [Bui and Le, 30 Nov 2026](https://doi.org/10.5281/zenodo.24677517) (paper under review, code public) test whether conformal bands for gap-filled Sentinel-2 survive real clouds, on coffee fields in Vietnam. Their public pages don't mention hidden sudden changes. Found 15 December; check their code and plan too.
- **What none of these abstracts claims:** coverage held separately by gap length × stage × crop, coverage on gaps that hide an event, and fill-or-abstain, all past-only. Build the paper on that combination.
- **Action:** read You et al. in full before the 6 January decision gate.

### 1.2 Conformal prediction with missing values (Must)
- [Zaffran et al., 2023](https://doi.org/10.48550/arxiv.2306.02732) show that ordinary conformal intervals hold on average but **under-cover for some patterns of missing data**. A cloud gap is such a pattern, so this is the theory behind our G2. Their fix, missing-data augmentation, hides extra values in the calibration data to match the test pattern; add it as a method.
- [Gibbs et al., 2025](https://consensus.app/papers/details/w:ac8b186d-1a7a-48e8-b4ff-426919b3f8cb/) guarantee coverage over a chosen collection of subgroups at once. That could help where gap × stage × crop cells have too few fields.
- **Caution:** some of these guarantees assume the missingness is unrelated to the value. Clouds follow the season, so this must be tested.

### 1.3 Coverage per region (Must)
Our own check: carry-forward with gap-wise conformal, calibrated on fold 3, evaluated on fold 4, target 90%.

| Region | Calibrated on all regions | That region left out of calibration |
|---|---|---|
| t30uxv Normandy | 87.3% | 86.5% |
| t31tfj Lower Rhone valley | 94.4% | 96.0% |
| t31tfm Saone and Ain | 87.2% | 85.8% |
| t32ulu Alsace-Lorraine | 88.3% | 87.6% |

The overall 90% hides a spread of 87% to 94%, even with every region in the calibration set. Report coverage by region, and try region as a conformal group.

### 1.4 Predict the change from a baseline (Should)
In Huang (2026), predicting the deviation from an optical baseline gave RMSE 0.012–0.018; predicting NDVI directly gave 0.084–0.112. For us: model = carry-forward (or crop curve) + a learned correction. Their baseline was smoothed, so ours must be rebuilt past-only.

### 1.5 Event-aware bands (Should)
- We only know in hindsight that a gap hid a harvest, so "event gap" can't be used live. **Size of the radar change since the last clear image** can be, so use it as a conformal group.
- [Sun et al., 2025](https://consensus.app/papers/details/w:3f93f101-b772-4c9b-bdf2-eb28e603fc0c/) give a conformal method for series with change points. Cite it and compare if feasible.

### 1.6 Scoring and baselines (Should)
- Report the **interval (Winkler) score** next to coverage and width, so a very wide band can't win.
- Report the share of fields whose **whole curve** stays inside the band. You et al. found this distinction matters: average width was 0.457 with parcel-level calibration and 0.086 with pooled points.
- Keep strong simple baselines. [Schmitt et al., 2026](https://consensus.app/papers/details/w:abc0e4d8-ee72-459b-829b-cc6ee45f2d71/) found two transparent methods beat deep models, and that where the gaps fall often matters more than how much is missing.

## Module 3: Live sowing detection

### 3.1 Two-scale rain filter (Must)
[Satalino et al., 2024](https://doi.org/10.1109/igarss53475.2024.10641126): rain changes soil moisture over 1–10 km, tillage changes a single field (about 0.1 km). Comparing the two scales separates them (81% overall accuracy).

We tried it on 9,722 corn fields (1 March – 10 June 2019, folds 1–4). The table shows how often VV jumps by more than 3 dB between passes of the same orbit:

| Rain, pass day + day before | Raw jump | After subtracting the patch median |
|---|---|---|
| 0–1 mm | 3.5% | 1.5% |
| 1–5 mm | 9.7% | 1.0% |
| 5–10 mm | 17.7% | 1.1% |
| over 10 mm | **43.0%** | **1.4%** |

- The raw signal is dominated by rain; the neighbour-relative one is almost independent of it. This can replace most of the rain veto, which would throw away many wet-week passes.
- **Caution:** if many neighbours are sown on the same days, the subtraction hides real sowing too. We have not measured detection yet, only the rain effect. The test also picked fields by true crop label; a live version must use all arable fields.
- **Update, 15 December 2026:** we have now measured detection. The subtraction removes much of the sowing signal, and the VV/VH ratio handles rain better. See [module3_approach.md](module3_approach.md), Finding 3.

### 3.2 Corn sowing dates from green-up and temperature (Must)
- [Rolle et al., 2022](https://doi.org/10.3390/rs14153712) did this for **maize in 2019**, our season: detect emergence, then count back the heat the seed needed. They covered 1,154 fields.
- [Shao et al., 2026](https://consensus.app/papers/details/w:1f3a3d50-ab8c-46e9-9ba6-b142cae255f4/) do the same from green-up dates in the US Corn Belt.
- **For us:** about 7,400 corn fields have green-up known to within 15 days. With daily temperature, Level A becomes an **estimated sowing date with a range**, not just a deadline, and doesn't depend on Céré'Obs.
- **Needs:** daily temperature for our 115 ERA5 cells, from the same source as the rainfall. **Done 15 December 2026:** `outputs/temperature.parquet`. Results and limits are in [module3_approach.md](module3_approach.md), Finding 7.
- **Caution:** it is still an estimate. Use it only for scoring, and report how results change with the heat requirement.

### 3.3 Baselines reviewers will expect (Must)
- **CuSum near-real-time:** [Ygorra et al., 2026](https://doi.org/10.3390/rs18040629) ran it on Sentinel-1 for 1,000+ fields in south-west France. The monthly number of changes did **not** separate months with soil work from months without. That is a warning for simple radar rules, and a result to improve on.
- **Bayesian online change detection:** [Bottani et al., 2026](https://doi.org/10.5194/isprs-annals-xi-3-2026-507-2026) fuse irregular Sentinel-1 and Sentinel-2 live for forest loss, trusting each sensor less as its last image ages. It fits our live setting and gives E2 a second way to use optical data.

### 3.4 Delay vs false alarms (Should)
Plot the average detection delay against the false-flag rate as the threshold moves. Permanent fields (meadow, vines, orchards) supply the false-flag rate without any sowing labels.

### 3.5 Which radar channel (Should)
[Xu et al., 2026](https://doi.org/10.1016/j.rse.2026.115649) find VH/VV works better for rain-fed crops on rough soil and VH for irrigated fields, with a sowing error of 7.6 days. We have all three channels, so this is a cheap comparison.

### 3.6 Honest regional numbers (Should)
- Counting flagged fields gives a biased area. [Lu et al., 2025](https://consensus.app/papers/details/w:c61f4eb4-77f2-4748-8a82-affceb3d6d79/) correct map-based estimates with a small set of reference labels and give valid error bars.
- [Komisarenko et al., 2022](https://consensus.app/papers/details/w:7ecee98a-2fa3-4818-959d-1e5195a918f1/) let a mowing detector decline to answer. A "not sure yet" flag would match Modules 1 and 2.

### 3.7 Coherence: the main limitation to state (Optional experiment)
The best sowing detectors use radar **coherence**, which PASTIS-R does not include: [Shang et al., 2020](https://consensus.app/papers/details/w:bb818509-95bc-4009-9acf-b7e749037774/) reach 85% (67 fields), and [Chen et al., 2025](https://doi.org/10.1109/jstars.2025.3600324) an error of 5.6–6.7 days on corn using two orbits. State this in the paper. Computing coherence for a few patches would show what we lose, but it needs large extra downloads.

### What this means for E2 and for novelty
- [Holtgrave et al., 2023](https://consensus.app/papers/details/w:29b24bf7-ac6a-49a2-81f6-d8eddfc4d03c/) found machine-learning gap filling gave **no structural advantage** over linear interpolation for detecting mowing. "Module 1's fills don't help" is a possible and publishable E2 result.
- The sowing papers we found appear to work on full time series after the fact. We found none that flags sowing at every pass from past data only. That is encouraging, not proof.
- **Update, 15 December 2026 (two more Consensus searches, one web search, abstracts only).** In-season work exists for optical images: [Gao et al., 2020](https://doi.org/10.1016/j.rse.2020.111752) and [2021](https://doi.org/10.3390/rs13245074) map corn and soybean emergence during the season, but must wait for green leaves. Chen et al. (2025) already compare radar sowing dates with local progress reports. So the claim is narrower: **live regional progress from past radar passes only, tested in an unseen region**. Read Chen et al. in full first.
- **DWD crop records** follow maize from sowing to harvest on the same field ([description](https://opendata.dwd.de/climate_environment/CDC/observations_germany/phenology/annual_reporters/crops/recent/DESCRIPTION_obsgermany-phenology-annual_reporters-crops-recent_en.pdf)). Still to check: leaf stages, 2019 files, terms of use.

## Module 2: Classification and trust (lighter pass)

> **Update, 15 December 2026.** A deeper search and a pilot followed: see [module2_approach.md](module2_approach.md) (approved 21 Dec 2026). The main find is [Han et al., October 2026](https://doi.org/10.3390/rs18213708): on PASTIS-R, past-only, radar with optical, quality-aware confidence and an accept-or-delay rule. It covers much of our earlier plan, so 2.1 and 2.3 below move to the centre.

- **2.1 Leave one region out (Must).** A [2026 study on PASTIS itself](https://doi.org/10.5281/zenodo.23134248) (17,561 parcels, 18 classes, our 4 tiles) reports that random splits hide regional transfer error, and tests calibration in held-out regions. It is submitted, not yet published. Cite it, and add a leave-one-tile-out test; this also addresses OQ-09. Our difference: cut-off dates, gap groups and conformal sets.
- **2.2 Thermal time (Should).** [Türkoglu et al., 2025](https://consensus.app/papers/details/w:77a1563d-0d9c-4542-abee-fe617d42bf01/) index images by accumulated heat instead of date, and report better calibration and early-season accuracy. It uses the same temperature data as 3.2.
- **2.3 Crop groups (Should).** [Türkoglu et al., 2021](https://consensus.app/papers/details/w:7b243d7c-ced6-4a96-91e5-0644d867615a/) show a crop hierarchy helps rare crops, and that a confident group can be more useful than an unsure crop. In December, "winter cereal" is a better answer than a set of five crops.
- **Fill vs fuse.** [Zhao et al., 2021](https://consensus.app/papers/details/w:9830b017-5773-49aa-9379-48604b510f41/) got higher, more stable accuracy from some models on **unfilled** series than on filled ones. Expect "fuse" to be hard to beat.

## Not worth adding
- **Image-generating models (GANs, diffusion):** crowded field, heavy compute, and we need field averages rather than pictures.
- **Online adaptive conformal methods as the main method:** they need steady feedback, and during a cloud gap there is none.

## Suggested order
1. Read You et al. (2026) and settle Module 1's claim.
2. Add daily temperature to the Data Kit. It serves 3.2 and 2.2.
3. Module 3: first baseline = neighbour-relative VV with CuSum, scored with 3.2 and 3.4.
4. Modules 1 and 2: add per-region results to every table from the start.
