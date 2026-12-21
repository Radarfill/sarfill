# Module 3: the approach

_**Approved** (confirmed by the team lead on 21 December 2026). The approved text is [SARFill_Module3_Proposal.pdf](proposals/SARFill_Module3_Proposal.pdf), revised on 19 December 2026; its cover still says "not approved yet" because it was written before the decision. This page follows it and replaces the old Module 3 plan in [project_plan.md](project_plan.md) wherever the two differ. It builds on `Module3_Live_Sowing_Detection_Full.pdf` (6 Dec 2026), [research_additions.md](research_additions.md) and a first pilot on our own data._

## 0. What the approved version adds to the 15 December draft

| | What changed | Where |
|---|---|---|
| **A fairer calendar** | Radar must also beat the calendar scaled by each region's share of spring crops, before we claim it sees sowing and not just the crop | Sections 4, 6, 7 |
| **Fair testing** | Leave one region out, combined with the folds; the final test uses fold 5 of the held-out region only, once (D-40) | Section 6 |
| **Figure 3 check** | The corn sowing curves had two doubts. Both are now explained (Finding 8) | Section 3 |
| **Céré'Obs** | The maize history is already public on data.gouv.fr; only autumn wheat and barley must be requested. One email asks for both | Section 7 |
| **Research gap and novelty** | Four gaps and four careful claims, written down | Section 1 |
| **New baseline** | Bayesian change detection, next to CuSum and the simple rules | Sections 4, 6 |

## 1. The short version

**The job stays the same.** Each time the radar satellite passes, say which fields have been sown, using only data from the past.

**Think of a teacher taking attendance through a foggy window.** It is hard to say exactly when each child walked in. It is much easier to say "about 60% of the class is here". Our pilot found the same for radar and sowing: weak on the exact date of one field, useful for the share of a whole region.

So we suggest three changes:

1. **Make the regional "% of fields sown" the main result.** Single-field flags come second, with an honest "not sure yet".
2. **Use the VV/VH ratio as the main radar signal,** not VV alone. Rain fools VV, and hardly touches the ratio.
3. **Find real sowing dates for a few fields.** We added daily temperature and estimated dates from it, but the estimates still depend on one number we don't know (Findings 7 and 8). This is the biggest gap today.

> **Claim:** from past radar passes only, a live estimate of how much of a region has been sown, tested in regions the model has never seen and against a calendar that already knows the region's crop mix, plus field flags that say "not sure yet" when the signal is weak.

### The research gap

| Gap | What we found missing | Closest work |
|---|---|---|
| **1 (main): live regional progress from radar** | No study we found estimates the share of a region sown from past radar passes only, and tests it in a region the model has never seen | Chen et al. 2025 (radar coherence, corn, compared with progress reports) |
| 2: before the leaves | In-season planting and emergence methods use optical images, so they wait for green leaves and clear skies | Gao et al. 2020 and 2021; Shao et al. 2026 (preprint) |
| 3: rain in live use | Afterwards, a rain jump can be recognised from later passes. A live method must decide now | Ygorra et al. 2026 (near-real-time CuSum, south-west France) |
| 4: honest answers | No error range for the share sown, and no "not sure yet" | Komisarenko et al. 2022 (refusing, for grass mowing) |

### What we expect to be new, and what we do not claim

| | Expected to be new | Not claimed |
|---|---|---|
| Main | Live regional sowing progress from past radar passes, tested in unseen regions and against the crop-mix calendar | Being first to detect sowing with radar (Shang 2020, Chen 2025, Xu and Zhu 2026), or to compare it with progress reports (Chen 2025) |
| Second | The cost of working live: the same model with past passes only and with the full season | Being first to monitor crops during the season |
| Third | How rain affects live sowing flags for VV, VH and their ratio, pass by pass | The VV/VH ratio itself (Xu and Zhu 2026) |
| Fourth | "Not sure yet" for fields, error ranges for regions | The idea of refusing to answer |

**How sure are we?** Two Consensus searches and one web search (15 December), abstracts only. **Chen et al. 2025 must be read in full by 10 January**, before any claim of novelty is published. The full references are in the proposal PDF.

## 2. One warning before the numbers

