# SARFill explained simply

_A plain-language guide to what this project is and what each module does. Every picture uses **our real data**. Figures 3 and 4 also show the **simplest first baselines** we ran, so you can see each module working. They are a starting point, not final results. (They used folds 1–4 only; the test fold 5 is untouched.)_

---

## 1. The story in one picture

Imagine you are the French Ministry of Agriculture. You want to know, **every week**, what is growing in every field, how well it is growing, and when farmers sow. Nobody can walk to millions of fields. So we use satellites.

Two kinds of satellite pass over France for free:

| | **Sentinel-2 (optical)** | **Sentinel-1 (radar)** |
|---|---|---|
| How it works | A camera. Sees colours, including near-infrared light that plants reflect strongly | Sends microwaves down and listens to the echo |
| What it tells us | **How green a field is** (NDVI, 0 = bare soil, 0.9 = lush crop) | **How rough and wet** the surface is (VV and VH, in dB) |
| Weakness | **Cannot see through clouds** | Harder to read; speckly; reacts to rain |
| Visits | about every 5 days | about every 6 days per orbit, two orbits |

![Clouds vs radar](figures/explain_1_clouds_vs_radar.png)

_Figure 1. The same square of farmland in Alsace (patch 40064):_
- _**Left:** a clear day; you can see every field._
- _**Second:** ten days later, clouds cover most of it, and that day's optical data is lost._
- _**Third:** radar on the same days. It doesn't care about the clouds. Colours mix VV, VH and their difference; towns show up pink because buildings echo strongly._
- _**Right:** the answer key, the crop in each field._

**That is the whole problem in one picture:** the optical camera gives the clearest information about crops, but clouds keep hiding it. Radar always works, but it is harder to interpret. **SARFill** ("SAR" = Synthetic Aperture Radar, + Fill) is about using radar and older clear images to **keep watching crops when clouds hide them**.

---

## 2. What we actually look at: one field's year

We don't work with single pixels. We average each **field** into one number per date, which gives a **curve** for each field over the season.

