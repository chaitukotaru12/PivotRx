# Intranasal carbetocin (ACP-101) in Prader-Willi syndrome hyperphagia: why it failed and what might have worked

> **How this sample was made.** This report follows the agent's format and evidence rules, but it was
> written by Claude by hand on 16 Dec 2026, not by a live run of the agent. The build environment
> could not reach the ClinicalTrials.gov, PubMed or Europe PMC APIs, and had no Claude API key. Every
> fact below comes from pages read on 16 Dec 2026 through web search and web fetch: PubMed abstract
> pages, the sponsor's press release, a trial-registry mirror and news coverage. Run the agent
> yourself (see README) to get a fully automated report.

**Bottom line.** Acadia's 12-week phase 3 COMPASS PWS trial (NCT06173531, n=175) found no
difference between carbetocin 3.2 mg three times daily and placebo on hyperphagia: the treatment
difference was 0.3 points on the HQ-CT, 95% CI −1.8 to 2.4, P=0.79, and nothing separated on any
secondary endpoint. The most likely explanation is that the signal the program was built on was
weak to begin with. The 3.2 mg dose was chosen from a nominal, non-primary result in an earlier
phase 3 (CARE-PWS) that stopped early and whose prespecified primary comparison (9.6 mg) failed,
and the FDA had already judged that evidence insufficient. A large placebo response on a
caregiver-rated scale probably made a small effect harder to see, but it cannot explain a near-zero
difference with a tight confidence interval. The main lesson is to treat a nominal, secondary-dose
signal as a hypothesis, and test it in a dose-ranging or enrichment design before a confirmatory trial.

## 1. Program snapshot

| Item | Detail |
|---|---|
| Drug | Carbetocin nasal spray (ACP-101, earlier LV-101), an oxytocin analogue [Source: PMID: 42486751] |
| History | Ferring developed it; Levo Therapeutics licensed it in 2016; Acadia acquired Levo in 2022 [Source: BioPharma Dive, 24 Sep 2025] |
| Indication | Hyperphagia in Prader-Willi syndrome (PWS) |
| Phase 2 | NCT01968187: n=37, ages 10–18, 14 days, three times daily; HPWSQ-R total −15.6 vs −8.9 with placebo, P=0.029 [Source: PMID: 29925684] |
| Phase 3 #1 | CARE-PWS, NCT03649477: n=130, ages 7–18, 8 weeks placebo-controlled; 9.6 mg and 3.2 mg three times daily vs placebo; primary endpoints (HQ-CT, CY-BOCS) for 9.6 mg not met; 3.2 mg nominally better on HQ-CT, PADQ and CGI-C; enrollment stopped early because of COVID-19 [Source: PMID: 36633570] |
| Regulatory | FDA complete response letter (reported 18 Jan 2022): safe and well tolerated, but efficacy of 3.2 mg "insufficient for approval"; FDA recommended another study to confirm 3.2 mg [Source: Healio, 18 Jan 2022]. The advisory committee had voted 12–1 against [Source: BioWorld, 18 Jan 2022] |
| Phase 3 #2 | COMPASS PWS, NCT06173531: 12 weeks, randomized 1:1, double-blind, global; n=175 (85 carbetocin 3.2 mg three times daily, 90 placebo); ages 5–30 [Source: PMID: 42486751; Acadia press release, 24 Sep 2025] |
| Primary endpoint | Change from baseline to week 12 in HQ-CT |
| Result | Not met. LS mean change −4.8 (SE 0.8) carbetocin vs −5.1 (SE 0.8) placebo; difference 0.3 (95% CI −1.8 to 2.4), P=0.79 [Source: PMID: 42486751] |
| Readout | 24 Sep 2025; Acadia stopped all work on intranasal carbetocin [Source: Acadia press release] |
| Open-label extension | NCT06420297 (3.2 mg three times daily, for COMPASS completers) [Source: UCI trial listing] |

## 2. What failed: the data

- **Primary endpoint:** no effect. The point estimate slightly favoured placebo, and the 95% CI rules
  out a benefit larger than about 1.8 HQ-CT points [Source: PMID: 42486751; CI reading is Inference].
- **Placebo response:** placebo improved by 5.1 points on HQ-CT over 12 weeks [Source: PMID: 42486751].
- **Secondary and exploratory endpoints:** no separation on CGI-S for PWS, CGI-S for hyperphagia,
  CGI-C, the HQ-CT responder rate (improvement of 8 points or more), or the PADQ anxiousness and
  distress scale [Source: PMID: 42486751].
- **Safety:** not the cause. The commonest adverse events on carbetocin were headache (7.2%) and
  fever (6.0%), and the sponsor described the profile as consistent with earlier trials
  [Source: PMID: 42486751; Acadia press release].
