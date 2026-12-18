"""Published phase-transition probabilities, used for the probability-of-success gate.

Every number here is transcribed from one peer-reviewed paper:

    Wong CH, Siah KW, Lo AW. Estimation of clinical trial success rates and related
    parameters. Biostatistics. 2019;20(2):273-286. PMID 29394327,
    doi:10.1093/biostatistics/kxx069

A corrigendum (PMID 30445524, doi:10.1093/biostatistics/kxy072) corrected the
Phase 2-to-3 columns of Tables 1 and 2 after a spreadsheet formatting error in the
original. The figures below are the corrected ones.

Nothing in this module is estimated, modelled or extrapolated. If a request needs a
rate that the paper does not report, the honest answer is that it is not reported.
"""

from __future__ import annotations

from dataclasses import dataclass

CITATION = ("Wong CH, Siah KW, Lo AW. Estimation of clinical trial success rates and "
            "related parameters. Biostatistics. 2019;20(2):273-286. PMID 29394327, "
            "doi:10.1093/biostatistics/kxx069 (corrigendum: PMID 30445524, "
            "doi:10.1093/biostatistics/kxy072)")

SOURCE_IDS = {"pmids": ["29394327", "30445524"],
              "dois": ["10.1093/biostatistics/kxx069", "10.1093/biostatistics/kxy072"]}

BASIS = ("Citeline/Informa Trialtrove and Pharmaprojects data, 1 January 2000 to "
         "31 October 2015: 406,038 trial entries over 21,143 compounds. Industry-sponsored "
         "development paths. Phases are drug development programmes (one drug in one "
         "indication), not individual trials.")

CAVEATS = [
    "These are historical base rates for a therapeutic group, not a prediction for one "
    "programme. They say nothing about a specific target, mechanism or trial design.",
    "The data end in October 2015, so they do not reflect anything that has changed in a "
    "therapeutic area since: new modalities, new endpoints or a changed regulatory path.",
    "The paper's path-by-path method computes the overall probability of success directly "
    "from development-path counts, so the phase columns do not multiply out to the overall "
    "figure exactly. That is the method, not a transcription error.",
    "Success here means a programme advanced to the next phase or reached approval. A "
    "programme can advance for commercial reasons and stop for them too.",
    "Standard errors are the paper's own. Groups with few paths (ophthalmology, "
    "genitourinary, and most non-oncology biomarker rows) carry wide uncertainty.",
]


@dataclass(frozen=True)
class PhaseRates:
    """One row of the paper's tables. Percentages, with the paper's standard errors."""
    group: str
    paths_p1: int
    pos_1_2: float
    se_1_2: float
    paths_p2: int
    pos_2_3: float
    se_2_3: float
    pos_2_app: float
    se_2_app: float
    paths_p3: int
    pos_3_app: float
    se_3_app: float
    pos_overall: float
    se_overall: float

    def as_dict(self) -> dict:
        return {
            "therapeutic_group": self.group,
            "phase_1_to_2_pct": self.pos_1_2, "phase_1_to_2_se": self.se_1_2,
            "phase_2_to_3_pct": self.pos_2_3, "phase_2_to_3_se": self.se_2_3,
            "phase_2_to_approval_pct": self.pos_2_app, "phase_2_to_approval_se": self.se_2_app,
            "phase_3_to_approval_pct": self.pos_3_app, "phase_3_to_approval_se": self.se_3_app,
            "phase_1_to_approval_pct": self.pos_overall, "phase_1_to_approval_se": self.se_overall,
            "development_paths": {"phase_1": self.paths_p1, "phase_2": self.paths_p2,
                                  "phase_3": self.paths_p3},
        }


# Table 2, all indications, industry-sponsored, path-by-path.
# The paper's "All without oncology" row is left out on purpose: its Phase 2-to-3 and
# Phase 2-to-approval figures are both 27.3%, which cannot both be right, so it looks
# like a table-rendering artefact and is not safe to quote.
ALL_INDICATIONS: dict[str, PhaseRates] = {
    "oncology": PhaseRates("Oncology", 17368, 57.6, 0.4, 6533, 32.7, 0.6, 6.7, 0.3,
                           1236, 35.5, 1.4, 3.4, 0.2),
    "metabolic": PhaseRates("Metabolic/Endocrinology", 3589, 76.2, 0.7, 2357, 59.7, 1.0, 24.1, 0.9,
                            1101, 51.6, 1.5, 19.6, 0.7),
    "cardiovascular": PhaseRates("Cardiovascular", 2810, 73.3, 0.8, 1858, 65.7, 1.1, 32.3, 1.1,
                                 964, 62.2, 1.6, 25.5, 0.9),
    "cns": PhaseRates("CNS", 4924, 73.2, 0.6, 3037, 51.9, 0.9, 19.5, 0.7,
                      1156, 51.1, 1.5, 15.0, 0.6),
    "autoimmune": PhaseRates("Autoimmune/Inflammation", 5086, 69.8, 0.6, 2910, 45.7, 0.9, 21.2, 0.8,
                             969, 63.7, 1.5, 15.1, 0.6),
    "genitourinary": PhaseRates("Genitourinary", 757, 68.7, 1.7, 475, 57.1, 2.3, 29.7, 2.1,
                                212, 66.5, 3.2, 21.6, 1.6),
    "infectious": PhaseRates("Infectious disease", 3963, 70.1, 0.7, 2314, 58.3, 1.0, 35.1, 1.0,
                             1078, 75.3, 1.3, 25.2, 0.8),
    "ophthalmology": PhaseRates("Ophthalmology", 674, 87.1, 1.3, 461, 60.7, 2.3, 33.6, 2.2,
                                207, 74.9, 3.0, 32.6, 2.2),
    "vaccines": PhaseRates("Vaccines (infectious disease)", 1869, 76.8, 1.0, 1235, 58.2, 1.4, 42.1, 1.4,
                           609, 85.4, 1.4, 33.4, 1.2),
    "overall": PhaseRates("All therapeutic groups", 41040, 66.4, 0.2, 21180, 58.3, 2.3, 35.1, 2.2,
                          7532, 59.0, 0.6, 13.8, 0.2),
}

