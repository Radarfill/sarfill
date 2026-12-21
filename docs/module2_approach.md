# Module 2: the new approach

_**Approved** by the supervisors (confirmed by the team lead on 21 December 2026). Written 15 December 2026 by the Module 2 owner (Gurusinghe W.A.L.M.). It replaces the old Module 2 plan in [project_plan.md](project_plan.md) wherever the two differ. The crop groups (D-37) and the five pass marks (section 4) still need written agreement before fold 5 is opened (guide, step 0). The PDF's cover still says "not approved yet" because it was written before the decision. Short PDF version: [SARFill_Module2_Proposal.pdf](proposals/SARFill_Module2_Proposal.pdf). How to build it, step by step: [module2_guide.md](module2_guide.md)._

## 1. The short version

**The job stays the same.** Say which crop is in each field, as early as possible, from past data only.

**What changes is what we claim.** The old plan compared models and picked the best. The new plan says: the model is a part we can swap. Our work is the **trust layer** around it, and a fair **exam** that any model must take.

**Think of a doctor.** A good doctor does not always name the exact illness on day one. They may say "it is an infection, we need one more test". Our system does the same:

| It says | Example | When |
|---|---|---|
| The crop | "soft winter wheat" | the evidence is strong |
| The crop group | "a winter cereal" | the group is safe, the crop is not |
| Not sure yet | "ask again in 2 weeks" | the evidence is weak |

![Method](proposals/figures/m2_method.png)

> **Proposed claim:** early crop answers (crop, group or "not sure yet") that aim to be right 90% of the time, with that promise tested under cloud, for rare crops and in a region the model has never seen, and with different classifiers inside.

## 2. What to say to the evaluator

**"How do you say this model is good and that model is bad?"**

> "We don't say that from one score. First we ask: good for what? We wrote five questions with pass marks before the final test. Is it right when it answers? Is it early enough to be useful? Does it survive cloud? Are rare crops safe? Does it still work in a new region? Every model takes the same exam. In our pilot, four very different models passed and failed the same questions. So the weakness was not in one model. It was in the evidence and in the way answers are given, and that is what our method works on."

| If they ask | Short answer |
|---|---|
| **"So which model is best?"** | "It depends where you test. The network was first on all seven dates in regions it knew. In a new region, on 1 July, it was clearly last." |
| **"When can you say A beats B?"** | "Only if the gap stays when we resample whole image patches, and stays again in an unseen region. Otherwise we say: no clear difference." |
| **"Then what is your contribution?"** | "A trust layer that works with any classifier that gives probabilities, and evidence of where its promise holds and where it breaks." |
| **"Who chose the pass marks?"** | "We propose them and you agree them with us, before we open the final test fold. After that they cannot change." |
| **"Isn't 'not sure yet' just hiding?"** | "No. We always report two numbers together: how often it is right, and how many fields it answers." |
| **"Has someone done this?"** | "Parts of it. Han et al. (October 2026) already joins radar and optical images, answers early and delays unsure fields, on our dataset. We found no early crop study that tests such a promise in an unseen region. That is our main question." |
| **"What does not work yet?"** | "New regions. All four models miss 90% there, and the Lower Rhone is the hardest. That is the research problem, not something we hide." |

## 3. Weak points we found, and what we do

| # | Weak point in the old plan | Evidence | Decision |
|---|---|---|---|
| 1 | The story was a model contest | The winner changes with the region | **Remove.** Models are swappable parts |
| 2 | "Fill or fuse" as the main question | Others already classify unfilled images and join radar with optical | **Reduce** to one test: do Module 1's curves help? |
| 3 | Confidence correction by gap as a contribution | Han et al. 2026 already do it on PASTIS-R | **Keep** only as a comparison |
| 4 | Conformal sets grouped by gap length | One setting already gives 87–94% in every gap group | **Reduce** to a report |
| 5 | The 90% average hides rare crops | 9–10 of 18 crops were under 80% on 1 May; the hardest (sorghum) was at 8–29% | **Add** one limit per crop |
| 6 | "First date with a single crop" breaks its own promise | Right 86–87%, not 90%, because looking again gives more chances to be wrong | **Replace** with one rule checked over the whole season |
| 7 | Comparing long-gap with short-gap fields | Unfair: in February long-gap fields even scored better, because they are different fields | **Replace:** hide images of the same fields |
| 8 | No test in a new region | All four models break the promise there | **Add** as the main question (leave one region out) |
| 9 | Exact crop or nothing | In April the exact crop is possible for 1–10% of annual fields, the group for 76–86% | **Add** group answers |
| 10 | Easy crops lift the numbers | Limits set on all fields gave only 85–86% for annual crops | **Add** a separate promise for annual crops |

## 4. The exam

Pass marks are **proposals**. They must be agreed before fold 5 is opened.

