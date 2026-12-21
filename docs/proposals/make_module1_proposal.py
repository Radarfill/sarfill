"""Builds docs/proposals/SARFill_Module1_Proposal.pdf (run make_figures.py first)."""

from proposal_lib import SMALL, CondPageBreak, Paragraph, box, build, bullets, cm, doc, figure, h1, h2, p, references, st, table, title

# ------------------------------------------------------------------ title block
meta = [["Module owner", "Gunawardana T.U.D. (224063X)"], ["Team Outliers", "Gurusinghe W.A.L.M. (224066J, lead), Gunathunga G.A.J.H. (224062T)"],
        ["Supervisors", "Dr. M. F. M. Firdhous, Mrs. K. A. Dilini T. Kulawansa"], ["Programme", "BSc (Hons) in Information Technology, Faculty of IT, University of Moratuwa"],
        ["Date and status", "15 December 2026. The approach was approved on this date. The explainable AI (XAI) part (section 7) was added afterwards and still needs agreement."]]
title("RESEARCH PROPOSAL  |  SARFILL MODULE 1: RECONSTRUCTION",
      "Seeing crop change through clouds: past-only NDVI filling with bands that hold when a sudden change is hidden", meta)

h1("1. Summary")
p("Satellites measure how green a crop is with an index called NDVI. Clouds often hide the field, sometimes for weeks. Radar passes through clouds, so it can help to estimate the missing NDVI. "
  "Recent methods also give a range, or <b>band</b>, that should contain the true value 90% of the time.")
p("Our first tests show a problem with such bands. They are right on average, but they fail when it matters most. When the cloud hid a sudden drop in greenness, such as a harvest, an ordinary 90% band contained the truth only <b>24%</b> of the time.")
box("<b>We propose</b> a method that estimates NDVI on a cloudy day from past data only, with a 90% band that still holds <b>when the cloud hides a sudden change</b>. It says \"I don't know\" when the band is too wide, and it uses <b>explainable AI (XAI)</b> to give the main reason for its answer. "
    "In a first test, the new band held 90% of the time for drops, rises and unchanged fields alike, but it was wider.")

h1("2. The problem")
p("Figure 1 shows a real corn field from our dataset. The last clear image said the field was green. Twenty-five days later it was nearly bare. A model that only looks at past images still says \"green\". Radar noticed the change.")
figure("example", "<b>Figure 1.</b> One corn field in Alsace-Lorraine, 2019. We hid the 15 May image on purpose, so the true value is known. This is a case where radar worked well. "
       "It does not always: in gaps of more than 20 days, radar pushed the estimate clearly down (by 0.15 or more) for 257 of 808 hidden drops.")
p("Three things make this hard in practice:")
bullets("<b>Only the past is available.</b> A farmer or an agency needs today's answer today. Many filling methods also use images taken after the gap.",
        "<b>The user must know how far to trust the number.</b> A single value hides the risk.",
        "<b>Harvest, mowing and fast growth are the events people care about,</b> and they are the cases where a band built on average behaviour fails.")

h1("3. Related work and the research gap")
table(["Study", "What it does", "What we found it leaves open"], [
    ["Scarpa et al., 2018 [1]", "Estimates NDVI from radar and optical images. Compares past-only and two-sided versions.", "No calibrated bands mentioned."],
    ["Garioud et al., 2021 [2]", "Recurrent network turns radar series into NDVI for over 140,000 plots in France.", "Reports accuracy. No calibrated bands mentioned."],
    ["Chen et al., 2023 [3]", "Fuses radar, optical and weather data. Ranks the inputs and estimates uncertainty with an ensemble.", "Explains the estimate, not the uncertainty."],
    ["Fallah et al., 2026 (AGFlow) [4]", "Rebuilds missing images on PASTIS-R, the dataset we use.", "Uses images from after the gap. No calibrated bands reported."],
    ["You et al., 2026 [5]", "Transformer for NDVI gaps, with and without radar. Bands from split conformal prediction.", "Closest published work. Its abstract does not mention hidden sudden changes."],
    ["Bui and Le, 2026 [6] (under review)", "Tests whether bands for filled Sentinel-2 survive real clouds, on coffee fields in Vietnam.", "Focuses on the difference between clear and cloudy days. Its public pages do not mention hidden sudden changes."],
    ["Il Idrissi et al., 2025 [7]", "General method to explain why a conformal band is wide.", "Not applied to satellite data in its abstract."]],
    [0.22, 0.40, 0.38], "<b>Table 1.</b> The closest work we found.")
