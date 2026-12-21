# Module 1: the new approach

_**Approved 15 December 2026** (confirmed by the team lead). The checks in section 8 are still due by ~6 January. It builds on `SARFill_Module1_Explained.pdf` (25 Nov 2026), the additions in [research_additions.md](research_additions.md), and a first pilot on our own data._

## 1. The short version

**The job stays the same.** On a cloudy day, estimate the field's NDVI from past data only, and give a band that contains the truth 90% of the time.

**The main claim changes.** A 90% band can be right on average and still fail when it matters most. When the cloud hid a big change, such as a harvest, an ordinary 90% band in our pilot contained the truth only **24%** of the time for drops and **51%** for rises. The new approach sets the band so that it holds in those cases too.

> **Claim:** past-only NDVI filling with radar, whose 90% band holds *even when the cloud hides a sudden change*, checked by gap length, stage, crop and region, and which says "I don't know" when the band is too wide.

## 2. Why change the old approach

- **Conformal bands for radar-assisted NDVI filling are no longer new.** [You et al. (27 Nov 2026)](https://doi.org/10.1080/10106049.2026.2769677) already published them.
- **"Past-only vs two-sided" is not new on its own either.** [Scarpa et al. (2018)](https://consensus.app/papers/details/w:c2cfd65e-f551-4f47-b951-8fdcb9f15957/) compared the two.
- **Our pilot showed which ideas work on our data.** Some literature additions did not help, and one problem was larger than expected.

We have read only the abstracts of these papers. Someone must read You et al. in full by 6 January.

## 3. What the pilot found

**Setup.** We hid clear images on purpose, so the true NDVI was known. The hidden gaps copy the ages of real cloudy dates in the same month. Trained on folds 1–2, calibrated on fold 3, evaluated on 71,715 cases from fold 4. Fold 5 was not touched. The past-only model passed the leak test on three dates.

![Pilot results](figures/module1_pilot.png)

### Filling error (average NDVI error, lower is better)

| Method | All | 1–10 days | 11–20 | 21–40 | 41+ |
|---|---|---|---|---|---|
| Carry the last clear value forward | 0.090 | 0.066 | 0.102 | 0.121 | 0.145 |
| Shifted crop curve (uses the true crop) | 0.085 | 0.071 | 0.089 | 0.102 | 0.123 |
| Radar of that day only | 0.119 | 0.123 | 0.116 | 0.114 | 0.109 |
| Past-only model, no radar | 0.064 | 0.050 | 0.073 | 0.081 | 0.099 |
| **Past-only model with radar** | **0.059** | **0.050** | **0.066** | **0.071** | **0.080** |
| Straight line between clear images (sees the future) | 0.061 | 0.052 | 0.070 | 0.072 | 0.073 |
| Same model, allowed to see the future | 0.046 | 0.041 | 0.052 | 0.052 | 0.051 |

- **Radar helps in long gaps:** 19% less error after 41+ days, and nothing in the first 10 days.
- **The price of past-only is 0.013 NDVI** on average (95% interval 0.013–0.014), rising to 0.029 after 41+ days.

### Bands

| Question | Result |
|---|---|
| Does the band hold by gap length? | Yes: at least 89% in every gap group, even with one shared calibration |
| By region, if the model has seen the region? | Yes: 89–91% |
| **In a region it has never seen?** | **No: 82–87%** |
| By crop? | Uneven: 82% (leguminous fodder) to 93% (grapevine) |
| **When NDVI changed by 0.3 or more inside the gap?** | **No: about 56%, even with the standard method (CQR)** |
| Is the band useful for refusing? | Yes: refusing the widest 20% cuts error by 19%. Refusing the 20% with the oldest images cuts it by 7% |

### The fix for hidden changes

The usual approach makes groups from what is known on the day. That hardly helped: grouping by radar change moved coverage on changed fields from 56.4% to 56.8%.

What worked was calibrating by **what may have happened**: the NDVI dropped, rose, or stayed about the same. A value stays in the band if it passes the test for its own case, so nobody has to know on the day which case is true. This is called *label-conditional conformal prediction*.

| Band | Drops | Rises | No big change | Average width | Width as one interval |
|---|---|---|---|---|---|
| One band for all | 24% | 51% | 93% | 0.26 | 0.26 |
| Event-aware, 80% target for changes | 81% | 81% | 90% | 0.27 | 0.32 |
| Event-aware, 90% target for changes | 90% | 90% | 90% | 0.31 | 0.40 |

**The cost:** at the 90% target, 49% of the bands come in separate pieces, for example "still green, or already harvested". That is honest, but harder to show. Forced into one interval, the band is about 50% wider than the ordinary one.

**Radar helps to notice the change.** Its ability to rank changed fields above unchanged ones (AUC; 0.5 is guessing, 1 is perfect) rises from 0.83 to 0.90 in gaps of 41+ days.

## 4. The new method, step by step

1. **Inputs, all dated on or before the day:** last clear NDVI and NDRE, their age, the earlier clear values, radar now, radar change since the last clear image, and rain over the three days before (the day itself is left out, D-28). The crop label is **not** an input, because it is unknown on the day.
2. **Fill model:** predicts the NDVI. Start with the pilot's boosted trees. Then try one past-only sequence model, and keep it only if it beats the trees.
3. **Spread model:** gives a probability to each possible NDVI change, so it can say "two outcomes are likely".
4. **Event-aware calibration:** separate thresholds for drop, rise and no big change.
5. **Fill or abstain:** refuse when the band is too wide, and pass on the chance of a hidden change.
6. **Leak test** on the whole pipeline before any result is reported.
7. **Explain** (added 15 December, section 10): give the main reason for the estimate, for a wide band, and for a suspected change.

**Growth stage without peeking:** season of the year × greenness of the last clear image (bare below 0.35, mid, dense above 0.65). Logged as D-30 in [data_decisions.md](data_decisions.md), provisional.

## 5. What happened to each addition

| Addition | Decision | Why |
|---|---|---|
| 1.1 Narrower claim | **Adopt** | Section 1 |
| 1.2 Conformal with missing values | **Adopt as theory and a comparison** | Our gaps already copy real cloud ages. Compare with the published method (CP-MDA) |
| 1.3 Regions | **Adopt, and make it a main test** | Coverage falls to 82–87% in an unseen region |
| 1.4 Predict the change, not NDVI | **Keep, but don't claim it** | Gain of only 0.0003 with trees. Test again with the sequence model |
| 1.5 Group by radar change | **Replace** | It barely helped. Event-aware calibration does the job, and radar feeds the spread model |
| 1.6 Winkler score, whole-curve coverage, simple baselines | **Adopt** | The pilot has the Winkler score and the baselines. Whole-curve coverage is still to do |

**Also changed:** a guarantee for every gap × stage × crop combination is dropped. With one calibration-sized fold, 679 of 810 combinations have fewer than 100 cases. We report gap, stage, crop and region separately instead, and may try [Gibbs et al. (2025)](https://consensus.app/papers/details/w:ac8b186d-1a7a-48e8-b4ff-426919b3f8cb/) for overlapping groups.

## 6. Research questions and experiments

| | Question | Experiment | Priority |
|---|---|---|---|
| **RQ1** | Does the 90% band hold when the cloud hides a change? | One band, CQR, grouped CQR and CP-MDA against event-aware bands, at 70, 80 and 90% targets | **Must** |
| **RQ2** | What does past-only cost, and how much does radar win back? | Same model past-only and two-sided, with and without radar, by gap length | **Must** |
| **RQ3** | Does it hold in a new region? | Leave one region out, four times; then test how few local fields repair the coverage | **Must** |
| **RQ4** | When should it refuse? | Error against share refused: band width vs image age vs chance of a change | Should |
| **RQ5** | Does a sequence model beat the trees? | One past-only model (GRU-D style) | Should |
| **RQ6** | Can it say why, and can the reason be trusted? (section 10) | Group explanations of the estimate, the band width and the suspected change, checked against the truth | Should |
| | NDRE as a second target | Repeat RQ1 and RQ2 | Optional |

**Report every time:** error, coverage, width and Winkler score, by gap, stage, crop, region and hidden change. Intervals come from resampling whole patches.

**Folds:** train 1–3, test 5 once, then rotate. Split fold 4 by patch: half for tuning, half for calibration, because using the same fields for both weakens the guarantee.

## 7. Risks

| Risk | What we do |
|---|---|
| **Someone has already done event-aware bands for NDVI.** The calibration idea itself is known; we ran one search on it and none on its use for NDVI gaps | Targeted search by 20 December |
| **Some "changes" may be missed clouds,** not real events | Check whether the next clear image confirms the change. Hindsight is allowed for scoring only |
| **Truth exists only on clear days** | Reweighting the results to the months and regions of cloudy days gave 89% coverage and 0.070 error. This cannot rule out other differences |
| **Bands in two pieces confuse users** | Show both outcomes, or use the 80% target |
| **Event-aware bands may also fail in a new region** | Not tested yet; part of RQ3 |
| **One season, one country** | State it as a limit |

## 8. Checks still due

| By | What |
|---|---|
| 20 Dec | Read You et al. in full. Search for event-aware or label-conditional bands on NDVI or other satellite series |
| 28 Dec | Check the "changes" against the next clear image. Fix the stage and change definitions in the decisions log |
| 4 Jan | Event-aware bands in an unseen region, and the CP-MDA comparison |
| **~6 Jan** | **Review the results of these checks** |

**Continue as planned if** the search finds no paper with the same claim, most of the changes are confirmed as real, and event-aware bands still beat ordinary ones on changed fields in an unseen region.
**If not,** fall back to RQ2 + RQ3: the price of past-only, and coverage in new regions.

## 9. What other modules should know

- **The boundary holds:** Module 1 gives bands on NDVI values, Module 2 gives sets of crop labels. Both use label-conditional calibration, so each paper must cite the other.
- **`fills.parquet` has three more columns:** the chance of a hidden change (`p_event`) and the second piece of the band (`lo90_b`, `hi90_b`). `event_flag` must mean "a change is possible", which is known on the day, and not the hindsight label.

## 10. Explanations (XAI)

_Added 15 December 2026 at the team lead's request, after the approach was approved. The Module 1 owner and the supervisors still have to agree to it._

**Why add it.** Module 1 gives a number, a band, and sometimes "I don't know". A user will ask why. The app can then say: "Probably bare soil. The last clear image was green, but the radar signal has changed a lot since."

### What is new and what is not

- **Not new: explaining which inputs matter.** [Chen et al. (2023)](https://consensus.app/papers/details/w:aff35e65-6e8e-46a3-8df2-bd72aeba4e37/) already rank the inputs of a radar-to-NDVI model, and SHAP is common in remote sensing ([review, 2024](https://consensus.app/papers/details/w:aefb3e34-61cd-4400-8c47-6c3270f53340/)).
- **Not new as a method: explaining why a conformal band is wide.** [Idrissi et al. (2025)](https://consensus.app/papers/details/w:9ce4c8d3-700a-4033-9332-528128dba317/) introduced it.
- **Possible gap: doing that for satellite NDVI under clouds,** and then checking the reasons against the truth. We found nobody doing this in five short Consensus searches. That is encouraging, not proof, and we read abstracts only.

### How it works

We explain five **groups** of clues, not 22 single inputs: past clear images, days since the last one, time of year, radar, and rain. Our inputs overlap, and explaining overlapping inputs one by one [can give very wrong answers](https://consensus.app/papers/details/w:218d9af4-87de-4e1d-bd7f-890a41ffb382/) (Aas et al., 2021). [Grouping them](https://consensus.app/papers/details/w:80013dc9-132d-4817-80f1-41d265b62a85/) (Jullum et al., 2021) also keeps the answer readable.

Think of five friends solving a puzzle. To see what each one adds, we let every possible team try, 32 teams in all, and share the credit fairly. These are Shapley values. Each team is a model trained without the missing clues, so no made-up inputs are needed.

### What the pilot found (71,715 cases, fold 4)

![Explanations](figures/module1_xai.png)

**1. The last clear image misleads when something big is hidden.** Normally, past clear images are the best clue. When the cloud hid a drop, they made the estimate *worse* by 0.08, while radar made it better by 0.03. This explains why ordinary bands fail on hidden changes.

**2. Big radar reasons can be trusted, small ones cannot.** When radar moved the estimate by more than 0.20, it moved it the right way 92% of the time. Below 0.02 it was 54%, almost a coin flip. So the app should name radar as a reason only when the push is large. Pushes over 0.20 are rare: 0.8% of cases.

**3. Bands are mostly wide because the past clear images say little,** not because they are old. That was the main reason for 74% of the widest bands; age was the main reason for 1%.

**4. The reasons make physical sense.** In gaps over 20 days, when VV minus VH fell by more than 3 dB, radar pushed the estimate up by 0.16. When it rose by more than 3 dB, radar pushed it down by 0.23. [Vreugdenhil et al. (2018)](https://consensus.app/papers/details/w:e5f007e9-500d-4eb1-9837-7fb7ebc2d507/) measured the same link between this ratio and the amount of plant material.

**5. The reasons are stable.** Two sets of models trained on different fields agreed on the main reason in 86% of cases (53% by chance).

**An example.** A corn field on 15 May 2019. The last clear image, 25 days earlier, showed 0.66. Without radar the estimate was 0.67; with radar it was 0.03. The truth was 0.13: the field had been cleared. Radar does not always catch this. It pushed the estimate down by 0.15 or more in 257 of the 808 drops hidden in gaps over 20 days.

### Limits

- **A reason is not a cause.** It says what the model used, not what happened in the field.
- **Radar's share looks bigger than its extra value.** It gets credit for information that past images also carry. Taking radar away raises the error by only 0.005 (section 3). Report both numbers.
- **The band explained here is the ordinary 90% band** around a model that predicts NDVI directly. Explaining the event-aware bands is still to do.

### If it is accepted

- Report findings 1, 2 and 3 in the paper as RQ6. Do not claim "first to use XAI".
- Add three columns to `fills.parquet`: `why_value`, `why_width` and `why_event`, each naming one of the five groups, or empty when no reason is strong enough.
- Read Idrissi et al. in full before writing the claim.

## Reproduce

```bash
.venv/bin/python code/module1_reconstruction/pilot.py
```

```bash
.venv/bin/python code/module1_reconstruction/pilot_events.py
```

```bash
.venv/bin/python code/module1_reconstruction/pilot_figure.py
```

```bash
.venv/bin/python code/module1_reconstruction/pilot_xai.py
```

```bash
.venv/bin/python code/module1_reconstruction/pilot_xai_figure.py
```

`pilot.py` takes about 4 minutes on the laptop, `pilot_xai.py` about 20. Both write to `outputs/module1/`. The pilot used fold 4 to compare ideas, so its numbers guide the design and are not final results.

_Corrected 15 December 2026: the first run used rain from the same day, which breaks D-28. The numbers above are from the corrected run. They moved by at most 0.001 in NDVI error and about one point in coverage; no conclusion changed._
