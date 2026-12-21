"""Builds the 15 December DRAFT, docs/proposals/SARFill_Module3_Proposal_draft_15Dec.pdf (run make_figures_module3.py first).

The approved version is docs/proposals/SARFill_Module3_Proposal.pdf (revised 19 Dec 2026); its source is not in this repo.
"""

from proposal_lib import SMALL, Paragraph, box, build, bullets, doc, figure, h1, h2, p, references, table, title

title("RESEARCH PROPOSAL  |  SARFILL MODULE 3: LIVE SOWING DETECTION",
      "How much of the region is sown today? Live sowing progress from past radar passes only",
      [["Module owner", "Gunathunga G.A.J.H. (224062T)"], ["Team Outliers", "Gurusinghe W.A.L.M. (224066J, lead), Gunawardana T.U.D. (224063X)"],
       ["Supervisors", "Dr. M. F. M. Firdhous, Mrs. K. A. Dilini T. Kulawansa"], ["Programme", "BSc (Hons) in Information Technology, Faculty of IT, University of Moratuwa"],
       ["Date and status", "15 December 2026. Proposed new approach, for the module owner and the supervisors to accept or change. Not approved yet."]])

h1("1. Summary")
p("Knowing how much of a region has been sown helps to plan for the harvest early. Surveys give this number, but they need people in the fields every week. "
  "Satellites could help, but clouds often hide the fields during the sowing season. Radar passes through clouds.")
p("We first planned to flag the sowing day of each single field. Our first tests show that this is weak with our data. The same radar data looks more useful for a <b>whole region</b>.")
box("<b>We propose</b> to estimate, at every radar pass and from <b>past data only</b>, how much of a region has been sown, and to test it in a region the model has never seen. Single fields get a second, more careful answer: sown, not sown, or \"not sure yet\". "
    "To check the result against real surveys, we will request the French <b>Céré'Obs</b> data (section 7).")

h1("2. The problem")
p("Think of a teacher taking attendance through a foggy window. It is hard to say exactly when each child walked in. It is much easier to say \"about 60% of the class is here\". Radar and sowing are similar. Three things make the task hard:")
bullets("<b>Rain looks like sowing.</b> Sowing disturbs the soil and changes the radar signal. Rain makes the soil wet and changes it too.",
        "<b>The answer is needed today.</b> Many methods look at the full season afterwards. We may use only what was known on the day.",
        "<b>Our dataset has no sowing dates.</b> PASTIS-R gives the crop of each field, but not when it was sown. This is why we need extra data.")

h1("3. Related work and the research gap")
table(["Study", "What it does", "What we found it leaves open"], [
    ["Shang et al., 2020 [1]", "Radar coherence finds seeding dates in Canada. Correct for 85% of 67 fields.", "Looks at radar over the whole year. Needs coherence, which PASTIS-R does not have."],
    ["Chen et al., 2025 [2]", "Radar coherence, corn, error of 5.6 to 6.7 days. Agrees well with local progress reports.", "Closest radar study. Its abstract does not mention live use or a test in an unseen region."],
    ["Xu and Zhu, 2026 [3]", "Chooses the best radar signal for each place. Sowing error of 7.6 days.", "Uses the growing season to find the dates."],
    ["Ygorra et al., 2026 [4]", "Near-real-time change detection with radar in south-west France.", "The number of changes did not separate months with soil work from months without."],
    ["Gao et al., 2020 and 2021 [5, 6]", "Finds crop emergence during the season from optical images, also at state level.", "Must wait for green leaves and clear skies."],
    ["Shao et al., 2026 [7] (preprint)", "Planting dates during the season, from optical green-up and temperature.", "Must also wait for green-up."]],
    [0.24, 0.41, 0.35], "<b>Table 1.</b> The closest work we found.", split=True)
p("From this we see four gaps:")
bullets("<b>Gap 1 (main): live regional progress from radar.</b> We found no study that estimates the share of a region sown from past radar passes only, and tests it in a region the model has never seen.",
        "<b>Gap 2: before the leaves.</b> The in-season methods that give planting or emergence dates [5, 6, 7] use optical images, so they wait for green leaves and clear skies. The live radar method [4] did not separate soil work clearly.",
        "<b>Gap 3: rain in live use.</b> A rain jump can be recognised later, when more passes are available. A live method must decide now.",
        "<b>Gap 4: honest answers.</b> None of these abstracts mentions an error range for the share sown, or a \"not sure yet\" answer.")