![One field's year](figures/explain_2_one_field_year.png)

_Figure 2. One soft-wheat field through the 2018–2019 season._
- _**Top:** greenness (NDVI). Green dots are clear views. Grey lines are dates when clouds hid the field. You can read the crop's life: sown in October, slow through winter, shooting up in spring, harvested in July._
- _**Middle:** radar for the same field, every few days, with no holes._
- _**Bottom:** daily rain. Wet soil makes radar brighter, which is why Module 3 needs it._

Notice the **long flat stretch from December to February** in the top panel. We simply don't know what happened there; the line just joins two dots. Across all our fields:
- **31% of optical views are lost to cloud.**
- A typical "blind period" (gap) lasts **20 days**; in winter, **35 days**.
- In Normandy there are **no** optical images at all for 8 weeks of winter.

---

## 3. The golden rule: no peeking at the future

In real life, on 1 March you only know what happened up to 1 March. Many research papers cheat by accident: they fill a cloudy date by looking at clear images **before and after** it. That's like a weather forecaster using tomorrow's newspaper. The results look great but cannot work live.

SARFill follows one strict rule: **at any date t, use only data dated on or before t.** We call t the **cut-off date**.

To enforce it, we built a **leak test**, a lie detector for code:
1. Run the module's method at date t and save the answer.
2. Scramble everything after t: shuffle it, add noise, delete some of it.
3. Run the method again. **If the answer changed, the method was secretly using the future.** It fails.

The leak test already catches three common cheats in our tests: normalising with whole-season averages, smoothing with a window that looks ahead, and counting future dates.

---

## 4. The big picture: how the pieces fit

```mermaid
flowchart LR
    A["PASTIS-R satellite data<br/>2,433 patches, France 2018-19"] --> B["Layer 0: Data Kit (done)<br/>field curves, gaps, rain,<br/>cut-off + leak test, conformal tools"]
    B --> M1["Module 1: Reconstruction<br/>What was the greenness<br/>under the cloud? (+ honest range)"]
    B --> M2["Module 2: Classification and trust<br/>Which crop is it, how early,<br/>and how sure are we?"]
    B --> M3["Module 3: Live sowing<br/>Was this field sown<br/>since the last radar pass?"]
    M1 -. "filled curves (fill vs fuse)" .-> M2
    M1 -. "filled optical (experiment E2)" .-> M3
    M2 -. "crop map from ~March" .-> M3
    M1 --> APP["Layer 2: SARFill app<br/>map + one view per module"]
    M2 --> APP
    M3 --> APP
```

| Layer | When | Who | What |
|---|---|---|---|
| 0: Data Kit | Nov – Dec 2026 | everyone | Turn raw satellite files into clean tables and shared tools. **Done.** |
| 1: Modules | Dec – mid-Apr | one person each | Three separate research questions, one paper each |
| 2: App | mid-Apr – May | everyone | A web map showing all three |

**The Data Kit in one sentence:** 69 GB of satellite image files became four tables.

| Table | Rows | What it holds |
|---|---|---|
| fields | 84,348 fields | one row per field |
| curves | 15.7 million | one row per field, date and satellite |
| gaps | 778,699 | one row per cloud gap |
| rain | 1.2 million | daily rain per patch |

The three modules read exactly the same tables, so their results are comparable.

---

## 5. Module 1: Reconstruction ("what was under the cloud?")
**Owner: Gunawardana T.U.D.**

**The question.** On a cloudy date, estimate the field's greenness (NDVI) using only radar up to that date and the last clear images, and **say how sure you are**.

**Teacher's analogy: a weather forecast.** A good forecast doesn't say "it will be 24 °C". It says "22–26 °C". And if it says that 90% of the time, the true temperature should really land inside the range 90% of the time. Module 1 does this for crop greenness: a best guess **plus an honest range**.

![Module 1](figures/explain_3_module1.png)

_Figure 3. The simplest possible method ("step 0" of Module 1's ladder), run on real data._
- **Left:** a corn field with two long cloud gaps.
  - The blue line is **carry-forward**: "assume nothing changed since the last clear view".
  - The blue shaded area is the **90% band**.
  - It is wider for longer gaps, because more time means more uncertainty.
- **Right:** across all 500,000+ test cases in fold 4, the band really contains the truth **90% of the time** in every gap-length group. It is ±0.13 for short gaps and ±0.32 for gaps over 40 days.

The band is honest **on average**. But look at the left panel: **both** gaps hide a big change.
- In the first, the field was probably cleared for sowing; greenness fell from 0.73 to 0.20.
- In the second, the corn shot up; greenness rose from 0.37 to 0.96.

Carry-forward misses both. These are **event gaps**: the cloud hid exactly the moment something important happened. **That is why Module 1 exists:**

1. **Use radar to see the change happen** under the cloud, so the guess moves when the field moves.
2. **Make the band honest even when a big change is hidden.** The computer keeps every story that could be true, such as "still green" or "already harvested", and each story is tested against past cases of its own kind. This is **label-conditional conformal prediction**. We also check the promise by gap length, stage, crop and region.
3. **Know when to abstain.** If the band would be too wide to be useful, say "I don't know" rather than inventing a number. This is measured with a risk–coverage curve.
4. **Measure the price of past-only.** Run the same model once allowed to peek at the future and once past-only. The difference is the honest cost of working live.

**The ladder of methods** (each step must beat the one before):

| Step | Method |
|---|---|
| 0 | carry-forward (Figure 3) |
| 1 | shifted typical crop curve |
| 2 | single-date radar model |
| 3 | past-only sequence model |
| 4 | two-sided model, which cheats on purpose, as an upper bound, compared with AGFlow's published numbers |

---

## 6. Module 2: Classification and trust ("which crop, how early, how sure?")
**Owner: Gurusinghe W.A.L.M. (team lead)**

> **An upgrade is proposed (15 December 2026, waiting for the supervisors).** The model becomes a part we can swap, and the system may answer with the crop, only the crop group, or "not sure yet". The simple explanation, and how to answer "which model is good?", is in [module2_approach.md](module2_approach.md). The text below describes the current plan.

**The question.** At each cut-off date during the season, **which crop is in each field**? How early can we answer **reliably**? And can we **trust** the answer when clouds have hidden the field for weeks?

**Teacher's analogy: "name that song".** After 2 seconds of a song you have a few guesses. After 10 seconds you're nearly sure. A crop is the same: in November most fields are bare soil or tiny shoots and look alike. By June each crop has its own "melody" (Figure 2).

![Module 2](figures/explain_4_module2.png)

_Figure 4. A simple first classifier (gradient boosting on monthly greenness and radar), run at each cut-off date on real data._
- **Left:** **macro-F1**, a score that weights all 18 crops equally, so rare crops count. It is **0.27 in November** and climbs to **0.70 by September**.
- **Right:** the "honest answer". Instead of naming one crop, the model gives a **set of crops** guaranteed to contain the truth 90% of the time (we measured 90–91%).
  - **November:** the set has about 6 crops ("could be any of these").
  - **June:** about 1.8 crops, and 48% of fields get exactly one.
  - **September:** 1.4 crops, and 69% of fields get exactly one.

**What Module 2 adds on top of this baseline:**
1. **Fill vs fuse.** Option one: first fill the cloud gaps with Module 1, then classify. Option two: give the classifier the raw, gappy data plus "days since the last clear view" and let it cope ("observation-aware"). Which works better?
2. **Earliest reliable date.** The first date when the crop set shrinks to **one crop** and the 90% promise still holds. This is the answer to "how early can we know?"
3. **Gap-aware trust.**
   - **Calibration:** when the model says "80% sure", it should be right 80% of the time. Is that still true for fields that haven't been seen clearly for 6 weeks? Probably not, so we test **gap-conditional temperature scaling**: adjusting confidence by how long the field has been hidden.
   - **Gap-stratified conformal sets:** the 90% promise should hold for long-gap fields too, not just on average. This is **Mondrian** again, grouped by gap.
4. **Safe set and risk–coverage:** how many fields can be labelled automatically at a given error rate?

**Why this matters to others:** from about **March**, Module 2 supplies the **crop map** that Module 3 needs, so Module 3 can tell which fields should be sown.

> **Module 1 vs Module 2, both use "conformal":**
> - **Module 1** puts a **range on a number** (NDVI between 0.4 and 0.6).
> - **Module 2** puts a **set on a label** (the crop is wheat or barley).
>
> Same maths (shared code in `conformal.py`), different questions, different papers.

---

## 7. Module 3: Live sowing detection ("was this field just sown?")

> **Approved update (21 December 2026).** Like a teacher taking attendance through a foggy window, radar is better at "about 60% of the class is here" than at "Sam walked in at 9:02". So the main result is now **how much of a region has been sown today**, with single fields answering "sown", "not sown" or "not sure yet". Details in [module3_approach.md](module3_approach.md). The text below describes the original idea.
**Owner: Gunathunga G.A.J.H.**

**The question.** Every time the radar passes, about every few days, flag the fields that were **sown since the last pass**, using past passes only. Then add the results up into a weekly figure: **"what % of the region's crop area is sown?"** Governments and grain markets watch exactly this number.

**Teacher's analogy: touching a table in the dark.** You can't see it, but you can feel whether it's smooth or bumpy. Radar "feels" the ground. Ploughing and sowing turn a smooth field rough, the radar echo jumps, and then a crop slowly grows.

![Module 3](figures/explain_5_module3.png)

_Figure 5._
- _**Left:** a corn field in spring 2019, showing radar pass by pass, greenness and rain. The green band marks **green-up**, when the crop becomes visible from space. The radar signal changes around sowing and early growth, and Module 3 must catch that change **live**, without being fooled by rain (wet soil also brightens radar)._
- _**Right:** the region-level view. This is the cumulative share of corn fields that have greened up, per region. The southern Rhône valley (orange) is weeks ahead of the north, as you'd expect. Module 3's "% sown" curves will have this shape, but several weeks earlier._

**The methods, from simple to clever:**
1. **Rule baseline (no training):** "radar jumped above its recent average and stayed up for two passes, and it didn't just rain" means sown.
2. **Rain-aware time-to-event model:** at each pass, the probability the field has been sown by now, plus a range for the sowing date.
3. **Full-season upper bound:** the same thing allowed to look at the whole season. The gap to the live version is the price of working live.

**How we check it is right.** This is the hard part: the dataset has **no sowing dates**. So we use three levels:

| Level | What | Status |
|---|---|---|
| A | **Green-up inside our data.** A field must be sown *before* it greens up; fields flagged earlier should green up earlier; meadows, vines and orchards are never sown, so any flag on them is a false alarm | **Ready.** Works for 57% of corn fields (~7,400) |
| B | **Céré'Obs**, the French government's weekly regional sowing survey | Requested by email (their site blocks access from Sri Lanka) |
| C | Real sowing dates from Germany (DWD) and India (SICKLE) | Later |

**Two seasons:**
- **Autumn 2018, winter wheat and barley** (the original idea). Hard: radar only starts on 1 October, when sowing has already begun, and autumn clouds hide green-up.
- **Spring 2019, corn.** Cleaner: radar is running the whole time.

---

## 8. Where we are now (14 December 2026)

| | Status |
|---|---|
| Dataset checked, documented (`data_card.md`, `dataset_overview.md`) | ✅ |
| 29 data decisions logged (`data_decisions.md`) | ✅ |
| Cloud masks for all 114,282 optical images | ✅ |
| Shared tables: fields, curves, gaps, rain | ✅ |
| Cut-off function, leak test, conformal tools (13 automatic tests) | ✅ |
| First baselines: carry-forward (M1), simple classifier (M2) | ✅ (Figures 3–4) |
| Céré'Obs data request | ✉️ draft ready |
| Each module's own baseline, passing the leak test | by ~10 January |
| Modules' research | January – mid-April |
| App | mid-April – May |

---

## 9. Mini-glossary

| Word | Meaning |
|---|---|
| **Patch** | A 1.28 km × 1.28 km square of land; 2,433 of them in the dataset |
| **Field / parcel** | One farmer's plot; 84,348 kept |
| **NDVI** | Greenness from optical light; 0 is bare soil, about 0.9 is a dense crop |
| **NDRE** | Like NDVI but uses "red-edge" light; better for dense crops |
| **VV, VH (dB)** | Radar echo strength with two polarisations. VH reacts more to plants, VV more to soil. dB is a log scale (−10 dB is brighter than −20 dB) |
| **Gap** | Days between two clear optical views of a field |
| **Cut-off date (t)** | "Today" in a simulation; nothing after t may be used |
| **Leak / leak test** | Using future data by accident / our detector for it |
| **Fold** | One of 5 groups of patches. Train on 1–3, tune and calibrate on 4, test once on 5 |
| **Macro-F1** | Accuracy score where every crop counts equally, so rare crops matter |
| **Calibration** | "80% sure" should mean right 80% of the time |
| **Conformal prediction** | A recipe that turns any model's guesses into ranges or sets with a guaranteed hit rate (e.g. 90%) |
| **Mondrian conformal** | The same, but the guarantee holds separately inside each group (e.g. each gap length) |
| **Event gap** | A cloud gap that hides something important (sowing, emergence, harvest) |
| **Green-up** | When a crop becomes visible from space (NDVI starts rising), some weeks after sowing |
| **Céré'Obs** | France's weekly crop-progress survey (FranceAgriMer) |

_The code that makes every figure here is `code/data_kit/explainer_figures.py`. Its numbers are saved in `outputs/explainer_stats.json`._
