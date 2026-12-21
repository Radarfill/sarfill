"""Builds docs/proposals/SARFill_Module2_Proposal.pdf (run make_figures_module2.py first)."""

from proposal_lib import SMALL, CondPageBreak, Paragraph, box, build, bullets, cm, doc, figure, h1, h2, p, references, table, title

title("RESEARCH PROPOSAL  |  SARFILL MODULE 2: CLASSIFICATION AND TRUST",
      "Which crop, how early, and can we trust the answer? Trustworthy early crop answers that do not depend on one model",
      [["Module owner", "Gurusinghe W.A.L.M. (224066J, team lead)"], ["Team Outliers", "Gunawardana T.U.D. (224063X), Gunathunga G.A.J.H. (224062T)"],
       ["Supervisors", "Dr. M. F. M. Firdhous, Mrs. K. A. Dilini T. Kulawansa"], ["Programme", "BSc (Hons) in Information Technology, Faculty of IT, University of Moratuwa"],
       ["Date and status", "15 December 2026. Upgraded approach, for the supervisors to accept or change. Not approved yet."]])

h1("1. Summary")
p("Food planners need to know which crop grows in each field long before harvest. Computers can guess this from satellite images, and many studies compete for the best score. "
  "Our first tests show that the best score is the wrong thing to chase. <b>The model that won in regions it knew was clearly the worst in a new region on 1 July</b>, and all four models we tried broke their promises in the same two places.")
box("<b>We propose</b> to stop asking \"which model is best?\" and to ask \"<b>which answers can be trusted?</b>\" For each field, and from past data only, the system names the <b>crop</b>, or only the <b>crop group</b>, or says \"<b>not sure yet</b>\". "
    "It aims to be right at least 90% of the time. We test that promise under clouds, for rare crops and in an unseen region, with several different classifiers inside.")

h1("2. The problem")
p("Think of a doctor. A good doctor does not always name the exact illness on day one. They may say \"it is an infection, we need one more test\". That answer is useful and honest. Early crop maps need the same habit, for three reasons:")
bullets("<b>Young crops look alike.</b> In winter, wheat, barley and triticale are all short green grass.",
        "<b>Clouds hide fields for weeks.</b> The computer must answer with whatever it has.",
        "<b>One score hides failures.</b> A model can be 90% right on average and still miss almost every field of a rare crop.")

h1("3. Related work and the research gap")
table(["Study", "What it does", "What we found it leaves open"], [
    ["Han et al., Oct 2026 [1]", "<b>The closest work, on our dataset.</b> Joins radar and optical images, answers early, and accepts or delays each field.", "We found no crop-group answers, no sets of crops and no test with a whole region left out."],
    ["Mann et al., 2026 [2] (preprint)", "23 models in South Africa. The ranking turns upside down in a new area.", "Optical images only. Its abstract does not mention early dates or trust."],
    ["Singh, 2026 [3] (submitted)", "Shows on our dataset that random testing hides errors in new regions.", "The public record mentions no radar, early dates or prediction sets."],
    ["Turkoglu et al., 2021 [4]", "Crop families help rare crops. A sure group can be more useful than an unsure crop.", "No promise about how often the group is right."],
    ["Ringel et al., 2024 [5]", "A stopping rule for early answers with a statistical guarantee.", "General method, not tested on crops or new regions."],
    ["Rashid et al., Nov 2026 [6]", "Early alerts in the United States, with transfer to new counties and calibrated confidence.", "Finds late or missing planting, not which crop it is."]],
    [0.24, 0.41, 0.35], "<b>Table 1.</b> The closest work we found.", split=True)
bullets("<b>Gap 1 (main): a promise that travels.</b> We found no early crop study that promises how often its answers are right and then tests that promise in a region the model has never seen.",
        "<b>Gap 2: the right level of answer.</b> Crop families are known [4] and statistical methods for families exist [7, 8], but we found no early crop study that uses them to decide between crop, group and \"not sure yet\".",
        "<b>Gap 3: is it the model or the evidence?</b> Studies usually compare scores. We found none that checks whether different models break the same promises.")
doc.append(Paragraph("<b>How sure are we?</b> On 15 December we ran six Consensus, six SciSpace and three web searches. We read part of the full text of [1], the public record of [3], and only abstracts of the others. Paper [1] must be read in full before we claim novelty.", SMALL))