**PASTIS-R has no sowing dates.** The pilot used a stand-in: the day a field turns green, seen afterwards in clear images. Corn turns green some weeks after sowing, so we assumed 40 days, and repeated the test with 30 and 50. Finding 7 replaces this fixed number of days with a count of heat.

The pilot can therefore show whether a signal is useful. It cannot show how many days off our sowing dates are.

## 3. What the pilot found

**Setup.** Spring 2019, mostly corn. Tuned and trained on folds 1–3, checked on fold 4. Fold 5 was not touched. Features and rule scores passed the leak test on two dates.

![Pilot results](figures/module3_pilot.png)

### Finding 1: rain fools VV, not the ratio

Share of passes where the signal suddenly jumps up, in corn fields, March to May:

| Rain on the pass day and the day before | VV | VH | VV/VH ratio |
|---|---|---|---|
| 0–1 mm | 3% | 3% | 5% |
| 1–5 mm | 8% | 7% | 6% |
| 5–10 mm | 17% | 14% | 7% |
| over 10 mm | **29%** | **25%** | **8%** |

Wet soil raises VV and VH together, so dividing one by the other cancels most of it.

### Finding 2: simple rules are weak, and the ratio is the best of them

Each rule was set to wrongly flag about 10% of permanent fields (meadow, vines, orchards), which are never sown. Checked on 1,558 corn fields:

| Rule | Corn flagged before it turned green | Does the flag order match the green-up order? (0 = no, 1 = perfectly) |
|---|---|---|
| VV rises (the original rule) | 67% | 0.15 |
| VV rises, ignoring rainy passes | 19% | 0.44 |
| VV compared with neighbouring fields | 14% | 0.41 |
| **VV/VH ratio rises** | **32%** | **0.52** |

Pure luck scores 0.08 or less in the last column.

- **The original rule flags many fields, but at the wrong time.** Half its flags come 62 days or more before green-up, which is probably rain or ploughing.
- **The ratio knows more about timing, but misses two fields in three.**
- **Checking that the field looks bare first** raises the ratio rule from 32% to 45%, but the order match drops to 0.42.

### Finding 3: comparing with neighbours is not the answer we hoped for

It removes rain very well, and I recommended it earlier for that reason. But it also removes much of the sowing signal. The likely reason is that neighbours are sown in the same week; we have not tested that. In the learned model it made timing 0.33 days worse (95% range 0.19 to 0.47) than plain radar.

### Finding 4: for one corn field, radar adds little to the calendar

We asked a model how many days are left until a corn field turns green. Knowing only the date and region, it is off by 3.5 to 7 days.

- Adding radar improves that by **0.33 days** (0.15 to 0.56).
- Adding radar on top of past clear images improves it by **0.02 days**, which is no real gain.

### Finding 5: for a whole region, radar beats the calendar

A model looked at all field types without being told the crop, and estimated the share of fields sown. Each region was tested by a model trained only on the other three. Error in percentage points, averaged over five dates:

| Region never seen before | Calendar only | Past clear images | Radar |
|---|---|---|---|
| Alsace-Lorraine | 5.7 | 5.0 | **3.8** |
| Lower Rhone valley | 4.5 | 15.1 | **3.3** |
| Normandy | 6.2 | 1.0 | **0.4** |
| Saone and Ain | **3.9** | 4.8 | 5.9 |
| **Average** | 5.1 | 6.5 | **3.3** |

- **Radar beats the calendar by 1.8 points** (1.3 to 2.3). This held with 30 and 50 days too, and without the Lower Rhone valley.
- **Radar does not clearly beat past clear images everywhere.** Most of that win comes from the Lower Rhone valley. Without it the gap is 0.25 points (−0.06 to 0.48), which could be nothing.
- **It lost in one region,** Saone and Ain.

**Be careful with this result:**
- This is against the **plain** calendar. The fairer crop-mix calendar (section 4) is still to be run.
- Much of the skill is telling spring-crop fields from meadow and winter crops, not seeing the sowing day. Among spring crops alone, radar ranks sown above unsown fields only 60% of the time in a new region (50% is guessing).
- Four regions and one spring is a small test.
- We left out three mixed crop groups, and spring fields whose green-up date was too uncertain. The shares are of fields, not of area.

### Finding 6: autumn cereals are too cloudy to score this way

Only 657 cereal fields in fold 4 have a clear enough green-up date. The best rule got about 30% of them in time. Autumn needs the Céré'Obs survey.