# Table 4, orphan (rare disease) programmes, industry-sponsored, path-by-path.
# Ophthalmology is omitted: the paper reports N.A. for its Phase 3 and overall figures.
ORPHAN: dict[str, PhaseRates] = {
    "oncology": PhaseRates("Oncology", 1245, 72.0, 1.3, 535, 39.4, 2.1, 2.8, 0.5,
                           104, 14.4, 3.4, 1.2, 0.3),
    "metabolic": PhaseRates("Metabolic/Endocrinology", 89, 84.3, 3.9, 45, 66.7, 7.0, 31.1, 4.9,
                            18, 77.8, 9.8, 15.7, 3.9),
    "cardiovascular": PhaseRates("Cardiovascular", 115, 69.6, 4.3, 58, 77.6, 5.5, 43.1, 4.6,
                                 30, 83.3, 6.8, 21.7, 3.8),
    "cns": PhaseRates("CNS", 160, 85.0, 2.8, 96, 56.3, 5.1, 8.3, 2.2,
                      25, 32.0, 9.3, 5.0, 1.7),
    "autoimmune": PhaseRates("Autoimmune/Inflammation", 228, 76.3, 2.8, 114, 57.0, 4.6, 8.8, 1.9,
                             32, 31.3, 8.2, 4.4, 1.4),
    "genitourinary": PhaseRates("Genitourinary", 14, 100.0, 0.0, 13, 46.2, 13.8, 38.5, 13.0,
                                6, 83.3, 15.2, 35.7, 12.8),
    "infectious": PhaseRates("Infectious disease", 157, 89.2, 2.5, 104, 53.8, 4.9, 28.8, 3.6,
                             39, 76.9, 6.7, 19.1, 3.1),
    "vaccines": PhaseRates("Vaccines (infectious disease)", 57, 89.5, 4.1, 43, 53.5, 7.6, 51.2, 6.6,
                           22, 100.0, 0.0, 38.6, 6.4),
    "overall": PhaseRates("All therapeutic groups", 2084, 75.9, 0.9, 1015, 48.8, 1.6, 12.7, 0.7,
                          276, 46.7, 3.0, 6.2, 0.5),
    "non_oncology": PhaseRates("All except oncology", 839, 81.5, 1.3, 480, 59.2, 2.2, 23.8, 1.5,
                               172, 66.3, 3.6, 13.6, 1.2),
}

# Table 3: programmes that use a biomarker to select patients, versus those that do not.
# Phase-by-phase method, 2005-2015, so these are NOT comparable with the tables above.
# Only oncology and the overall row are carried: the paper cautions against reading the
# other groups, which have as few as one biomarker path.
BIOMARKER = {
    "oncology": {
        "group": "Oncology",
        "no_biomarker": {"phase_1_to_2_pct": 28.0, "phase_2_to_3_pct": 17.4,
                         "phase_3_to_approval_pct": 33.6, "phase_1_to_approval_pct": 1.6,
                         "phase_transitions": 9349},
        "with_biomarker": {"phase_1_to_2_pct": 43.5, "phase_2_to_3_pct": 38.8,
                           "phase_3_to_approval_pct": 63.6, "phase_1_to_approval_pct": 10.7,
                           "phase_transitions": 1136},
    },
    "overall": {
        "group": "All therapeutic groups",
        "no_biomarker": {"phase_1_to_2_pct": 34.7, "phase_2_to_3_pct": 26.8,
                         "phase_3_to_approval_pct": 59.0, "phase_1_to_approval_pct": 5.5,
                         "phase_transitions": 20042},
        "with_biomarker": {"phase_1_to_2_pct": 44.5, "phase_2_to_3_pct": 38.6,
                           "phase_3_to_approval_pct": 60.2, "phase_1_to_approval_pct": 10.3,
                           "phase_transitions": 1213},
    },
}

BIOMARKER_NOTE = (
    "Biomarker figures use the paper's phase-by-phase method on 2005-2015 data, so they are "
    "not comparable with the path-by-path figures above and are lower by construction. They "
    "cover biomarkers used to select patients only. When the authors widened the definition "
    "to include trials evaluating a novel biomarker, the advantage disappeared. Biomarkers "
    "are rare outside oncology in this data set, so only oncology and the overall row are "
    "reported here.")