p("From this we see four gaps:")
bullets("<b>Gap 1 (main): hidden sudden change.</b> We found no study that reports, or repairs, how often an NDVI band holds when the cloud hid a sudden change.",
        "<b>Gap 2: the price of working live.</b> Past-only and two-sided filling have been compared, but we found no comparison that also covers calibrated bands.",
        "<b>Gap 3: new regions.</b> A band calibrated in one place may fail in another. This is rarely reported for NDVI filling in the work we found.",
        "<b>Gap 4: explainable AI (XAI).</b> Studies explain which inputs matter. We found none that explains why an NDVI band is wide and then checks the reasons against the truth.")
doc.append(Paragraph("<b>How sure are we?</b> This table comes from abstracts and public project pages, except AGFlow [4], of which we read most of the preprint. We could not open the full text of You et al. [5], and the paper by Bui and Le [6] is not public yet. "
                     "Both must be read in full before we publish any claim of novelty.", SMALL))

h1("4. The idea")
p("Think of a detective with three possible stories: the field was cut, the field grew fast, or nothing much happened. An ordinary band checks every value against what is normal, so \"nothing happened\" always wins. "
  "We check each story against past cases <b>of its own kind</b>. If \"already harvested\" fits as well as past harvests did, it stays in the band.")
figure("method", "<b>Figure 2.</b> The method. Nobody has to know on the day which story is true.")
h2("In technical terms")
p("Let <i>x</i> be the past-only inputs and <i>y</i> a possible NDVI value. Comparing <i>y</i> with the last clear value puts it in one of three classes <i>k(y)</i>: drop (change of -0.30 or less), rise (+0.30 or more), or no big change. "
  "A spread model gives a score <i>s(x, y)</i> that is high when <i>y</i> looks unlikely. The band is")
doc.append(Paragraph("C(x) = { y : s(x, y) <font name='DJ'>≤</font> q<sub>k(y)</sub> }", st("eq", fontName="NS-I", fontSize=11, alignment=1, spaceBefore=2, spaceAfter=8)))
p("where q<sub>k</sub> is the conformal quantile calculated only from calibration cases of class <i>k</i>. This is <b>label-conditional conformal prediction</b> [8]. "
  "If calibration and new cases are exchangeable, the target coverage holds inside each class, not only on average. Fields in the same area are related and regions differ, so we test this assumption instead of relying on it.")
bullets("<b>The band can have two pieces,</b> for example \"still green, or already bare\". That is honest, and the app will show both.",
        "<b>It can refuse.</b> If the band is too wide to be useful, the answer is \"I don't know\".",
        "<b>It gives a reason.</b> Explainable AI (XAI) shows which clue mattered most. Section 7 explains how.")

h1("5. Novelty")
table(["", "What we expect to be new", "What we do not claim"], [
    ["<b>Main</b>", "Past-only NDVI bands that are calibrated and tested <b>for hidden sudden changes</b>.", "Conformal bands for NDVI filling [5], or label-conditional conformal prediction itself [8]."],
    ["<b>Second</b>", "The price of past-only measured for both the estimate and its band, by gap length, and how much radar wins back.", "Being first to compare past-only with two-sided filling [1]."],
    ["<b>Third</b>", "How far the bands fail in an unseen region, and how few local fields repair them.", "A guarantee for every mix of gap, stage, crop and region."],
    ["<b>Fourth</b> (to be agreed)", "<b>XAI:</b> reasons for wide bands under clouds, <b>checked against the truth</b>.", "Being first to use XAI, or to explain conformal bands [7]."]],
    [0.16, 0.45, 0.39], "<b>Table 2.</b> Our contribution, stated carefully.")
