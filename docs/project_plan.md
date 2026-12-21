# SARFill project plan

_Version: 15 December 2026. Sources: `SARFill_Module1_Explained.pdf` (Module 1, 25 Nov 2026) and `Module3_Live_Sowing_Detection_Full.pdf` (Module 3, 6 Dec 2026) on the team Drive, plus our own measurements in [data_card.md](data_card.md)._

## 1. What changed

| | Old plan | New plan |
|---|---|---|
| Name | RadarFill | **SARFill** (Team Outliers) |
| Module 1 | Track A: past-only gap filling with ± bands | Past-only reconstruction of NDVI/NDRE with bands that hold even when a cloud hides a sudden change |
| Module 2 | Track B: early crop recognition | Track B **plus** the old Track C: early recognition with gap-aware calibrated confidence and conformal prediction sets |
| Module 3 | Track C: gap-aware trust | Live sowing detection from Sentinel-1, rolled up into weekly regional "% sown" |

The shared rule stays the same: **past data only**, and the leak test must pass.

## 2. The modules

### Module 1: Reconstruction (Gunawardana T.U.D., 224063X)
_Updated 15 December 2026: the new approach is approved. Full version: [module1_approach.md](module1_approach.md)._
- **Question.** Estimate NDVI on a cloudy date from radar up to that date plus past clear images, with a 90% band that still holds **when the cloud hides a sudden change** (a drop or rise of 0.3 NDVI or more).
- **Main claim:** past-only filling with event-aware bands, checked by gap length, stage, crop, region and hidden change, that abstains when the band is too wide. Conformal bands for radar-assisted filling are no longer new by themselves (You et al., November 2026).
- **Research questions:**
  - **RQ1 (must):** does the band hold when the cloud hides a change? Event-aware (label-conditional) conformal against one band, CQR, grouped CQR and CP-MDA.
  - **RQ2 (must):** the price of past-only, and how much radar wins back.
  - **RQ3 (must):** does it hold in a region the model has never seen?
  - **RQ4 (should):** fill or abstain (risk–coverage).
  - **RQ5 (should):** does a past-only sequence model beat boosted trees?
  - **RQ6 (should, proposed 15 Dec, not agreed by the owner and supervisors yet):** can it say why, and can the reason be trusted? Section 10 of the approach.
- **Dropped:** a guarantee for every gap × stage × crop combination. Most combinations have too few fields, so each is reported separately.
- **Baseline ladder:** carry-forward → shifted crop curve → single-date radar → past-only model without radar → past-only model with radar → two-sided model, plus AGFlow's published PASTIS-R numbers.
- **Testing:** artificial gaps made by hiding clear dates, shaped like real cloud gaps.
- **Checks still due by ~6 January 2027:** read You et al. in full, search for the same claim elsewhere, confirm the big changes are real, test event-aware bands in an unseen region. If they fail, fall back to RQ2 + RQ3.

### Module 2: Classification and trust (Gurusinghe W.A.L.M., 224066J, lead)
> **Upgrade approved on 21 December 2026:** [module2_approach.md](module2_approach.md). The classifier becomes a swappable part; the contribution becomes a trust layer (crop, crop group or "not sure yet") tested in unseen regions, judged by an exam with pass marks fixed beforehand. Where it differs from the text below, it wins; the text below is kept as the history of the plan. Build steps: [module2_guide.md](module2_guide.md).

- **Q1, fill vs fuse.** Classify from Module 1's filled curves, or directly from raw observations plus radar plus gap features ("days since last clear image"): the observation-aware classifier.
- **Q2, earliest reliable date.** Macro-F1 and per-crop F1 at each cut-off date (1st and 15th of each month).
- **Q3, gap-aware trust.**
  - Calibration error (ECE) per gap bucket; one global temperature setting vs a gap-conditional one.
  - Gap-stratified Mondrian conformal prediction sets: coverage and set size per gap group.
  - A safe-set output, and a risk–coverage curve for classification.
  - The earliest reliable date is redefined as the first date the conformal set is a single crop while coverage still holds.
- **Baselines:** Random Forest, LightGBM, then a temporal deep model.
- **Delivers:** the crop map Module 3 needs from about March.