h1("4. Weak points of our earlier plan")
p("We checked the earlier plan against the literature and against our own data. This is what we keep, change and remove.")
table(["Earlier plan", "What is weak", "Decision"], [
    ["Compare models and pick the best", "The winner changes with the region (Figure 2a).", "<b>Remove</b> as a goal. Models become a part we can swap."],
    ["\"Fill or fuse\" as the main question", "Others already classify unfilled images [9] and join radar with optical [1].", "<b>Reduce</b> to one small test: does Module 1 help?"],
    ["Reliable date = first day the 90% set has one crop", "Looking again every few weeks gives more chances to be wrong. These answers were right only 86 to 87% of the time, not 90%.", "<b>Replace</b> with a rule checked over the whole season."],
    ["Trust by length of cloud gap", "One setting already gives 87 to 94% in every gap group. Crops and regions differ far more.", "<b>Reduce</b> to a report. Work on crops and regions."],
    ["Compare long-gap with short-gap fields", "Unfair. In February, fields with long gaps even scored <i>better</i>, because they are different fields.", "<b>Replace:</b> hide images of the <i>same</i> fields."],
    ["Confidence correction as a contribution", "Already done on our dataset [1].", "<b>Keep</b> only as a comparison."]],
    [0.27, 0.44, 0.29], "<b>Table 2.</b> Weak points and what we do about them.", split=True)

h1("5. The new idea")
figure("m2_method", "<b>Figure 1.</b> The method. The classifier is a part we can swap. The trust layer is our contribution.")
bullets("<b>Practice with hidden images.</b> During training we hide the latest images of some fields, so every classifier learns to cope with cloud.",
        "<b>Three kinds of answer.</b> The group comes first, when it is safe, and the crop later. Once given, an answer is not changed, so it can be checked.",
        "<b>One promise for the whole season.</b> At most 10% of answered fields may have received a wrong answer at any time.",
        "<b>A fair deal for rare crops.</b> Each crop gets its own limit in the set of possible crops.",
        "<b>Getting ready for a new region.</b> We rehearse: pretend that one known region is new, and set the limits there.",
        "<b>Leak test.</b> We scramble all data after today. If any answer changes, the method is cheating.")

h1("6. How we judge: no model is simply \"good\"")
p("A score alone cannot say that a model is good [10]. Good for what? We write the questions and pass marks <b>before</b> the final test, and every classifier takes the same exam. These marks are proposals for the supervisors to agree.")
table(["Question", "Pass mark", "Linear", "Forest", "Boosting", "Network"], [
    ["1. Is it right when it answers?", "90% of fields", "91% <b>pass</b>", "91% <b>pass</b>", "92% <b>pass</b>", "92% <b>pass</b>"],
    ["2. Can it say something useful by 1 May?", "at least the group, for half the fields", "71% <b>pass</b>", "67% <b>pass</b>", "55% <b>pass</b>", "70% <b>pass</b>"],
    ["3. Does it cope when 45 days are hidden?", "loses 3 points or fewer", "20 <b>fail</b>", "10 <b>fail</b>", "14 <b>fail</b>", "22 <b>fail</b>"],
    ["&nbsp;&nbsp;&nbsp;&nbsp;with practice", "", "2 <b>pass</b>", "2 <b>pass</b>", "1 <b>pass</b>", "2 <b>pass</b>"],
    ["4. Are rare crops safe? (1 May)", "no crop under 80%", "9 crops <b>fail</b>", "10 crops <b>fail</b>", "10 crops <b>fail</b>", "9 crops <b>fail</b>"],
    ["&nbsp;&nbsp;&nbsp;&nbsp;with one limit per crop", "", "0 <b>pass</b>", "0 <b>pass</b>", "0 <b>pass</b>", "0 <b>pass</b>"],
    ["5. Is it still right in a new region?", "90% of fields", "72% <b>fail</b>", "88% <b>fail</b>", "79% <b>fail</b>", "61% <b>fail</b>"]],
    [0.31, 0.17, 0.13, 0.13, 0.13, 0.13], "<b>Table 3.</b> The exam, filled in with pilot results. Questions 1, 2 and 5 use the season-long rule on annual crops only, because meadows, vines and orchards are easy.", split=True)
p("<b>What this shows.</b> All four pass and fail the same questions. Two failures are repaired by the method, whichever classifier is inside. The last one, a new region, is still open. <b>It is our main research problem.</b>")
p("<b>When may we say \"A is better than B\"?</b> Only if the difference holds when we resample whole image patches, and again in an unseen region.")