p("On 15 December we searched for work that already makes the main claim (one Consensus search and one web search) and found none. That is encouraging, but it is not proof.")

h1("6. First evidence")
p("We hid clear images on purpose, copying the gap lengths of real cloudy days, and compared the answers with the hidden truth. The test used <b>71,715 cases</b> that the models had not seen. A leak test confirmed that nothing from the future was used.")
figure("results", "<b>Figure 3.</b> (a) One shared band fails on hidden changes; the event-aware band holds. (b) Radar helps most in long gaps.")
table(["Question", "Result"], [
    ["Does the new band hold?", "Yes: 90% for drops, 90% for rises and 90% for no big change. The ordinary band gave 24%, 51% and 93%."],
    ["What does that cost?", "Average width grows from 0.26 to 0.31 NDVI. About half of the bands (49%) have separate pieces. Shown as one range, the width is 0.40."],
    ["Does radar help?", "In gaps over 40 days it cuts the error by 19%. In the first 10 days it makes almost no difference."],
    ["What is the price of past-only?", "0.013 NDVI on average, and 0.029 in gaps over 40 days."],
    ["Does refusing help?", "Yes: refusing the widest 20% of bands cuts the error by 19%."],
    ["Does it work in a new region?", "<b>Not yet.</b> An ordinary band drops from about 90% to 82–87%. The event-aware band has not been tested there."]],
    [0.29, 0.71], "<b>Table 3.</b> Main pilot results.")
doc.append(Paragraph("These are pilot numbers from the validation data. They guided the design and are not final results. The final test data has not been touched.", SMALL))

h1("7. Explainable AI (XAI)")
p("Our method gives a number, a band, and sometimes \"I don't know\". People will ask <b>why</b>. With XAI the app could say: \"Probably bare soil. The last clear image was green, but the radar signal has changed a lot since.\"")
h2("How it works")
p("Think of five friends solving a puzzle. To see what each one adds, we let every possible team try and then share the credit fairly. These fair shares are called <b>Shapley values</b>. Our five friends are five groups of clues: "
  "past clear images, days since the last one, time of year, radar, and rain. That makes 32 teams, and each team is its own trained model. We explain groups because single inputs overlap, and explaining overlapping inputs one by one can mislead [9, 10].")
p("The same approach answers three questions: why this estimate, why is the band this wide, and why do we suspect a hidden change?")
h2("What the first test shows")
figure("reasons", "<b>Figure 4.</b> (a) When a drop is hidden, past clear images make the estimate worse and radar makes it better. (b) When radar moved the estimate by more than 0.20, it was the right way 92% of the time. Such large moves are rare (0.8% of cases).")
table(["Finding", "Evidence", "What it means"], [
    ["The last clear image misleads when a drop is hidden", "It made the error larger by 0.08. Radar made it smaller by 0.03.", "This helps explain why ordinary bands fail on hidden changes."],
    ["Large radar reasons can be trusted, small ones cannot", "Right direction 92% of the time for moves over 0.20, but only 54% for moves under 0.02.", "The app should name radar only when its effect is large."],
    ["Bands are mostly wide because past images say little", "Main reason for 74% of the widest bands. Radar was the main reason for 20%.", "\"I don't know\" can come with a reason."],
    ["The reasons are stable", "Models trained on different fields gave the same main reason in 86% of cases (53% by chance).", "The reasons are not random."]],
    [0.31, 0.39, 0.30], "<b>Table 4.</b> First XAI results, on the same 71,715 cases.")