### Module 3: Live sowing detection (Gunathunga G.A.J.H., 224062T)
_**Approved approach (21 December 2026): [module3_approach.md](module3_approach.md).** Where it differs from the text below, it wins. In short: the main result is the live share of a region sown (field flags come second, with "not sure yet"); the VV/VH ratio replaces VV with a rain veto; radar must beat a calendar scaled by each region's spring-crop share; the final test is fold 5 of a held-out region (D-40); corn sowing dates come from heat counted back from green-up (D-35, D-41). The text below is kept as the history of the plan._
- **Question.** At each Sentinel-1 pass, which fields were sown since the last pass? Only past passes are used.
- **Methods:**
  - a rule with no labels: backscatter rises above its own recent mean and stays high for two passes, with a rain veto;
  - a rain-aware causal time-to-event model: probability the field is sown so far, plus an interval for the sowing date;
  - a full-season upper bound, to measure the cost of working live.
- **Two sowing seasons in the same data:**
  - **Autumn 2018, winter cereals** (the original target): soft wheat, winter barley, durum wheat, triticale. Radar starts on 1 October, after some sowing (P1).
  - **Spring 2019, corn** (new, added 14 Dec 2026): 13,044 corn fields, sown in April–May 2019, when radar has covered every field for six months. There is no "radar starts too late" problem, so it is the cleaner test of the method. Céré'Obs tracks maize sowing too.
- **Output:** weekly % of area sown per region and season.
- **Evaluation ladder** (each level stands on its own, so Module 3 has results even if outside data never arrives):
  - **Level A: inside PASTIS-R, always available.** Green-up-based pseudo ground truth, described below (strong for corn, weak for autumn cereals).
  - **Level B: Céré'Obs regional curves**, if FranceAgriMer sends the files (P8). The weekly % sown per region is compared with the PASTIS-R estimate for the matching tile(s).
  - **Level C: other datasets.** DWD (Germany) and SICKLE (India) field sowing dates test whether the method transfers.
- **Level A in detail.** For each field, the **green-up date** is estimated *in hindsight* from the full-season clear-sky NDVI:
  - **Green-up** is the first clear date after the bare-soil minimum where NDVI has risen by at least 0.1, or by 20% of the season's amplitude.
  - Because of cloud gaps it is known only as an **interval**: from the last clear date before the rise to the first clear date after it. Fields where that interval is longer than 15 days are left out.
  - **Feasibility, tested on the real tables (14 Dec 2026):**

    | Crop | Fields | Green-up found | Within 15 days | Median green-up |
    |---|---|---|---|---|
    | Corn | 13,044 | 98% | **57% (~7,400 fields)** | 19 Jun 2019 |
    | Winter barley | 2,755 | 74% | 22% | 24 Nov 2018 |
    | Triticale | 1,205 | 75% | 22% | 9 Dec 2018 |
    | Durum wheat | 1,686 | 55% | 27% | 1 Dec 2018 |
    | Soft wheat | 8,174 | 61% | 15% | 11 Dec 2018 |
  - **What it means:**
    - Green-up is what 10 m optical data can see. It comes **several weeks after sowing**: corn is sown in late April–May but greens up in mid-June. It is therefore not a sowing date.
    - It is still useful in three ways:
      - as a **deadline**: a field must have been sown before it greened up, so a flag after green-up is wrong;
      - as an **ordering**: fields flagged earlier should green up earlier (rank correlation);
      - for **false flags** on permanent classes (meadow, vines, orchards), which are never sown.
    - The sowing-to-green-up lag can be calibrated later with Céré'Obs (Level B) or the literature.
    - It works well for **corn** and only weakly for **autumn cereals**, where November–December cloud blurs most fields. That is one more reason to add the corn season.
  - This hindsight label is used **only to score** the live flags, never as an input. That is the same role the crop labels play, so the past-only rule is not broken.
- **Experiments:**
  - E1: live flags, scored with Level A, for both seasons.
  - E2: does Module 1's filled optical help?
  - E3: regional curves vs Céré'Obs: autumn 2018 for cereals, spring 2019 for corn (Level B).
  - E4: flags vs DWD (Germany) or SICKLE (India) field dates (Level C).
