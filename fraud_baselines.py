"""Typical max fair charges (USD) for common diagnoses and procedures."""

from __future__ import annotations

import re

# Longer / more specific phrases match first (see match_procedure_baseline).
# Values = rough upper bound for a standard, uncomplicated case (US private insurance).
PROCEDURE_BASELINES: dict[str, float] = {
    # --- Primary & urgent care ---
    "telehealth visit": 180,
    "telemedicine": 180,
    "virtual visit": 180,
    "nurse visit": 120,
    "flu shot": 85,
    "immunization": 120,
    "vaccination": 120,
    "vaccine": 120,
    "covid test": 150,
    "rapid strep test": 120,
    "strep test": 120,
    "annual wellness visit": 400,
    "wellness visit": 400,
    "annual checkup": 400,
    "preventive visit": 400,
    "routine physical": 450,
    "physical exam": 450,
    "annual physical": 450,
    "checkup": 400,
    "follow-up visit": 350,
    "follow up visit": 350,
    "follow-up": 350,
    "new patient visit": 550,
    "specialist consult": 650,
    "specialist consultation": 650,
    "consultation": 550,
    "office visit": 450,
    "urgent care visit": 750,
    "urgent care": 750,
    "walk-in clinic": 650,
    "primary care visit": 450,
    # --- Common diagnoses (outpatient) ---
    "common cold": 350,
    "upper respiratory": 400,
    "sinus infection": 450,
    "strep throat": 400,
    "flu treatment": 450,
    "influenza": 450,
    "bronchitis": 550,
    "pneumonia follow-up": 650,
    "pneumonia": 3500,
    "asthma follow-up": 500,
    "asthma attack": 2200,
    "hypertension follow-up": 400,
    "high blood pressure": 400,
    "diabetes follow-up": 450,
    "diabetes management": 500,
    "type 2 diabetes": 500,
    "migraine": 900,
    "headache evaluation": 700,
    "headache": 650,
    "back pain": 1200,
    "lower back pain": 1200,
    "sciatica": 1500,
    "anxiety follow-up": 450,
    "depression follow-up": 450,
    "uti treatment": 550,
    "urinary tract infection": 550,
    "ear infection": 450,
    "pink eye": 350,
    "conjunctivitis": 350,
    "allergies": 400,
    "allergy flare": 550,
    "skin rash": 450,
    "eczema flare": 500,
    "gout flare": 800,
    "anemia workup": 900,
    "fatigue evaluation": 700,
    # --- Labs & pathology ---
    "comprehensive metabolic panel": 180,
    "metabolic panel": 180,
    "basic metabolic panel": 150,
    "lipid panel": 150,
    "thyroid panel": 220,
    "hba1c test": 120,
    "blood glucose test": 80,
    "blood culture": 350,
    "urine culture": 180,
    "urinalysis": 80,
    "cbc": 120,
    "complete blood count": 120,
    "blood test": 550,
    "lab panel": 650,
    "pathology review": 900,
    "biopsy pathology": 1200,
    "allergy blood test": 650,
    "drug screen": 250,
    "pregnancy test": 80,
    "std panel": 450,
    "hiv test": 200,
    "hepatitis panel": 350,
    "lab work": 650,
    "laboratory": 650,
    "lab": 650,
    # --- Imaging ---
    "chest x-ray": 450,
    "x-ray": 950,
    "xray": 950,
    "mammogram": 650,
    "bone density scan": 450,
    "dexa scan": 450,
    "ultrasound abdomen": 1100,
    "ultrasound pelvis": 1000,
    "pregnancy ultrasound": 900,
    "ultrasound": 1200,
    "echocardiogram": 2200,
    "stress test": 2800,
    "ekg": 350,
    "ecg": 350,
    "electrocardiogram": 350,
    "holter monitor": 1200,
    "ct scan head": 3200,
    "ct scan chest": 3500,
    "ct scan abdomen": 3800,
    "ct scan": 3800,
    "pet scan": 6500,
    "mri brain": 4800,
    "mri spine": 5200,
    "mri knee": 4200,
    "mri shoulder": 4200,
    "mri": 4800,
    "fluoroscopy": 1400,
    # --- Musculoskeletal / ortho ---
    "limb fracture": 3200,
    "fracture treatment": 3200,
    "fracture care": 3200,
    "simple fracture": 2800,
    "bone fracture": 3200,
    "fracture": 3200,
    "dislocation reduction": 1800,
    "sprain treatment": 1400,
    "ankle sprain": 1400,
    "sprain": 1400,
    "strain treatment": 1200,
    "muscle strain": 1200,
    "cast application": 900,
    "splint application": 650,
    "joint injection": 1800,
    "cortisone injection": 1600,
    "epidural injection": 4500,
    "arthroscopy knee": 18000,
    "arthroscopy": 18000,
    "knee replacement": 45000,
    "hip replacement": 48000,
    "rotator cuff repair": 22000,
    "acl repair": 25000,
    "meniscus repair": 16000,
    "carpal tunnel release": 8500,
    "physical therapy session": 350,
    "physical therapy": 350,
    "occupational therapy": 350,
    "therapy session": 350,
    "chiropractic adjustment": 200,
    "chiropractic": 200,
    # --- Wound / minor procedures ---
    "stitches removal": 180,
    "suture removal": 180,
    "stitches": 900,
    "suture": 900,
    "laceration repair": 1200,
    "wound care": 650,
    "wound dressing": 450,
    "debridement": 1800,
    "abscess drainage": 1400,
    "ingrown toenail removal": 650,
    "mole removal": 1200,
    "skin lesion removal": 1500,
    "biopsy skin": 1400,
    "skin biopsy": 1400,
    # --- GI ---
    "colonoscopy screening": 4500,
    "colonoscopy": 5500,
    "upper endoscopy": 4500,
    "endoscopy": 4500,
    "egd": 4500,
    "flexible sigmoidoscopy": 2800,
    "hemorrhoid banding": 2200,
    "hernia repair": 18000,
    "appendectomy": 22000,
    "gallbladder removal": 20000,
    "cholecystectomy": 20000,
    # --- ENT / eye / dental-adjacent ---
    "ear wax removal": 180,
    "tonsillectomy": 12000,
    "sinus surgery": 16000,
    "septoplasty": 14000,
    "hearing test": 350,
    "audiogram": 350,
    "eye exam": 350,
    "vision exam": 350,
    "glaucoma screening": 450,
    "cataract surgery": 6500,
    "lasik": 4500,
    # --- OB/GYN ---
    "prenatal visit": 450,
    "ob gyn visit": 500,
    "ob/gyn visit": 500,
    "pap smear": 350,
    "pelvic exam": 450,
    "iud insertion": 1800,
    "vaginal delivery": 18000,
    "c-section": 28000,
    "cesarean section": 28000,
    # --- Urology / nephrology ---
    "kidney stone treatment": 6500,
    "lithotripsy": 8500,
    "cystoscopy": 4500,
    "prostate exam": 450,
    "dialysis session": 9000,
    "dialysis": 9000,
    # --- Cardiology ---
    "cardiology consult": 750,
    "cardiac stress test": 3000,
    "echocardiography": 2200,
    "cardiac catheterization": 22000,
    "angioplasty": 35000,
    "stent placement": 38000,
    "pacemaker implant": 32000,
    "heart failure follow-up": 650,
    # --- Pulmonary / sleep ---
    "pulmonary function test": 650,
    "spirometry": 450,
    "nebulizer treatment": 350,
    "sleep study": 3500,
    "cpap setup": 2200,
    "oxygen therapy": 450,
    # --- Neurology ---
    "neurology consult": 750,
    "eeg": 2200,
    "emg": 2800,
    "nerve conduction study": 2800,
    "stroke evaluation": 8500,
    "seizure workup": 4500,
    # --- Mental health ---
    "psychotherapy session": 250,
    "counseling session": 200,
    "counseling": 200,
    "psychiatry visit": 450,
    "mental health visit": 400,
    "substance abuse counseling": 250,
    "group therapy": 180,
    # --- Dermatology ---
    "dermatology consult": 550,
    "acne treatment": 450,
    "cryotherapy": 450,
    "psoriasis treatment": 650,
    # --- Oncology ---
    "chemotherapy infusion": 12000,
    "chemotherapy": 12000,
    "chemo": 12000,
    "radiation therapy session": 8500,
    "radiation therapy": 8500,
    "oncology consult": 750,
    "cancer screening": 1200,
    # --- Infusions / IV ---
    "iv hydration": 450,
    "iv fluids": 450,
    "iron infusion": 2200,
    "infusion therapy": 3500,
    "iv antibiotic": 1800,
    "immunotherapy infusion": 15000,
    # --- Emergency / hospital ---
    "ambulance transport": 3500,
    "ambulance": 3500,
    "er visit": 5500,
    "emergency room visit": 6500,
    "emergency room": 6500,
    "emergency department": 6500,
    "emergency": 7000,
    "observation stay": 8500,
    "hospital day": 6500,
    "inpatient stay": 18000,
    "inpatient": 18000,
    "icu day": 12000,
    # --- General surgery ---
    "minor surgery": 8500,
    "outpatient surgery": 12000,
    "surgery": 55000,
    "surgical procedure": 55000,
    "laparoscopic surgery": 22000,
    "biopsy procedure": 3500,
    "biopsy": 3500,
    # --- Rehab / home health ---
    "home health visit": 350,
    "medical equipment rental": 650,
    "wheelchair fitting": 450,
    "crutches dispensing": 120,
    # --- Misc common treatments ---
    "medication refill visit": 180,
    "prescription review": 180,
    "pain management consult": 750,
    "pain management injection": 3500,
    "allergy shot": 180,
    "allergy injection": 180,
    "post-op follow-up": 450,
    "postoperative visit": 450,
    "pre-op clearance": 650,
    "preoperative exam": 650,
    "discharge visit": 350,
    "care coordination": 300,
}