# Median durations, same paper, section 4.5.
DURATIONS = {
    "median_trial_years": {"phase_1": 1.6, "phase_2": 2.9, "phase_3": 3.8},
    "median_years_in_clinic": {"non_oncology": "5.9 to 7.2", "oncology": 13.1},
    "trials_per_development_path": {"phase_1": 1.7, "phase_2": 2.0, "phase_3": 2.8, "phase_4": 3.2},
    "completion_rate_pct": {"phase_1": 91.4, "phase_2": 81.1, "phase_3": 84.9, "phase_4": 87.2},
}

GROUPS = sorted(ALL_INDICATIONS)

# Only a hint for the agent, which makes and states the final call itself. Each entry is
# (therapeutic group key, words that suggest it). Matched against the indication text and
# the EFO therapeutic areas Open Targets returns.
_HINTS: list[tuple[str, tuple[str, ...]]] = [
    ("oncology", ("cancer", "carcinoma", "tumour", "tumor", "neoplasm", "oncolog", "leukaemia",
                  "leukemia", "lymphoma", "myeloma", "sarcoma", "glioma", "melanoma",
                  "metastat", "blastoma")),
    ("vaccines", ("vaccine", "vaccination", "immunisation", "immunization")),
    ("infectious", ("infection", "infectious", "viral", "virus", "bacterial", "sepsis",
                    "tuberculosis", "malaria", "hiv", "hepatitis", "influenza", "covid",
                    "pneumonia", "fungal", "parasit")),
    ("ophthalmology", ("eye", "ocular", "retina", "retinal", "macular", "glaucoma", "uveitis",
                       "cornea", "ophthalm", "blindness")),
    ("cns", ("brain", "neuro", "epilep", "parkinson", "alzheimer", "dementia", "migraine",
             "multiple sclerosis", "schizophren", "depress", "anxiety", "bipolar", "psychiat",
             "nervous system", "stroke", "pain", "sleep", "autism", "huntington",
             "amyotrophic", "myasthen")),
    ("cardiovascular", ("cardio", "heart", "coronary", "myocard", "arrhythm", "atrial",
                        "hypertension", "thrombo", "atheroscler", "vascular", "aneurysm",
                        "heart failure", "angina", "embolism")),
    ("metabolic", ("diabet", "obes", "metabolic", "thyroid", "endocrin", "lipid",
                   "cholesterol", "osteoporos", "growth hormone", "pituitary", "adrenal",
                   "gout", "hyperphagia", "nonalcoholic", "steatohepatitis", "nash")),
    ("autoimmune", ("autoimmune", "inflammat", "arthritis", "psoria", "lupus", "colitis",
                    "crohn", "inflammatory bowel", "asthma", "atopic", "dermatitis",
                    "immune", "vasculitis", "sjogren", "scleroderma",
                    "spondyl", "uveiti", "coeliac", "celiac")),
    ("genitourinary", ("kidney", "renal", "bladder", "urinary", "urolog", "prostate",
                       "nephro", "incontinence", "endometrio", "genitourinary")),
]


def suggest_group(*texts: str) -> str | None:
    """A first guess at the therapeutic group from an indication name and its EFO
    therapeutic areas. A hint only: the agent states and justifies the group it uses.
    Returns None when nothing matches, which is the honest answer for many indications."""
    haystack = " ".join(t for t in texts if t).lower()
    if not haystack.strip():
        return None
    for key, words in _HINTS:
        if any(word in haystack for word in words):
            return key
    return None


def phase_success_rates(therapeutic_group: str = "overall", orphan: bool = False,
                        include_biomarker: bool = True) -> dict:
    """The published rates for one therapeutic group, with the citation and the caveats."""
    key = (therapeutic_group or "overall").strip().lower().replace(" ", "_")
    table = ORPHAN if orphan else ALL_INDICATIONS
    if key not in table:
        available = sorted(table)
        return {"error": f"No published rate for therapeutic group {therapeutic_group!r}"
                         + (" among orphan programmes" if orphan else ""),
                "available_groups": available,
                "note": "Pick the closest group, or use 'overall', and say in the report "
                        "which group you used and why. Do not estimate a rate.",
                "citation": CITATION}
    out = {
        "population": "Orphan (rare disease) programmes" if orphan
                      else "All indications, industry-sponsored",
        "rates_pct": table[key].as_dict(),
        "basis": BASIS,
        "caveats": list(CAVEATS),
        "durations": DURATIONS,
        "citation": CITATION,
        "source_identifiers": SOURCE_IDS,
    }
    if orphan:
        out["orphan_note"] = ("Most orphan programmes in this data set are oncology, and "
                              "the orphan sample is small (3,548 data points). Compare "
                              "against the all-indications table before leaning on it.")
    if include_biomarker:
        bio_key = "oncology" if key == "oncology" else "overall"
        out["biomarker_comparison"] = BIOMARKER[bio_key]
        out["biomarker_note"] = BIOMARKER_NOTE
    return out