h1("7. First evidence")
p("We trained on folds 1 and 2, set the limits on fold 3 and checked 17,164 fields in fold 4. The final test fold was not touched. The four classifiers work in very different ways.")
figure("m2_failures", "<b>Figure 2.</b> (a) The network wins at home and scores lowest in a new region, too close to boosting to separate them there. The score is macro-F1, where every crop counts the same and 1 is perfect. (b) Each mark is one classifier. All keep the 90% promise on average at home, and all break it in new regions and for the hardest crop.")
figure("m2_fixes", "<b>Figure 3.</b> (a) Average of 1 February, 1 April and 1 June. (b) Annual crops only. Lines show the average of the four classifiers, and shading the lowest and highest. Limits are set for each date on its own. The season-long rule is stricter: it names at least the group for 39 to 58% of fields by 1 April and 55 to 71% by 1 May.")
table(["Question", "Result"], [
    ["Is one model best?", "<b>No.</b> At home the network won on all seven dates. In a new region it was never clearly the best, and on 1 July it was clearly the worst."],
    ["What can be said in April?", "The exact crop for only <b>1 to 10%</b> of annual fields, but the crop group for <b>76 to 86%</b>. About 91 to 92% of those group answers were right."],
    ["Does practice help?", "<b>Yes, for all four.</b> The loss falls from 17 to 2 points on average. The cost is about 1 point when nothing is hidden."],
    ["Does radar help?", "<b>Yes.</b> With practice and 45 hidden days, accuracy is 72% with radar and 67% without."],
    ["What does safety for rare crops cost?", "Longer lists. On 1 May the set grows from about 1.7 to 3.4 crops. With no satellite data at all it would need 10 crops."],
    ["Can we repair a new region?", "<b>Partly.</b> Counting all fields, with the forest, the rehearsal lifts correct answers from 86% to 91% on average, but it then answers only 36% of fields, and the Lower Rhone stays at 71%."]],
    [0.29, 0.71], "<b>Table 4.</b> Main pilot results.", split=True)
doc.append(Paragraph("These are pilot numbers, not final results, with simple monthly averages and one training run per model. The Lower Rhone fails most: vines and orchards cover 44% of its fields. The other three regions also miss 90% for most classifiers, but by less. "
                     "Limits set on all fields gave only 85 to 86% for annual crops, so we set them on annual crops alone. This assumes we know from earlier years which fields are meadows, vines or orchards. Models for a new region also had fewer fields to learn from, which explains part of the drop.", SMALL))

h1("8. Novelty")
table(["", "What we expect to be new", "What we do not claim"], [
    ["<b>Main</b>", "<b>Early crop answers with a promise that is tested in unseen regions,</b> and ways to repair it there.", "Being first to answer early, to delay an answer, or to correct confidence [1, 5, 6]."],
    ["<b>Second</b>", "Choosing between crop, group and \"not sure yet\" during the season, with one promise for all answers.", "Crop families [4] or statistical methods for families [7, 8]."],
    ["<b>Third</b>", "Showing which failures come from the evidence and which from the model, using the same exam for different classifiers.", "Showing that rankings change in a new region [2, 3]."],
    ["<b>Fourth</b>", "A fair measure of what cloud costs, using the same fields with and without their latest images.", "Hiding images during training, or testing with missing images [1]."]],
    [0.11, 0.47, 0.42], "<b>Table 5.</b> Our contribution, stated carefully.")

h1("9. Research questions")
table(["", "Question", "How we test it", "Priority"], [
    ["RQ1", "Does the promise hold in a region never seen, and what repairs it?", "Leave one region out, four times. Try the rehearsal, a few local fields (50 to 400), and known regional crop shares [11]", "Must"],
    ["RQ2", "How early can we name the group, and then the crop?", "Share of fields answered at each date, for annual crops, against a \"crop only\" system and the accept-or-delay rule of [1]", "Must"],
    ["RQ3", "What does cloud really cost, and how much do practice and radar win back?", "Same fields with 15 to 60 days hidden, with and without practice and radar", "Must"],
    ["RQ4", "Do the conclusions survive a change of classifier?", "The same exam for four families, plus one sequence model made for satellite data", "Must"],
    ["RQ5", "Are rare crops protected, and at what cost?", "One limit for all, one per crop, and one per cluster of crops [12]", "Should"],
    ["RQ6", "Do Module 1's filled curves help?", "Same exam with and without filled values", "Should"]],
    [0.08, 0.32, 0.48, 0.12], "<b>Table 6.</b> Research questions.", split=True)
p("<b>Fair testing.</b> Folds 1 to 3 train the models. Fold 4 is split by patch: half for tuning, half for setting the limits. Fold 5 is used once, after the pass marks are fixed, and then the folds rotate.")