### Finding 7: temperature helps, but does not give us exact dates

**The idea.** Corn is like a cake: it needs a fixed amount of heat, not a fixed number of days. So we start on the day the field turned green and count the heat backwards until we reach the amount corn needs. That day is the estimated sowing day.

**The catch.** Nobody has measured how much heat corn needs to reach *our* green-up point. We assumed 3 to 6 leaves and used [Wisconsin](https://corn.aae.wisc.edu/AA/A016.aspx) and [Delaware](https://www.udel.edu/academics/colleges/canr/cooperative-extension/fact-sheets/corn-growth-stages-and-management) growth tables. We tried three values on 6,324 corn fields:

| Heat needed (°C-days) | Typical sowing date | Sown by 13 April | Believable? |
|---|---|---|---|
| Low: 160 (about 3 leaves) | 17 May | 3% | Looks late |
| **Middle: 230 (4–5 leaves)** | **21 April** | **16%** | **Best match** |
| High: 330 (6 leaves) | 20 March | 65% | No, too early |

Céré'Obs reported [16% of French corn sown](https://www.reussir.fr/lesmarches/cours-stables-baissiers-malgre-des-craintes-pour-la-recolte) around 9–16 April 2019. The middle value gives the same number. That is encouraging, but it is one national figure against our four regions, so it supports the middle value and does not prove it.

**What held up.** We repeated Finding 5 with these dates, for corn only. Radar still beat the calendar in regions it had never seen, for all three heat values:

| Heat value | Calendar error | Radar error | Radar better by (95% range) |
|---|---|---|---|
| Low | 2.6 | 1.6 | 1.1 (0.7 to 1.5) |
| **Middle** | **6.0** | **3.8** | **2.2 (1.5 to 2.9)** |
| High | 8.7 | 6.2 | 2.5 (1.8 to 3.4) |

It still lost in Saone and Ain each time. Without the Lower Rhone valley, radar and past clear images were equally good for the low and middle values.

**What did not.** Single-field dates are still weak. With the middle value, the ratio rule lands within 15 days of the estimated date for only 19% of corn fields. Giving every field its region's typical date, known only afterwards, does it for 71%.

**So:** use these dates to compare methods and to track a region. Do not quote "X days of error" for a single field until the heat value is checked against real sowing dates.

### Finding 8: the check behind the proposal's Figure 3 (21 December)

The proposal's Figure 3 shows the share of corn sown in spring 2019 for the three heat values, and names two doubts. Both are explained, and neither changes Findings 5 or 7.

![Figure 3 check](figures/module3_fig3_check.png)

_Left: the figure as in the proposal. Right: after the two fixes below. The curves on the right use 6,127, 5,466 and 2,063 fields (little, middle and much heat), because impossible dates are left out._

**Doubt 1: the "much heat" curve stops at 79%.** Think of counting days back on a calendar that starts on 1 January: if you need more days than the calendar has, you get no answer. Our temperature table for this season starts on 1 January 2019. For 1,325 fields (21%), 330 °C-days had not built up between 1 January and green-up. Those fields got no date and were counted as "never sown", so the curve stops at 79%.

These fields are not missing data. They tell us that the heat value is too high for them, because corn is not sown in winter. We call a date **impossible** when it is missing or before 1 March (D-41):

| Heat value | Impossible dates | Normandy | Alsace-Lorraine | Saone and Ain | Lower Rhone valley |
|---|---|---|---|---|---|
| Little (160) | 3% | 9% | 3% | 1% | 2% |
| **Middle (230)** | **7%** | **32%** | 7% | 2% | 3% |
| Much (330) | **39%** | 67% | 57% | 7% | 9% |

- **The much-heat value is not believable:** two dates in five are impossible.
- **The middle value is believable in three regions, but not in Normandy,** where a third of the dates are impossible. Normandy is cooler, and its corn greens up later (median 23 June); its fields may need less heat to reach our green-up point, or our green-up date may be late there. Normandy needs its own check.

**Doubt 2: the jump from about 20% to 75% in one week of late April.** This comes from the clouds, not from sowing. Green-up is known only as an interval between two clear images, and we used its middle. In Alsace-Lorraine, which holds 53% of our corn fields, the images of 25 and 30 May were cloudy, so many fields have the same interval (4 to 19 June) and the same middle. The same heat count then gives them all nearly the same sowing date.

**The fix:** spread each field's sowing date evenly between the dates counted back from both ends of its interval. The biggest rise in one week falls from 56 points to 16 for the middle value. The middle value then gives **18%** sown by 13 April, still close to the 16% that Céré'Obs reported for all of France.

**What follows:**
- Show the share sown **per region**, not pooled, because Alsace-Lorraine has more than half of the fields.
- Use the spread dates for curves. For single-field scores, keep the middle date and always show all three heat values.
- Real dates (DWD, Céré'Obs) are still needed to choose the heat value. The middle value is the working choice, not a proven one.

## 4. The method, step by step

1. **Inputs, all from the past:** VV, VH and their ratio from both orbits, their change over the last 1 to 8 passes, the last clear greenness, and rain up to the day before (D-28).
2. **Simple rule (baseline):** the ratio rises and stays up for two passes, in a field that looked bare.
3. **Other baselines:** CuSum and Bayesian change detection, and three calendars: the plain calendar, the **calendar scaled by the region's share of spring crops**, and past clear images.
4. **Learned model:** the chance that each field has been sown by today. Never give it the crop label.
5. **Field answer:** sown, not sown, or "not sure yet".
6. **Regional answer:** the share of fields **and of area** sown, with an error range.
7. **Leak test** on the whole chain before any result is reported: scramble all data after today; if any answer changes, the method is cheating.

**The crop-mix calendar** is the baseline that matters most. The plain calendar does not know that a new region has, say, more corn and less meadow, and radar does. So part of radar's win in Finding 5 may be recognising spring crops, not seeing sowing. The scaled calendar gets that knowledge for free (from the true crop shares, which is generous to it). **Radar must beat it before we say that radar sees sowing.**

## 5. What happened to each addition

| Addition | Decision | Why |
|---|---|---|
| 3.1 Compare with neighbours to remove rain | **Replace with the ratio;** keep as a comparison | It hides sowing too (Finding 3) |
| 3.2 Corn sowing dates from temperature | **Done, with limits** | Good enough to compare methods; not for days of error (Finding 7) |
| 3.3 Baselines: CuSum and Bayesian change detection | **Adopt** | Our simple CuSum flagged 8% of corn in time or fewer. The Bayesian method is not tried yet |
| 3.4 Delay against false alarms | **Adopt** | The ratio rule catches 18%, 25%, 32% and 44% in time when 2%, 4%, 9% and 18% of permanent fields are wrongly flagged |
| 3.5 Which radar channel | **Adopt, now central** | The ratio won (Findings 1 and 2) |
| 3.6 Error range on % sown, and "not sure yet" | **Adopt** | Needed for the new main result |
| 3.7 Coherence | **State as the main limit** | Not in PASTIS-R; the best published detectors use it |

**This also changes fix 2 of problem P1** in the project plan, which relied on comparing each field with its neighbours.

## 6. Research questions and experiments

| | Question | Experiment | Priority |
|---|---|---|---|
| **RQ1** | How well can we track the share sown in a region, live? | Leave one region out. Compare with the calendar, the crop-mix calendar and past clear images; then with Céré'Obs if it arrives | **Must** |
| **RQ2** | How early and how reliably can one field be flagged? | Simple rules, CuSum, Bayesian change detection and the learned model: delay against false alarms, with all three heat values | **Must** |
| **RQ3** | What does working live cost? | Same model with past passes only and with the full season | **Must** |
| **RQ4** | Do clear images help, and do Module 1's fills help more? (E2) | Radar only, plus past clear images, plus Module 1 fills | Should |
| **RQ5** | When should it say "not sure yet"? | Error against the share of fields left undecided | Should |
| | Does it work in other countries? (E4) | DWD and SICKLE dates | Optional |

**Fair testing (D-40).** PASTIS-R's five folds mix the four regions, so the two are combined. For each held-out region, models train on folds 1–3 of the other three regions and are tuned on fold 4 of those regions. The final test uses **fold 5 of the held-out region only, once**. The pilot used fold 4 of the held-out region. Every result that uses estimated corn dates is shown for all three heat values.

## 7. Data for checking

| Data | What it gives | Status |
|---|---|---|
| PASTIS-R | Fields, crops, radar and optical images, four regions | Ready |
| ERA5 rain and temperature | Rain to explain radar jumps, heat to estimate corn sowing | Ready (`rain.parquet`, `temperature.parquet`) |
| **Céré'Obs maize**, spring 2019, weeks 14–24 | Weekly share of area sown and emerged, per region | **Public** on [data.gouv.fr](https://www.data.gouv.fr/datasets/64930488d4141f679ae78d17) (Licence Ouverte 2.0), but the file sits on FranceAgriMer's servers, which block us. A copy is asked for in the same email |
| **Céré'Obs wheat and barley**, autumn 2018, weeks 36–50 | The same, for winter cereals | **Not public.** Requested by email ([outreach/email_franceagrimer_cereobs.md](outreach/email_franceagrimer_cereobs.md)); approved by the supervisors |
| DWD crop records (Germany) | Observed sowing and growth dates on the same fields, including maize; could check the heat value | Open data, backup, not downloaded yet |
| SICKLE (India) | Field sowing dates in another country | Optional |

**How Céré'Obs is used:** (1) check the live regional curve, (2) choose the corn heat value, (3) make the autumn test possible. **We will not choose the heat value and test on the same region.** Céré'Obs gives regions larger than our tiles and counts area, while our pilot counted fields, so we compare the shape and timing of the curves, not only the exact numbers.

**If it never arrives,** the project does not stop: spring corn stands on its own, and autumn becomes a limit we state.

## 8. Risks

| Risk | What we do |
|---|---|
| **The autumn Céré'Obs data never arrives, or the maize file can't be obtained** | Use spring corn alone, and check the heat value with DWD records if they allow it |
| **Our sowing dates are estimates,** and the heat value moves them by weeks | Always show all three heat values. Never quote "days of error" for one field until real dates confirm it |
| **The signal may be ploughing, not sowing** | Say "prepared or sown" unless real dates prove otherwise |
| **The regional win may be crop recognition, not sowing** | Compare with the crop-mix calendar, and report spring crops alone |
| **PASTIS-R has no radar coherence,** which the strong detectors use | State it as the main limit of the data |
| **Four regions, one season** | State it as a limit |

**Fallback.** If radar does not beat the crop-mix calendar, or real sowing dates show that it does not beat the calendar, the paper becomes "what Sentinel-1 can and cannot say about sowing, live", built on the rain and ratio results.

## 9. Plan

| When | What | Who |
|---|---|---|
| 21 Dec 2026 | Proposal approved; Céré'Obs email approved by the supervisors | done |
| As soon as possible | Send the Céré'Obs email from a university address, supervisors in CC; write the date in the email file | team lead |
| ~~10 Jan~~ done 21 Dec | Run the check behind Figure 3 (Finding 8) | done |
| By 10 Jan 2027 | Read Chen et al. 2025 in full. Redraw Figure 3 per region with spread dates. Add the crop-mix calendar and the Bayesian baseline. Look for real sowing dates in the DWD records. Check the heat value in Normandy | Module 3 owner |
| Jan – mid-Apr | Experiments for RQ1–RQ5 under the fair-testing rule, then the paper. Add the Céré'Obs comparison when the data arrives | Module 3 owner |
| Mid-Apr – May | Module 3 view in the SARFill app: regional progress, field flags and "not sure yet" | Module 3 owner |

**Deliverables:** a paper on live regional sowing progress from past radar passes; open code with a repeatable leak test; `progress.parquet` (weekly share sown per region) and `sowing.parquet` (field flags); a map view in the app.

## 10. What other modules should know

- **Module 1:** past clear images already did as well as radar for corn timing, so RQ4 is a real test of your fills.
- **Module 2:** the live model needs no crop map. Your map from March would allow a separate figure per crop.

## Reproduce

```bash
.venv/bin/python code/module3_sowing/pilot.py
```

```bash
.venv/bin/python code/module3_sowing/pilot_figure.py
```

```bash
.venv/bin/python code/data_kit/temperature.py
```

```bash
.venv/bin/python code/module3_sowing/sowing_dates.py
```

```bash
.venv/bin/python code/module3_sowing/figure3_check.py
```

`pilot.py` takes about 5 minutes on the laptop and writes to `outputs/module3/`. Fold 4 was used to compare ideas, so these numbers guide the design and are not final results.