- **External data:** ERA5 daily rainfall (done, `outputs/rain.parquet`), Céré'Obs (requested, P8), DWD phenology, SICKLE.

### Boundary between Modules 1 and 2
Both use conformal prediction, so the papers must claim different things.

| | Module 1 | Module 2 |
|---|---|---|
| Predicts | NDVI value (regression) | crop label (classification) |
| Conformal output | interval `[lo90, hi90]` | set of crops |
| Groups | hidden change (drop / none / rise); reported by gap, stage, crop, region | gap bucket (× crop for class-conditional) |
| Metrics | interval coverage, width, risk–coverage of fills | set coverage, set size, singleton rate, ECE |
| Use | honest fills, abstain from filling | earliest reliable date, safe crop set |

Shared code lives in `code/data_kit/conformal.py`; each paper cites the other.

## 3. Shared Data Kit v2 (Layer 0)
**Status: built 14 Dec 2026** (decisions D-16 to D-29). Full description and numbers: [dataset_overview.md](dataset_overview.md).

1. `curves.parquet`: field × date × sensor, following decisions D-16 to D-22.
2. `fields.parquet`: patch, field, crop, fold, tile, region, area_ha, lon, lat, is_winter_crop, eroded.
3. `gaps.parquet`: every real cloud gap per field (start, end, length, season).
4. Cloud masks with OmniCloudMask: pilot on about 20 images, check by eye, then the full run.
5. `cutoff(t)` and the leak test, covering both S2 dates and S1 passes.
6. `conformal.py`: split and Mondrian conformal, for both intervals and sets.
7. ERA5 rainfall per patch per day, for Module 3.

## 4. File formats
See `CLAUDE.md` → "Agreed file formats".

## 5. Problems found while reading, and how to fix them

### P1. Radar starts on 1–2 Oct 2018, while winter crops are sown from late September (Module 3)
- **What we measured:** with both orbits combined, every tile has about **3 passes by 8 October** and about 20 passes in October–November.
- **Fixes:**
  1. **Use both orbits together for timing.** This roughly doubles the pass density; keep them as separate channels (D-20).
  2. **Compare each field with its neighbours, not only its own history.** At each pass, measure how far the field's backscatter rises above the median of still-unsown fields in the same patch. That needs no "before" history, so it works from the first pass.
  3. **Treat fields already rough at the first pass as "sown before monitoring started".** In the time-to-event model this is standard left-censoring, not an error. Report what share of fields this applies to.
  4. **Use September optical data as a hint.** S2 has 2–3 dates in September in every tile. A bare, freshly worked soil signal can mark fields prepared before radar starts.
  5. **Leave rapeseed out of the autumn evaluation.** It is normally sown in late August and September, before radar exists (1,763 fields). Evaluate cereals: soft wheat 8,174, winter barley 2,755, durum wheat 1,686, triticale 1,205, mixed cereal 842.
  6. **Make the first October survey report the starting point** of the Céré'Obs comparison, so what was sown before radar starts is taken from the survey rather than guessed.
  7. **Add spring corn as a second test.** Corn is sown in April–May 2019, when radar is fully available, so the autumn data gap doesn't apply. Report both seasons and treat autumn as the harder case.

### P2. Both documents say 124,422 parcels (Modules 1 and 3)
- **What we measured:** 121,868 fields in INSTANCES, 35,917 of them void. That leaves **85,951 usable crop fields**, and **84,348** after the 25 px rule (D-16).
- **Fix:** every paper and report quotes these numbers from the data card, and may add "the official documentation lists 124,422". The canonical numbers are also in CLAUDE.md.

### P3. Optical data ends on 2019-10-27, not in November (Modules 1 and 3)
- **Fix:** Module 1 evaluates up to 27 October 2019. Module 3's spring extension can use radar up to 4 December 2019. The documents' dataset tables should be corrected.