- **Subgroups:** the abstract reports none, and the sponsor gave no explanation for the result
  [Source: PMID: 42486751; Acadia press release].

## 3. Why it failed: evidence by hypothesis

**H1. The drug has little or no effect on hyperphagia; the earlier signal was a false positive.**
Verdict: **likely.**
- For: In CARE-PWS the prespecified primary comparison (9.6 mg vs placebo) failed. The 3.2 mg
  benefit was nominal, and it came from a trial that stopped early [Source: PMID: 36633570].
  Regulators found this insufficient: the FDA asked for confirmation, and its advisory committee
  voted 12–1 against [Source: Healio; BioWorld]. A lower dose working better than a three-times-higher
  dose, with no dose response, is a typical sign of chance findings [Inference]. When the 3.2 mg
  hypothesis was tested head-on in a larger, longer trial, the effect was essentially zero [Source: PMID: 42486751].
- For: Evidence for the oxytocin class in PWS is mixed. An 18-week crossover trial of intranasal
  oxytocin in 30 people aged 12–30 found little effect, and more temper outbursts at the higher dose
  (P=0.023) [Source: PMID: 24980612]. Other small oxytocin trials have titles that report favourable
  effects (PMID: 21702900, PMID: 27486141); their abstracts were not read for this report.
- Against: The 14-day phase 2 trial was positive on its primary endpoint (P=0.029) [Source: PMID: 29925684],
  but it was small (n=37), short, and used a different scale.

**H2. A real but small effect was hidden by placebo response on a caregiver-rated scale.**
Verdict: **possible contributor, not sufficient.**
- For: Placebo improved by 5.1 HQ-CT points [Source: PMID: 42486751]. HQ-CT is completed by
  caregivers, who knew their family member was in a trial [Inference].
- Against: The difference was +0.3, with a CI that excludes the benefit a positive program needs.
  Placebo response shrinks a treatment difference; it does not usually remove it entirely [Inference].
  For contrast, in a 16-week randomized withdrawal study of diazoxide choline (DCCR) on the same
  HQ-CT scale, the drug separated from placebo (+2.6 vs +7.6 points, P=.0022) [Source: PMID: 41482637].

**H3. The population or duration changed between trials.**
Verdict: **possible, cannot be tested from published data.**
- COMPASS enrolled ages 5–30; CARE-PWS enrolled ages 7–18 [Source: PMID: 42486751; PMID: 36633570].
  If any benefit was age-dependent, widening the age range would dilute it [Inference]. The trial
  also ran 12 weeks against CARE-PWS's 8; loss of response over time (tolerance at the oxytocin
  receptor) is a plausible mechanism, but nothing retrieved tests it [Inference].

**H4. Dose or delivery was wrong (too low, or too variable intranasally, especially in young children).**
Verdict: **possible.** COMPASS tested only 3.2 mg [Source: PMID: 42486751]. No pharmacodynamic or
target-engagement marker was reported in the abstracts retrieved, so it is unknown whether the drug
reached its target consistently [Inference].

## 4. What the field shows

- **The approved comparator used a different evidence strategy.** DCCR (Vykat XR) was approved by
  the FDA in March 2025 as the first treatment for PWS hyperphagia [Source: BioPharma Dive]. Its
  randomized withdrawal study enrolled people already on DCCR (77 randomized) and showed that
  stopping the drug made hyperphagia worse than staying on it; the arms separated after week 4 and
  the difference reached significance at week 12 [Source: PMID: 41482637].
- **Oxytocin-pathway drugs keep producing inconsistent results** across small trials [Source: PMID: 24980612;
  titles of PMID: 21702900, PMID: 27486141].

## 5. Recommendations: what could have improved the odds

1. **Confirm the dose before confirming the drug.** [Inference, built on PMID: 36633570 and the FDA
   letter] The phase 3 program rested on a nominal result for a dose that was not the primary
   comparison. A dose-ranging phase 2b (for example 3.2 mg, an intermediate dose and 9.6 mg against
   placebo), or an adaptive phase 2/3 that drops arms at an interim analysis, would have tested
   whether the 3.2 mg signal was real for a fraction of the cost of a 175-patient global phase 3.
   *Confidence: high.*
2. **Set a quantitative go/no-go gate.** [Inference] Before phase 3, estimate the probability of
   success from the CARE-PWS data with the multiplicity and early stop accounted for (a Bayesian or
   "shrunken" effect estimate). A nominal P-value from a non-primary comparison usually shrinks a
   lot when this is done. *Confidence: high.*