doc.append(Paragraph("<b>How sure are we?</b> On 15 December we ran two Consensus searches and one web search on live sowing progress, and read abstracts only. Chen et al. [2] must be read in full before we publish any claim of novelty.", SMALL))

h1("4. The new idea")
table(["", "Earlier plan", "New approach", "Why"], [
    ["<b>Main result</b>", "A flag for each field", "The share of a region that is sown", "Radar is weak for one field and better for many"],
    ["<b>Main signal</b>", "VV, with rainy passes ignored", "The ratio of VV to VH", "Rain raises both, so the ratio cancels most of it"],
    ["<b>Field answer</b>", "Sown or not sown", "Sown, not sown, or \"not sure yet\"", "A weak signal should not give a confident answer"],
    ["<b>Corn dates</b>", "Green-up used only as a deadline", "Estimated by counting heat back from green-up", "Gives a likely sowing date to learn from"]],
    [0.15, 0.25, 0.29, 0.31], "<b>Table 2.</b> What changes. VV and VH are the two signals that Sentinel-1 records.")
figure("m3_method", "<b>Figure 1.</b> The method. The dashed step depends on the data we are requesting.")
bullets("<b>Simple rule (baseline):</b> the VV/VH ratio rises and stays up for two passes, in a field that looked bare.",
        "<b>Learned model:</b> gives the chance that each field has been sown by today. It is never told the crop.",
        "<b>Regional answer:</b> combines these chances into a share of fields and of area, with an error range.",
        "<b>Leak test:</b> we scramble all data after today. If any answer changes, the method is cheating.")

h1("5. Novelty")
table(["", "What we expect to be new", "What we do not claim"], [
    ["<b>Main</b>", "<b>Live regional sowing progress from past radar passes only,</b> tested in unseen regions.", "Being first to detect sowing with radar [1, 2, 3], or to compare it with progress reports [2]."],
    ["<b>Second</b>", "The cost of working live: past passes only against the full season, for the same model.", "Being first to monitor crops during the season [4, 5, 6, 7]."],
    ["<b>Third</b>", "How rain affects live sowing flags for VV, VH and their ratio, pass by pass.", "The VV/VH ratio itself [3]."],
    ["<b>Fourth</b>", "\"Not sure yet\" for fields, and error ranges for regions.", "The idea of refusing to answer, already used for grass mowing [8]."]],
    [0.13, 0.46, 0.41], "<b>Table 3.</b> Our contribution, stated carefully.")

h1("6. First evidence")
p("We tested the idea on spring 2019, which is mostly corn. PASTIS-R has no sowing dates, so we used a <b>stand-in</b>: 40 days before the field turned green. We repeated the test with 30 and 50 days.")
figure("m3_evidence", "<b>Figure 2.</b> (a) After more than 10 mm of rain, VV jumps in 29% of passes and the ratio in 8%. (b) Each region was tested by a model trained only on the other three. Shorter bars are better.")
table(["Question", "Result"], [
    ["Can radar track a new region?", "<b>Yes, on average.</b> Error of 3.3 points, against 5.1 for the calendar alone. Radar was better in three regions and worse in Saone and Ain."],
    ["Is radar better than past clear images?", "<b>Not clearly.</b> Most of the win comes from the Lower Rhone. Without it, the difference is too small to be sure."],
    ["Which simple rule is best?", "The ratio. Its flags follow the true order best (0.52, where 1 is perfect). The old VV rule scored 0.15."],
    ["Can we date one field?", "<b>Not well.</b> The ratio rule finds only 32% of corn fields before they turn green, when about 9% of fields that are never sown are flagged by mistake."],
    ["Does it depend on the stand-in?", "Radar also beat the calendar with corn dates estimated from heat, for all three heat values we tried."]],
    [0.31, 0.69], "<b>Table 4.</b> Main pilot results.")
doc.append(Paragraph("These are pilot numbers from the validation data, not final results. Part of the regional skill comes from telling spring crops apart from meadows and winter crops, not from seeing the sowing day. The final test data has not been touched.", SMALL))