### P4. Modules 1 and 2 both use gap-stratified Mondrian conformal (novelty overlap)
- **Fix:** use the boundary table in section 2, written into CLAUDE.md. Concretely:
  - Module 1's claim: **intervals on reconstructed values**, including event gaps and abstaining from filling.
  - Module 2's claim: **label sets**, and their use for the earliest reliable date.
  - The code is shared; the experiments, metrics and contributions are not. The supervisors should confirm the split at the next meeting.

### P5. Module 3 picks winter-crop fields with the true crop labels
A live system would not know crop types in October.
- **Fixes:**
  1. **Report two denominators.**
     - The **oracle** one: the labelled winter-crop area, clearly marked as an upper bound.
     - The **realistic** one: all arable land, meaning everything except permanent classes (meadow, grapevine, orchard). Those are known without classification because they don't change year to year.
  2. **The realistic % sown** = flagged arable area ÷ arable area expected to be sown in autumn. The second number comes from the previous year's share, using the public French parcel register (RPG) for 2017.
  3. **Per-crop curves use Module 2's crop map from March**, when it becomes available. This is presented as revising the October figures, which is honest for a live system.

### P6. Module 3 averages radar in dB; decision D-19 averages in linear power
- **Fix:** Module 3 reads its radar from `curves.parquet`, so it gets D-19's values automatically and all modules agree. If Jalina wants dB averaging, that becomes a small ablation in her paper, not a second pipeline. For whole-field means the difference is small, but one rule keeps the modules comparable.

### P7. Compute and disk (36 GB free)
- **Fixes:**
  1. **Store cloud information per field, not as full masks.** Keep only `cloud_frac` per field-date, plus a small sample of masks for checking by eye. That's megabytes, not gigabytes.
  2. **Time the OmniCloudMask pilot** on 20 patches before committing to the full run of about 115,000 images. If CPU is too slow, run it on a GPU (a team laptop or Colab) per tile.
  3. **ERA5 daily precipitation** for 4 small areas is under 100 MB. DWD phenology is small. For SICKLE, download only the plots and dates needed.
  4. **The 53.7 GB `PASTIS-R.zip` in Downloads** can be deleted once you confirm the team copy on Drive works. That frees more space than everything above needs. It's your decision; nothing will be deleted without asking.

### P8. Céré'Obs data can't be reached from Sri Lanka (Module 3)
- **What we found (14 Dec 2026):**
  - FranceAgriMer's sites (the Céré'Obs portal, franceagrimer.fr and VisioNet) all return a firewall ("WAF") error from our connection, both from scripts and from a normal browser.
  - The historical series very likely exist. The data.gouv.fr record for the maize history (weekly, by region, 2015–2023, Licence Ouverte) points to a VisioNet file named `SCR-GRC-CEREOBS_M_depuis_2015`, which suggests per-crop files since 2015.
- **Fixes:**
  1. Email FranceAgriMer and ask for the files. The email is in [outreach/email_franceagrimer_cereobs.md](outreach/email_franceagrimer_cereobs.md), approved by the supervisors on 21 Dec 2026; send it from a university address with the supervisors in CC. The maize history is public (data.gouv.fr), so only the autumn cereals are truly a request; the maize file is asked for because its host blocks us.
  2. Ask the supervisors whether they know someone in France who can download from VisioNet.
  3. Don't wait: Level A (green-up-based pseudo ground truth) needs no outside data. Céré'Obs becomes Level B whenever it arrives.

## 6. Timeline

| When | What |
|---|---|
| 14 Dec | Data Kit v2 built (PR #3) |
| by 20 Dec | Email FranceAgriMer for Céré'Obs data (P8). Approved and sent on 21 Dec; follow up mid-January if no reply |
| 21 Dec | Module 3 approach approved ([module3_approach.md](module3_approach.md)); the check behind its Figure 3 done (Finding 8) |
| ~6 Jan | Module 1's remaining checks done (approach approved 15 Dec); Modules 2 and 3 run first pilots |
| by ~10 Jan | Every module runs its simplest baseline end to end and passes the leak test: carry-forward (M1), Random Forest at each cut-off (M2), persistence rule scored with Level A (M3) |
| Jan – mid-Apr | Layer 1: three independent papers |
| mid-Apr – May | Layer 2: the SARFill app, one view per module |