3. **Consider an enrichment or randomized withdrawal design.** [Inference, built on PMID: 41482637]
   The CARE-PWS long-term extension already had patients on carbetocin. Randomizing apparent
   responders to stay on drug or switch to placebo would have tested whether any benefit was real,
   with fewer patients. The FDA's acceptance of this design for a given program has to be agreed
   in advance. *Confidence: medium.*
4. **Reduce and monitor placebo response operationally.** [Inference, built on PMID: 42486751]
   Standardized caregiver training on HQ-CT, central surveillance of rating patterns by site and
   country, and limits on site-level enrollment. For a global caregiver-reported endpoint, CRO and
   site selection matter. Add an objective or clinician-observed food-behaviour measure as a key
   secondary. *Confidence: medium.*
5. **Keep the population close to where the signal came from.** [Inference, built on PMID: 36633570
   and PMID: 42486751] Either keep ages 7–18 or stratify by age with a prespecified analysis,
   rather than extending to ages 5–30 in the confirmatory trial. *Confidence: medium.*
6. **Show target engagement for the nasal spray in children.** [Inference] A pharmacokinetic or
   pharmacodynamic bridge across ages and devices would separate "the drug doesn't work" from "the
   drug didn't get there". *Confidence: low to medium; no retrieved data on this.*

## 6. Open questions and what to check next

- Full COMPASS results: subgroups by age, region, baseline HQ-CT and site-level placebo response
  (the full paper, PMID: 42486751, may report these).
- CARE-PWS effect sizes for 3.2 mg (numbers were not in the abstract text retrieved).
- FDA advisory committee briefing documents (Nov 2021) for the agency's own analysis.
- Whether COMPASS allowed or excluded patients taking DCCR after its March 2025 approval.

## 7. Sources

**Trials**
- NCT06173531, COMPASS PWS (identifier taken from PMID: 42486751; registry record not opened in this run)
- NCT03649477, CARE-PWS (identifier from PMID: 36633570)
- NCT01968187, phase 2 (identifier from PMID: 29925684)
- NCT06420297, open-label extension (https://clinicaltrials.icts.uci.edu/trial/NCT06420297)

**Peer-reviewed papers**
- Roof E, Strong TV, Stafford DEJ, et al. Carbetocin nasal spray for the treatment of hyperphagia in Prader-Willi syndrome: results from the randomized, placebo-controlled, phase 3 COMPASS PWS study. *Clin Ther.* 2026 (online 22 Jul). doi:10.1016/j.clinthera.2026.06.019. PMID: 42486751
- Intranasal carbetocin reduces hyperphagia, anxiousness, and distress in Prader-Willi syndrome: CARE-PWS phase 3 trial. *J Clin Endocrinol Metab.* 2023;108(7):1696-1708. doi:10.1210/clinem/dgad015. PMID: 36633570
- Intranasal carbetocin reduces hyperphagia in individuals with Prader-Willi syndrome. PMID: 29925684
- Miller JL, Bridges N, Felner EI, et al. Diazoxide choline extended-release tablets in Prader-Willi syndrome: a randomized, double-blind, withdrawal period study. *J Clin Endocrinol Metab.* 2026;111(6):e1554-e1561. doi:10.1210/clinem/dgaf661. PMID: 41482637
- A double-blind randomized controlled trial of oxytocin nasal spray in Prader Willi syndrome. 2014. PMID: 24980612
- Oxytocin may be useful to increase trust in others and decrease disruptive behaviours in patients with Prader-Willi syndrome: a randomised placebo-controlled trial in 24 patients. PMID: 21702900 (title only)
- Promising effects of oxytocin on social and food-related behaviour in young children with Prader-Willi syndrome: a randomized, double-blind, controlled crossover trial. PMID: 27486141 (title only)

**Regulatory and company statements, news (not peer reviewed)**
- Acadia Pharmaceuticals press release, 24 Sep 2025: https://acadia.com/en-us/media/news-releases/acadia-pharmaceuticals-announces-phase-3-compass-pws-trial
- BioPharma Dive, 24 Sep 2025: https://www.biopharmadive.com/news/acadia-prader-willi-carbetocin-study-failure-discontinue-levo/760964/
- Healio, 18 Jan 2022 (FDA complete response letter): https://www.healio.com/news/endocrinology/20220118/fda-rejects-new-drug-application-for-internasal-carbetocin-to-treat-praderwilli-syndrome
- BioWorld, 18 Jan 2022 (advisory committee vote): https://www.bioworld.com/articles/515217-levo-hit-with-expected-crl-for-pws-drug-after-negative-adcom
- FPWR, Sep 2025: https://www.fpwr.org/blog/phase-3-compass-pws-trial-of-intranasal-carbetocin-does-not-meet-primary-endpoint

---
_Sample report, written by hand by Claude following the agent's rules (see note at top). AI-generated analysis: check key facts against the cited sources before relying on them._