h1("7. The data we are requesting: Céré'Obs")
p("<b>Céré'Obs</b> is the crop survey of <b>FranceAgriMer</b>, the French public agency for farm products. Field technicians report every week how far the crops are, from sowing to harvest, for each region and for France [9]. It is the kind of number we want to estimate, measured by people on the ground.")
h2("Why we need it")
p("Today our corn sowing dates are only estimates. We count heat backwards from the day the field turned green, but nobody has measured how much heat corn needed to reach that point. Figure 3 shows the problem: three possible values give three very different answers.")
figure("m3_why_data", "<b>Figure 3.</b> Estimated share of corn fields sown in spring 2019 (6,324 fields), for three heat values. The middle value matches the national Céré'Obs figure for mid-April [10], but one national number is not proof. Weekly regional numbers would be a much stronger check.")
table(["", "Details"], [
    ["<b>What we ask for</b>", "Weekly share of area sown and emerged, for each region"],
    ["<b>Autumn 2018</b>", "Soft wheat, winter barley and durum wheat, weeks 36 to 50"],
    ["<b>Spring 2019</b>", "Grain maize (corn), weeks 14 to 24"],
    ["<b>How we will use it</b>", "(1) Check our live regional curve. (2) Choose the heat value for corn. (3) Make the autumn test possible, because clouds leave too few clear images then. We will not choose and test on the same region."],
    ["<b>Licence</b>", "The maize history is listed as open data (Licence Ouverte 2.0) [9]. We will cite FranceAgriMer, Céré'Obs."],
    ["<b>Why we must ask</b>", "The files are on FranceAgriMer's website, which blocks our connection from Sri Lanka. We have not confirmed that wheat and barley files exist, so the email asks for them too."],
    ["<b>Status</b>", "The request email is written in French and English. It is <b>not sent yet</b>. We plan to send it by 20 December from a university address, with both supervisors in copy."]],
    [0.22, 0.78], "<b>Table 5.</b> The data request.", split=True)
p("<b>Limits of this data.</b> It gives regions, not single fields. Its regions are larger than our image tiles, and it counts area while our pilot counted fields. We will compare the shape and timing of the curves, not only the exact numbers.")
h2("If it does not arrive")
p("The project does not stop. Spring corn can stand on its own, and autumn becomes a limit that we state. We also have other sources:")
table(["Data", "What it gives", "Status"], [
    ["PASTIS-R [11]", "Fields, crops, radar and optical images, four regions of France", "Ready"],
    ["ERA5 daily rain and temperature", "Rain to explain radar jumps, heat to estimate corn sowing", "Ready"],
    ["<b>Céré'Obs</b> (FranceAgriMer) [9]", "Weekly regional sowing progress", "<b>To be requested</b>"],
    ["DWD crop records (Germany) [12]", "Dates seen by observers, from sowing to harvest on the same field, including maize. Could check the heat value.", "Open data, backup, not downloaded yet"],
    ["SICKLE (India) [13]", "Field data with sowing dates, to test another country", "Optional"]],
    [0.31, 0.45, 0.24], "<b>Table 6.</b> All data for Module 3.")

h1("8. Research questions")
table(["", "Question", "How we test it", "Priority"], [
    ["RQ1", "How well can we track the share sown in a region, live?", "Leave one region out. Compare with the calendar and past clear images, then with Céré'Obs if it arrives", "Must"],
    ["RQ2", "How early and how reliably can one field be flagged?", "Simple rules, CuSum, Bayesian change detection and the learned model: delay against false alarms", "Must"],
    ["RQ3", "What does working live cost?", "Same model with past passes only and with the full season", "Must"],
    ["RQ4", "Do clear images help, and do Module 1's filled values help more?", "Radar only, then add clear images, then add Module 1", "Should"],
    ["RQ5", "When should it say \"not sure yet\"?", "Error against the share of fields left undecided", "Should"]],
    [0.08, 0.34, 0.46, 0.12], "<b>Table 7.</b> Research questions.")
p("<b>Fair testing.</b> Folds 1 to 3 train the models, fold 4 is for tuning, and fold 5 is used once for the final test. Every result that uses estimated corn dates is shown for all three heat values.")

h1("9. Plan")
table(["When", "What"], [
    ["By 20 December 2026", "Module owner and supervisors decide on this proposal. Send the Céré'Obs request."],
    ["By 10 January 2027", "Read Chen et al. [2] in full. Look for real sowing dates in the DWD records. Add the Bayesian baseline."],
    ["January to mid-April", "Experiments for RQ1 to RQ5, then write the paper. Add the Céré'Obs comparison when the data arrives."],
    ["Mid-April to May", "Build the Module 3 view in the SARFill app: regional progress, field flags and \"not sure yet\"."]],
    [0.25, 0.75], "<b>Table 8.</b> Timeline.")
