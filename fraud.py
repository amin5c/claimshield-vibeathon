"""Fraud scoring: ML model blended with medical cost-baseline checks."""

from sqlite3 import Connection

from fraud_baselines import cost_mismatch_probability
from fraud_features import duplicate_count
from fraud_model_infer import model_fraud_probability


def risk_level_from_score(
    score: int, safe_threshold: int = 40, high_threshold: int = 70
) -> str:
    if score < safe_threshold:
        return "Safe"
    if score < high_threshold:
        return "Suspicious"
    return "High Risk"


def _duplicate_probability(dup_count: int) -> tuple[float, list[str]]:
    if dup_count >= 1:
        return 0.85, [
            "Duplicate claim: same member, date, and treatment already on file."
        ]
    return 0.0, []


def score_claim(
    conn: Connection,
    member_id: str,
    amount: float,
    diagnosis: str,
    treatment: str,
    service_date: str,
    safe_threshold: int = 40,
    high_threshold: int = 70,
) -> tuple[int, str, str]:
    ml_proba = model_fraud_probability(
        conn, member_id, amount, diagnosis, treatment, service_date
    )
    mismatch_proba, mismatch_notes = cost_mismatch_probability(
        amount, diagnosis, treatment
    )
    dup_n = duplicate_count(conn, member_id, service_date, treatment)
    dup_proba, dup_notes = _duplicate_probability(dup_n)

    if ml_proba is None:
        ml_proba = 0.0
        ml_prefix = "[Model unavailable] "
    else:
        ml_prefix = ""

    # Take the strongest signal — cost mismatch must override weak ML scores
    combined = max(ml_proba, mismatch_proba, dup_proba)
    score = max(0, min(100, int(round(100.0 * combined))))
    level = risk_level_from_score(score, safe_threshold, high_threshold)

    notes: list[str] = []
    if mismatch_notes:
        notes.extend(mismatch_notes)
    elif ml_proba > 0:
        notes.append(
            f"Model-estimated fraud likelihood: {int(round(ml_proba * 100))}% "
            "(gradient-boosted classifier)."
        )
    if dup_notes:
        notes.extend(dup_notes)
    if mismatch_notes and ml_proba is not None and ml_proba < combined:
        notes.append(
            f"(ML alone scored {int(round(ml_proba * 100))}%; raised by cost-vs-procedure check.)"
        )
    if not notes:
        notes.append("No major red flags detected.")

    explanation = ml_prefix + " ".join(notes)
    return score, level, explanation