h1("10. Plan")
table(["When", "What"], [
    ["By 10 January 2027", "Supervisors decide on this proposal, the crop groups and the pass marks. Read Han et al. [1] in full."],
    ["January to February", "Build the full method with practice, and run RQ1 and RQ2."],
    ["From March", "Give Module 3 the crop groups early, then the crop map. Run RQ3 to RQ6."],
    ["By mid-April", "Final test on fold 5, then write the paper."],
    ["Mid-April to May", "Build the Module 2 view in the app: crop, group or \"not sure yet\", with the reason for waiting."]],
    [0.25, 0.75], "<b>Table 7.</b> Timeline.")
p("<b>Fallback.</b> If nothing repairs the promise in a new region, the paper reports that clearly: how far the promise can travel, when it breaks, and how many local fields are needed. That is still useful to anyone who builds crop maps.")

doc.append(CondPageBreak(8 * cm))
h1("11. Risks and limits")
table(["Risk", "What we will do"], [
    ["Someone publishes the same idea first. The closest paper is only seven weeks old.", "Repeat the search every month, and keep RQ1 as the main claim."],
    ["\"Not sure yet\" is used too often to be useful.", "Always report the share answered next to the share right."],
    ["Easy crops hide the hard ones.", "Keep a separate promise for annual crops, and always report them separately."],
    ["The crop groups are our own choice.", "Agree them with the supervisors before the final test, and try one other grouping."],
    ["The guarantee assumes new fields are like the old ones.", "Never call it a guarantee in a new region. Call it a measured result."],
    ["Four regions and one season.", "State it as a limit."]],
    [0.42, 0.58], "<b>Table 8.</b> Main risks.")

h1("12. What we will deliver")
bullets("A research paper on early crop answers that keep their promise.", "Open code for the trust layer, which works with any classifier that gives probabilities, and a leak test.",
        "The exam itself: questions, pass marks and a table that anyone can fill in for a new model.", "Crop groups and a crop map for Module 3, and a map view in the SARFill app.")

references([
    "Q. Han et al., \"Robust crop classification model based on asynchronous SAR and optical temporal feature fusion,\" <i>Remote Sensing</i>, 2026. doi:10.3390/rs18213708",
    "M. L. Mann et al., \"Sparse feature selection, not deep learning capacity, drives spatial transfer in crop classification,\" SSRN preprint, 2026. doi:10.2139/ssrn.7360015",
    "C. Singh, \"Reproducibility archive for: Random splits hide regional transfer error in Sentinel-2 crop-type mapping,\" Zenodo, 2026. doi:10.5281/zenodo.23134248",
    "M. O. Turkoglu et al., \"Crop mapping from image time series: deep learning with multi-scale label hierarchies,\" <i>Remote Sensing of Environment</i>, 2021. doi:10.1016/j.rse.2021.112603",
    "L. Ringel et al., \"Early time classification with accumulated accuracy gap control,\" <i>International Conference on Machine Learning</i>, 2024. arXiv:2402.00857",
    "M. T. Rashid et al., \"AgriTriageRS: a VLM-guided early-season crop planting triage from satellite time series,\" <i>Artificial Intelligence and Applications</i>, 2026. doi:10.47852/bonviewaia620211095",
    "T. Mortier et al., \"Conformal prediction in hierarchical classification with constrained representation complexity,\" 2025. arXiv:2501.19038",
    "F. den Hengst et al., \"Hierarchical conformal classification,\" 2025. arXiv:2508.13288",
    "H. Zhao et al., \"Evaluation of five deep learning models for crop type mapping using Sentinel-2 time series images with missing information,\" <i>Remote Sensing</i>, 2021. doi:10.3390/rs13142790",
    "N. Reimers and I. Gurevych, \"Why comparing single performance scores does not allow to draw conclusions about machine learning approaches,\" 2018. arXiv:1803.09578",
    "D. M. Kluger et al., \"Two shifts for crop mapping: leveraging aggregate crop statistics to improve satellite-based maps in new regions,\" <i>Remote Sensing of Environment</i>, 2021. doi:10.1016/j.rse.2021.112488",
    "T. Ding et al., \"Class-conditional conformal prediction with many classes,\" <i>Advances in Neural Information Processing Systems</i>, 2023. doi:10.52202/075280-2817"])

build("SARFill_Module2_Proposal.pdf", "Module 2", "15 December 2026", "Trustworthy early crop answers that do not depend on one model")