# If nothing matches but text sounds routine, use this soft cap
ROUTINE_CARE_HINTS: tuple[str, ...] = (
    "visit",
    "consult",
    "follow-up",
    "follow up",
    "checkup",
    "screening",
    "exam",
    "evaluation",
    "management",
    "refill",
    "routine",
    "minor",
    "simple",
)

ROUTINE_CARE_BASELINE = 650.0


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").lower().strip())


def _all_matches(text: str) -> list[tuple[str, float]]:
    hits: list[tuple[str, float]] = []
    for key in PROCEDURE_BASELINES:
        if key in text:
            hits.append((key, PROCEDURE_BASELINES[key]))
    return hits


def match_procedure_baseline(diagnosis: str, treatment: str) -> tuple[str | None, float | None]:
    """Pick the tightest (lowest) baseline among all phrase matches."""
    text = _norm(f"{diagnosis} {treatment}")
    hits = _all_matches(text)
    if hits:
        key, baseline = min(hits, key=lambda item: item[1])
        return key, baseline

    if any(hint in text for hint in ROUTINE_CARE_HINTS):
        return "routine care (inferred)", ROUTINE_CARE_BASELINE

    return None, None


def cost_mismatch_probability(
    amount: float, diagnosis: str, treatment: str
) -> tuple[float, list[str]]:
    """Return fraud-like probability 0–1 when amount exceeds procedure norms."""
    key, baseline = match_procedure_baseline(diagnosis, treatment)
    notes: list[str] = []

    if baseline is None:
        if amount >= 15_000:
            return 0.55, [
                f"Claim amount ${amount:,.2f} is very high and no procedure baseline matched."
            ]
        if amount >= 8_000:
            return 0.38, [
                f"Claim amount ${amount:,.2f} is high with no clear procedure match — manual review suggested."
            ]
        return 0.0, []

    ratio = amount / baseline
    if ratio <= 1.25:
        return 0.0, []

    if ratio <= 1.6:
        proba = 0.42
        notes.append(
            f"Amount ${amount:,.2f} exceeds typical ~${baseline:,.0f} for '{key}' ({ratio:.1f}x)."
        )
    elif ratio <= 2.2:
        proba = 0.58
        notes.append(
            f"Amount is well above typical ~${baseline:,.0f} for '{key}' ({ratio:.1f}x) — likely overbilling."
        )
    elif ratio <= 3.0:
        proba = 0.74
        notes.append(
            f"Amount ${amount:,.2f} is far above normal '{key}' pricing (~${baseline:,.0f}, {ratio:.1f}x)."
        )
    else:
        proba = 0.88
        notes.append(
            f"Amount ${amount:,.2f} is extreme for '{key}' (typical max ~${baseline:,.0f}, {ratio:.1f}x) — strong fraud signal."
        )

    return proba, notes