h2("What is still missing")
bullets("<b>The event-aware band is not explained yet.</b> These results use the ordinary band.",
        "<b>Reasons for wide bands are not checked yet.</b> So far we have checked only the radar reasons for the estimate against the truth.",
        "<b>A reason is not a cause.</b> It says what the model used, not what happened in the field.",
        "<b>Radar's share looks bigger than its extra value,</b> because past images carry some of the same information. Removing radar raises the average error by only 0.005.")
p("XAI is already common in remote sensing [14], so using it is not our novelty. The possible novelty is explaining <b>why an NDVI band is wide under clouds</b>, and checking that reason.")

doc.append(CondPageBreak(7 * cm))  # keep the heading with its table
h1("8. Research questions")
table(["", "Question", "How we test it", "Priority"], [
    ["RQ1", "Does the 90% band hold when the cloud hides a sudden change?", "Event-aware bands against one shared band, quantile-based bands (CQR [11]), grouped bands, and bands made for missing data (CP-MDA [12])", "Must"],
    ["RQ2", "What does past-only cost, and how much does radar win back?", "The same model past-only and two-sided, with and without radar, by gap length", "Must"],
    ["RQ3", "Does it hold in a region the model has never seen?", "Leave one of four regions out, then add a few local fields", "Must"],
    ["RQ4", "When should it refuse?", "Error against the share of cases refused", "Should"],
    ["RQ5", "Does a neural sequence model beat decision trees?", "One past-only recurrent model against the pilot's trees", "Should"],
    ["RQ6", "XAI: can it say why, and can the reason be trusted?", "Group Shapley values, checked against the truth (to be agreed)", "Should"]],
    [0.08, 0.35, 0.45, 0.12], "<b>Table 5.</b> Research questions.")

h1("9. Data and evaluation")
bullets("<b>Dataset:</b> PASTIS-R [13]. It has 2,433 image patches in four regions of France, September 2018 to October 2019, with Sentinel-2 images and Sentinel-1 radar. After cleaning we use 84,348 fields. Daily rain comes from ERA5.",
        "<b>Data split:</b> folds 1–3 for training, 4 for tuning and calibration, 5 for the final test. The test fold is used once, and the folds are then rotated.",
        "<b>Methods to beat:</b> carry the last value forward, a typical crop curve, radar of the day only, a past-only model without radar, and a two-sided model as the upper limit.",
        "<b>Measures:</b> average error, how often the band holds, band width, and the Winkler score, which combines the last two. Each is reported by gap length, stage, crop, region and hidden change.",
        "<b>Fairness:</b> error ranges come from resampling whole patches, because fields in one patch are alike.")

h1("10. Plan")
table(["When", "What"], [
    ["By 20 December 2026", "Read You et al. [5] in full. Check the code and plan published by Bui and Le [6]."],
    ["By 28 December", "Check that the \"sudden changes\" are real and not missed clouds."],
    ["By 4 January 2027", "Test event-aware bands in an unseen region. Add CP-MDA."],
    ["About 6 January", "Review these checks with the supervisors, and agree on the XAI part. Continue, or use the fallback below."],
    ["January to mid-April", "Full experiments for RQ1 to RQ6. For XAI: explain the event-aware band and check its reasons. Then write the paper."],
    ["Mid-April to May", "Build the Module 1 view in the SARFill app: estimate, band, reason and \"I don't know\"."]],
    [0.25, 0.75], "<b>Table 6.</b> Timeline.")
p("<b>Fallback.</b> If someone has already made the main claim, or the new bands fail in unseen regions, the paper will focus on RQ2 and RQ3: the price of working live, and bands in new regions.")