p("<b>Fallback.</b> If real sowing dates show that radar does not beat the calendar, the paper becomes \"what Sentinel-1 can and cannot say about sowing, live\", built on the rain and ratio results.")

h1("10. Risks and limits")
table(["Risk", "What we will do"], [
    ["Céré'Obs never arrives.", "Use spring corn alone, and check the heat value with DWD records if they allow it."],
    ["Our sowing dates are estimates.", "Always show all three heat values. Never quote \"days of error\" for one field until real dates confirm it."],
    ["The signal may be ploughing, not sowing.", "Say \"prepared or sown\" unless real dates prove otherwise."],
    ["The regional win may be crop recognition, not sowing.", "Also report spring crops alone. There, radar is only a little better than guessing in a new region (60%, where 50% is guessing)."],
    ["PASTIS-R has no radar coherence, which strong detectors use.", "State it as the main limit of the data."],
    ["Four regions and one season.", "State it as a limit."]],
    [0.42, 0.58], "<b>Table 9.</b> Main risks.")

h1("11. What we will deliver")
bullets("A research paper on live regional sowing progress from past radar passes.", "Open code, with a leak test that anyone can repeat.", "A weekly table of the share sown in each region, and a table of field flags.",
        "A map view in the SARFill app.")

references([
    "J. Shang et al., \"Detection of crop seeding and harvest through analysis of time-series Sentinel-1 interferometric SAR data,\" <i>Remote Sensing</i>, 2020. doi:10.3390/rs12101551",
    "X. Chen et al., \"Field-scale detection of crop seeding date using Sentinel-1 coherence time series,\" <i>IEEE Journal of Selected Topics in Applied Earth Observations and Remote Sensing</i>, 2025. doi:10.1109/jstars.2025.3600324",
    "S. Xu and X. Zhu, \"A new adaptive approach for detecting crop sowing and harvesting dates from Sentinel-1 time series,\" <i>Remote Sensing of Environment</i>, 2026. doi:10.1016/j.rse.2026.115649",
    "B. Ygorra et al., \"Exploring the capabilities of CuSum-near-real-time analysis using Sentinel-1 data for field monitoring,\" <i>Remote Sensing</i>, 2026. doi:10.3390/rs18040629",
    "F. Gao et al., \"A within-season approach for detecting early growth stages in corn and soybean using high temporal and spatial resolution imagery,\" <i>Remote Sensing of Environment</i>, 2020. doi:10.1016/j.rse.2020.111752",
    "F. Gao et al., \"Towards routine mapping of crop emergence within the season using the Harmonized Landsat and Sentinel-2 dataset,\" <i>Remote Sensing</i>, 2021. doi:10.3390/rs13245074",
    "B. Shao et al., \"In-season field-level crop planting-date mapping in the U.S. Corn Belt using HLS and PRISM data,\" SSRN preprint, 2026. doi:10.2139/ssrn.6253804",
    "V. Komisarenko et al., \"Exploiting time series of Sentinel-1 and Sentinel-2 to detect grassland mowing events using deep learning with reject region,\" <i>Scientific Reports</i>, 2022. doi:10.1038/s41598-022-04932-6",
    "FranceAgriMer, \"Historique de l'état des cultures Céré'Obs - maïs,\" data.gouv.fr, Licence Ouverte 2.0. www.data.gouv.fr/datasets/64930488d4141f679ae78d17",
    "Réussir, \"Cours stables à baissiers malgré des craintes pour la récolte,\" 2019. Reports Céré'Obs: 16% of maize sown in France, period 9 to 16 April. www.reussir.fr/lesmarches/cours-stables-baissiers-malgre-des-craintes-pour-la-recolte",
    "V. Sainte Fare Garnot et al., \"Multi-modal temporal attention models for crop mapping from satellite time series,\" <i>ISPRS Journal of Photogrammetry and Remote Sensing</i>, 2022. doi:10.1016/j.isprsjprs.2022.03.012",
    "Deutscher Wetterdienst, Climate Data Center, \"Phenological observations of crops from sowing to harvest (annual reporters).\" opendata.dwd.de",
    "D. Sani et al., \"SICKLE: a multi-sensor satellite imagery dataset annotated with multiple key cropping parameters,\" <i>IEEE/CVF Winter Conference on Applications of Computer Vision (WACV)</i>, 2024. doi:10.1109/wacv57701.2024.00589"])

build("SARFill_Module3_Proposal_draft_15Dec.pdf", "Module 3", "15 December 2026", "Live regional sowing progress from past Sentinel-1 passes only")