| Question | Pass mark | Linear | Forest | Boosting | Network |
|---|---|---|---|---|---|
| 1. Right when it answers? | 90% | 91% pass | 91% pass | 92% pass | 92% pass |
| 2. Useful by 1 May? | at least the group, for half the fields | 71% pass | 67% pass | 55% pass | 70% pass |
| 3. Copes when 45 days are hidden? | loses ≤ 3 points | 20 fail | 10 fail | 14 fail | 22 fail |
| … with practice | | 2 pass | 2 pass | 1 pass | 2 pass |
| 4. Rare crops safe? (1 May) | no crop under 80% | 9 fail | 10 fail | 10 fail | 9 fail |
| … with one limit per crop | | 0 pass | 0 pass | 0 pass | 0 pass |
| 5. Still right in a new region? | 90% | 72% **fail** | 88% **fail** | 79% **fail** | 61% **fail** |

Questions 1, 2 and 5 use annual crops only. Question 5 is the plain average over the four held-out regions.

![Same failures](proposals/figures/m2_failures.png)

## 5. How the method works

1. **Features from past data only** (clear S2 images, S1 by orbit, days since the last clear image), through `cutoff.py`.
2. **Practice with hidden images.** Each training field is used a second time with its last 15, 30, 45 or 60 days of clear images removed.
3. **Any classifier** that gives probabilities.
4. **Season-long answers.** A group is named on the first date its probability passes a limit, and a crop on the first date its own probability passes the same limit. Answers are then locked. The limit is chosen on calibration data so that at most 10% of answered fields received any wrong answer.
5. **Crop sets with one limit per crop** (label-conditional conformal), shown when the user wants the list of possible crops.
6. **New regions.** Rehearsal (treat one known region as new and set the limit there), a few local labelled fields, and known regional crop shares.
7. **Leak test** on features, probabilities and answers.

**Crop groups (D-37):** grass and fodder; winter cereals; winter rapeseed; spring and summer crops; vines and orchards.

## 6. What the pilot showed

Trained on folds 1–2, limits set on fold 3, checked on 17,164 fields of fold 4. Fold 5 was not read. Code: `code/module2_classification/pilot*.py`; numbers: `outputs/module2/pilot_results.json`.

- **Practice works for every model.** Hiding 45 days costs 17 points on average, and 2 after practice. It costs about 1 point when nothing is hidden.
- **Radar helps.** With practice and 45 hidden days: 72% with radar, 67% without.
- **Safety for rare crops costs longer lists.** On 1 May the set grows from about 1.7 to 3.4 crops.
- **The group comes months before the crop** (see the figure, limits set per date). The season-long rule is stricter: at least the group for 39–58% of annual fields by 1 April and 55–71% by 1 May.
- **A new region is only partly repaired.** Counting all fields, with the forest, rehearsal lifts correct answers from 86% to 91% on average, but only 36% of fields get an answer and the Lower Rhone stays at 71%.
- **A few local fields help the sets.** With 50 local fields, coverage of the 90% set returns to 89–91% on average, but the sets grow to 5–7 crops on 1 May.

![Fixes](proposals/figures/m2_fixes.png)

## 7. What is new, and what we do not claim

| Expected to be new | Not claimed |
|---|---|
| **Main:** early crop answers whose promise is tested, and repaired, in unseen regions | Being first to answer early, delay an answer or correct confidence (Han 2026, Ringel 2024, Rashid 2026) |
| Choosing between crop, group and "not sure yet" under one season-long promise | Crop families (Turkoglu 2021) or conformal sets for families (Mortier 2025, den Hengst 2025) |
| Separating failures of the evidence from failures of the model, with one exam | That rankings change in a new region (Mann 2026, Singh 2026) |
| A fair measure of what cloud costs, on the same fields | Hiding images in training or testing (Han 2026) |

**How sure are we?** Only moderately. The search was on 15 December, and apart from part of Han et al. and Singh's public record we read abstracts only. **Han et al. (doi:10.3390/rs18213708) must be read in full first.** Full reference list: the PDF.

## 8. Research questions

| | Question | Priority |
|---|---|---|
| RQ1 | Does the promise hold in a region never seen, and what repairs it? | Must |
| RQ2 | How early can we name the group, and then the crop? | Must |
| RQ3 | What does cloud really cost, and how much do practice and radar win back? | Must |
| RQ4 | Do the conclusions survive a change of classifier, including a sequence model? | Must |
| RQ5 | Are rare crops protected, and at what cost? | Should |
| RQ6 | Do Module 1's filled curves help? | Should |

## 9. Limits to say out loud

- Pilot numbers, simple monthly features, one training run per model, no deep sequence model yet.
- The network's lead at home and its fall in a new region may change with better tuning. The exam is what stays.
- Models for a new region had fewer fields to learn from, which explains part of the drop.
- Annual-crop results assume we know from earlier years which fields are meadows, vines or orchards. Leguminous fodder is counted as annual, although it can stay for years.
- Conformal promises assume new fields are like the old ones. In a new region we report a **measured result**, never a guarantee.
- The method was shaped by looking at fold 4, so fold 4 numbers may be a little optimistic.
- Four regions, one season.

## 10. Next steps

1. ~~Supervisors accept or change this proposal~~ approved 21 Dec 2026. Still to confirm in writing: the crop groups and the pass marks (by 10 January 2027).
2. Read Han et al. 2026 in full and rebuild its accept-or-delay rule as a baseline.
3. January–February: full method, RQ1 and RQ2. From March: crop groups, then the crop map, for Module 3; RQ3–RQ6. Mid-April: fold 5 and the paper.
