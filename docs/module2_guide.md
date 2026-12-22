# Module 2: the build guide

_For Gurusinghe W.A.L.M. Use it after the supervisors accept [module2_approach.md](module2_approach.md). Written 15 December 2026. If they change the plan, change this guide first._

**The whole job in one line:** data → classifier → trust layer → exam → paper → app.

**Golden rule:** finish each step's "done when" before you start the next one.

| Step | What | By |
|---|---|---|
| 0 | Agree and freeze the rules | 10 Jan |
| 1 | Clean features | 17 Jan |
| 2 | Classifiers with cloud practice | 31 Jan |
| 3 | Trust layer | 14 Feb |
| 4 | New-region work (the heart) | 14 Mar |
| 5 | Crop map for Module 3 | 14 Mar |
| 6 | Remaining tests | 31 Mar |
| 7 | Final exam, once | 10 Apr |
| 8 | Paper | 30 Apr |
| 9 | App view | 31 May |

## Step 0. Agree and freeze the rules (by 10 January)
- Read [Han et al. 2026](https://doi.org/10.3390/rs18213708) in full. Write one page: what they do, what they don't.
- Get written agreement (an email is enough) on the **crop groups**, the **five pass marks**, and the **main claim**.
- Record it in `docs/data_decisions.md` as a new entry. Never edit the old ones.

**Done when:** you have the email, and the decision is logged.

## Step 1. Clean features (by 17 January)
- Create `features.py` from `features()` in `pilot.py`. Always read data through `cutoff.py`.
- Use the dates agreed in the plan: the 1st and 15th of each month.
- Keep the `hide` option, which removes the last clear images.
- Add a test that runs `leak_test()` on several dates.

**Done when:** the leak test passes on every date you use.

> **Done, 21 December 2026.** [`features.py`](../code/module2_classification/features.py) builds the features for all 28 cut-off dates (D-21), each with 0, 15, 30, 45 and 60 days of clear images hidden (D-38). The leak test passed on a sample of 30 patches before every table was written; results are in `outputs/module2/features/leak_log.json`. The tests in `code/module2_classification/tests/` run in CI on synthetic data, and check that a pipeline that looks a month ahead is caught. The features equal the pilot's, plus the month of the cut-off itself: the pilot dropped rows dated exactly on t, which the rule allows. Folds 1–4 only; fold 5 needs `--exam`.
>
> ```bash
> .venv/bin/python code/module2_classification/features.py --hide 0 15 30 45 60
> ```
> About 7 minutes and 3.8 GB in `outputs/module2/features/` (not committed). The first two dates (1 and 15 September 2018) are empty: no image exists before 17 September.

## Step 2. Classifiers with cloud practice (by 31 January)
- Create `train.py`. Train the four pilot models on folds 1–3, each with hidden-image copies.
- Add **one sequence model** made for satellite data (for example a small temporal transformer). Use a free online GPU if the laptop is too slow. Give it one week at most.
- Train each model with at least 3 random seeds, so you can show luck is not the reason.
- Save only probabilities: `preds.parquet`. Everything later reads this file, so models stay swappable.

**Done when:** five models write the same file format, and hiding 45 days costs 3 points or fewer.

> **Four models, 21 December 2026.** [`train.py`](../code/module2_classification/train.py) trains linear, forest, boosting and network on folds 1–3. Each training field also gets one practice copy with 15, 30, 45 or 60 days of clear images hidden, picked at random per field (D-38). The script predicts fold 4 as-is and with 45 days hidden, and writes one probability file per date, model and seed to `outputs/module2/preds/` (D-43). It covers 26 dates × 4 models × 3 seeds = 312 files, 945 MB, in about 2.3 hours on the laptop. The scores are in `outputs/module2/train_log.json`.
>
> ```bash
> .venv/bin/python -W ignore::UserWarning code/module2_classification/train.py
> ```
>
> **Cloud cost** (fold-4 fields with a clear image in the last 20 days, accuracy seen as-is minus accuracy with 45 days hidden):
> - **1 December 2018 → 15 October 2019:** forest, boosting and network stay at 3 points or fewer on every date and seed (worst 2.9). Linear goes over on three winter dates: 15 Dec 3.8, 1 Jan 5.7, 15 Feb 3.5.
> - **October and November 2018:** costs of 4–22 points. This is expected, not a failure. Images start on 17 September, so hiding 45 days removes *all* optical images on 1 and 15 October, and all of them for 57% of fields on 1 November. The model then has radar only. These dates show what radar alone gives, so report them separately.
>
> **Luck:** the three seeds agree closely. The median spread is 0.4 points of macro-F1 and 0.2 points of accuracy; the largest is 6.7 and 3.0.
>
> **Over the season** (mean macro-F1 of the best model):
>
> | Date | 1 Oct | 1 Jan | 1 Apr | 1 Jun | 1 Aug | 1 Oct 2019 |
> |---|---|---|---|---|---|---|
> | Macro-F1 | 0.24 (boosting) | 0.38 (network) | 0.48 (network) | 0.62 (network) | 0.75 (linear) | 0.78 (linear) |
>
> Network leads until June; linear leads from July. Boosting is weakest late in the season (0.66). Accuracy on recent fields rises from about 0.60 to 0.89. Accuracy is much higher than macro-F1 because rare crops are often wrong; step 3 deals with that.
>
> **Fifth model done, 22 December 2026.** [`sequence.py`](../code/module2_classification/sequence.py) adds a small sequence model made for satellite time series (L-TAE, Garnot & Landrieu 2020). It reads every clear optical image and every radar pass as one dated page, instead of monthly summaries, and learned "master queries" pick the dates that matter. To keep it past-only it is trained **date by date** (D-44): 10 epochs at the first date, then each later date starts from the previous date's weights and adds 3 epochs on data up to that date. Pages after t, hidden pages and padding are wiped before any arithmetic. Same output format as the other four (model name `sequence`): 78 more files, about 17 minutes on the laptop CPU, no GPU needed.
>
> ```bash
> .venv/bin/python -W ignore code/module2_classification/sequence.py
> ```
>
> | | 1 Jan | 1 Apr | 1 Jun | 1 Aug | 1 Oct 2019 |
> |---|---|---|---|---|---|
> | Sequence macro-F1 | 0.33 | 0.39 | 0.54 | 0.71 | 0.77 |
> | Best of the other four | 0.38 | 0.48 | 0.62 | 0.75 | 0.78 |
> | Sequence cloud cost (points) | 0.8 | 1.0 | 1.6 | 1.3 | 0.3 |
>
> - **Cloud:** from 1 December the sequence model stays under 3 points on every date and seed (worst 2.5), and has the smallest cloud cost of all five on most winter and spring dates (0.3–1.0 from mid-December to April). Reading radar pass by pass seems to fill cloud gaps best.
> - **Accuracy:** it is behind network and linear from March to July (macro-F1 up to 11 points lower), and catches up by September (0.776 on 15 October, equal to linear). It probably needs more training in mid-season; it was tuned only lightly.
> - **Luck:** the three seeds agree (median spread 1.4 points of macro-F1, largest 4.3).
> - **Bug found and fixed:** 3 of 10.9 million pages had one band missing. They were never read, but 0 × missing gave a broken value while learning, which wiped the model from 1 August in the first run. The fix and a test that fails without it are in the code.
>
> **Step 2 is done:** five models, one file format, and hiding 45 days costs 3 points or fewer for four of the five from December (linear goes over on three winter dates). Open: the network's convergence warning (60 rounds may be too few), and more mid-season training for the sequence model if time allows.

## Step 3. The trust layer (by 14 February)
- Create `trust.py` from `ledger()` and `pick()` in `pilot_method.py`.
- Split fold 4 by patch: half for tuning, half for setting the limits.
- Add one limit per crop with `MondrianClassifier` in `code/data_kit/conformal.py`.
- The pilot picks the season-long limit by simple counting. Replace this with a method that has a proper statistical guarantee (Ringel et al. 2024 is the starting point). Ask a supervisor to check this part.
- Build two rivals to beat: "crop only", and the accept-or-delay rule of Han et al.

**Done when:** at home, at least 90% of answered fields are right for every model, and no crop is under 80%.

> **Done for 4 of 5 models, 22 December 2026.** [`trust.py`](../code/module2_classification/trust.py) turns any model's probabilities into crop, crop group (D-37) or "not sure yet", with answers locked over the season (D-45).
> - **Confidence correction first:** one temperature per date. Without it the network passes no limit at all, because it says "99% sure" too often.
> - **The limit has a guarantee:** Learn-then-Test with a Bonferroni correction (the tool of Ringel et al. 2024). With 90% confidence, at most 10% of answered fields are wrong.
> - **Checking:** fold 4 split by patch into a quarter for the temperatures, a quarter for the limit and half for checking, 20 random splits × 3 seeds. Fold 5 not read.
>
> ```bash
> .venv/bin/python -W ignore code/module2_classification/trust.py
> ```
> About 30 minutes. Results in `outputs/module2/trust/trust_results.json`.
>
> | Model | Right when it answers | Fields answered | Annual fields with at least the group by 1 May | Splits at 90% or more |
> |---|---|---|---|---|
> | Linear | 91.8% | 92% | 77% | 95% |
> | Forest | 91.7% | 90% | 71% | 93% |
> | Network | 92.2% | 95% | 77% | 100% |
> | Sequence | 91.8% | 94% | 74% | 97% |
> | Boosting | refused | 0% | – | – |
>
> - **Rivals.** *Crop only* is right as often (92%) but gives annual fields an answer by 1 May for only 29–37% (ours: 71–77%). *Accept-or-delay* answers almost everyone but is right only 77–82%: each date is a new chance to be wrong, so it breaks the promise.
> - **Rare crops.** With one limit per crop, every crop is in its list for 88–90% of its fields on average (none under 80%). The lists hold 3.1–4.4 crops on 1 May. With one shared limit the lists are shorter (1.7), but about 10 crops fall under 80%.
> - **Cloud.** With the last 45 days hidden on every date, the same limits still give 90.3–92.5% right.
> - **Annual crops only** (a separate limit): 92.4–93.4% right.
> - **Boosting is refused.** At "97% sure" it is right only about 52% of the time on 1 May (for example, meadows called rapeseed), and one temperature per date cannot repair that. The trust layer says "not sure yet" to all its fields: no wrong answers, but nothing useful. Open item: check boosting's settings.
> - **For the supervisors (D-45):** the season-long limit is set on whole seasons of other fields from the same year, standing in for last year's data. The team lead chose this; a supervisor should confirm it.

## Step 4. New regions, the heart of your paper (by 14 March)
Leave one region out, train and set limits on the other three, then test on it. Do this four times. Then try the repairs, one at a time:
1. **Rehearsal:** pretend one known region is new, and set the limit there.
2. **A few local fields:** 50, 100, 200, 400.
3. **Known crop shares** of the region.
4. The best two together.

Always report **two numbers together:** % right and % answered. Show every region, especially the Lower Rhone.

**Done when:** you have one table with four regions × each repair × each model. A bad result is still a result.

## Step 5. Crop map for Module 3 (by 14 March)
- Give the Module 3 owner `calibrated.parquet`: crop, group or "not sure yet" for each field and date.
- Agree the columns with them in February, before you build it. If group answers need new columns, update the format list in `CLAUDE.md`.

**Done when:** they can load it and confirm it works.

## Step 6. Remaining tests (by 31 March)
- Cloud: hide 15, 30, 45 and 60 days, with and without radar.
- Crop groups: try one other grouping.
- Module 1's filled curves: with and without.

**Short of time?** Drop the Module 1 test first, then the second grouping. **Never drop step 4.**

**Done when:** every research question has one table or one figure.

## Step 7. The final exam (by 10 April)
1. Freeze the code and tag it in Git.
2. Run the leak test again.
3. Open fold 5 **once** and fill in the exam table.
4. Then rotate the folds, without changing any setting.

If a result is bad, **do not go back and tune.** Report it.

**Done when:** the exam table is filled, with ranges from resampling whole patches.

## Step 8. The paper (by 30 April)
Write the easy parts early: method in February, related work in March. Order: problem → gap → method → exam → results → limits. Search again for new papers before you submit, and every month until then.

**Done when:** both supervisors and one teammate have read it.

## Step 9. The app view (May)
A map where each field shows the crop, the group or "not sure yet". A date slider shows answers arriving through the season. Clicking a field shows the reason for waiting.

**Done when:** a person who doesn't know the project can use it without help.

## Every week
- Monday: pick one "done when" to reach. Friday: write three lines (did, found, stuck).
- Commit small pieces through pull requests. Log every data decision.
- Show the supervisors one figure every two weeks.

## Five mistakes to avoid
1. Opening fold 5 early "just to check".
2. Changing pass marks after seeing results.
3. Spending weeks tuning one model. Your work is the trust layer.
4. Saying "guaranteed" for a new region. Say "measured".
5. Reporting % right without % answered.

## If things go wrong
| Problem | Do this |
|---|---|
| Han et al. already did your main claim | Stop and talk to the supervisors. Possible new focus: how many local fields a new region needs |
| Nothing fixes new regions | The paper becomes "how far the promise travels, and when it breaks" |
| The sequence model is too slow or weak | Report it honestly and keep the four others |
| You are 2 weeks late | Cut step 6, not step 4 |