h1("11. Risks and limits")
table(["Risk", "What we will do"], [
    ["Very close work appears. Two studies from late 2026 are already near.", "Keep the claim narrow, read both in full, and compare with their approach where we can."],
    ["Some \"sudden changes\" are clouds that the cloud mask missed.", "Check whether the next clear image confirms the change. This is used for scoring only."],
    ["The truth is known only on clear days.", "Reweight the results to match cloudy days. The pilot gave 89% coverage this way."],
    ["Bands in two pieces may confuse users.", "Show two clear outcomes in the app, or use an 80% target for changes."],
    ["One season and one country.", "State it as a limit. Testing across four regions covers only part of it."]],
    [0.42, 0.58], "<b>Table 7.</b> Main risks.")

h1("12. What we will deliver")
bullets("A research paper on past-only NDVI filling with bands that hold under hidden change.", "Open code and a repeatable test for hidden changes on PASTIS-R.",
        "Filled NDVI values with bands and XAI reasons, for Modules 2 and 3 of SARFill.", "A map view in the app that shows the estimate, how sure it is, and why.")

refs = ["G. Scarpa et al., \"A CNN-based fusion method for feature extraction from Sentinel data,\" <i>Remote Sensing</i>, 2018. doi:10.3390/rs10020236",
        "A. Garioud et al., \"Recurrent-based regression of Sentinel time series for continuous vegetation monitoring,\" <i>Remote Sensing of Environment</i>, 2021. doi:10.1016/j.rse.2021.112419",
        "D. Chen et al., \"Crop NDVI time series construction by fusing Sentinel-1, Sentinel-2, and environmental data with an ensemble-based framework,\" <i>Computers and Electronics in Agriculture</i>, 2023. doi:10.1016/j.compag.2023.108388",
        "F. Fallah et al., \"Asynchronous remote sensing time-series fusion for cloud removal and anytime reconstruction\" (AGFlow), preprint, 2026. arXiv:2605.27726",
        "You Chenyu et al., \"Spatiotemporal patch transformer with differentiable soft feature gating for NDVI cloud-gap filling,\" <i>Geocarto International</i>, 2026. doi:10.1080/10106049.2026.2769677",
        "Bui Cao Vu and Le Thien-Nhat-Quang, \"Do uncertainty intervals for gap-filled Sentinel-2 survive the clouds?\", under review, 2026. Code: doi:10.5281/zenodo.24677517. Data: doi:10.5281/zenodo.24679265",
        "M. Il Idrissi et al., \"Unveil sources of uncertainty: feature contribution to conformal prediction intervals,\" preprint, 2025. arXiv:2505.13118",
        "V. Vovk, \"Conditional validity of inductive conformal predictors,\" <i>Machine Learning</i>, 2013. doi:10.1007/s10994-013-5355-6",
        "M. Jullum et al., \"groupShapley: efficient prediction explanation with Shapley values for feature groups,\" preprint, 2021. arXiv:2106.12228",
        "K. Aas et al., \"Explaining individual predictions when features are dependent: more accurate approximations to Shapley values,\" <i>Artificial Intelligence</i>, 2021. doi:10.1016/j.artint.2021.103502",
        "Y. Romano et al., \"Conformalized quantile regression,\" 2019. arXiv:1905.03222",
        "M. Zaffran et al., \"Conformal prediction with missing values,\" 2023. arXiv:2306.02732",
        "V. Sainte Fare Garnot et al., \"Multi-modal temporal attention models for crop mapping from satellite time series,\" <i>ISPRS Journal of Photogrammetry and Remote Sensing</i>, 2022. doi:10.1016/j.isprsjprs.2022.03.012",
        "A. Höhl et al., \"Opening the black box: a systematic review on explainable artificial intelligence in remote sensing,\" <i>IEEE Geoscience and Remote Sensing Magazine</i>, 2024. doi:10.1109/mgrs.2024.3467001"]
references(refs)

build("SARFill_Module1_Proposal.pdf", "Module 1", "15 December 2026", "Past-only NDVI filling with bands that hold under hidden change")
