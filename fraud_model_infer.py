"""Load sklearn model and return fraud probability + short rationale."""

from __future__ import annotations

import os
from functools import lru_cache
from sqlite3 import Connection

import numpy as np
from joblib import load

from fraud_features import build_feature_matrix, treatment_keyword_hits

_MODEL_PATH = os.path.join(os.path.dirname(__file__), "models", "fraud_model.joblib")


@lru_cache(maxsize=1)
def _load_bundle():
    if not os.path.isfile(_MODEL_PATH):
        return None
    return load(_MODEL_PATH)


def model_fraud_probability(
    conn: Connection,
    member_id: str,
    amount: float,
    diagnosis: str,
    treatment: str,
    service_date: str,
) -> float | None:
    bundle = _load_bundle()
    if bundle is None:
        return None
    model = bundle["model"]
    X = build_feature_matrix(conn, member_id, amount, diagnosis, treatment, service_date)
    proba = model.predict_proba(X)[0, 1]
    return float(np.clip(proba, 0.0, 1.0))


def model_explanation_tail(
    amount: float, dup_count: int, treatment: str, diagnosis: str
) -> list[str]:
    notes: list[str] = []
    if dup_count >= 1:
        notes.append("Duplicate pattern: same member/date/treatment already exists.")
    if amount >= 12_000:
        notes.append("High claim amount relative to typical outpatient claims.")
    elif amount >= 5_000:
        notes.append("Elevated claim amount.")
    hits = int(treatment_keyword_hits(treatment))
    if hits >= 2:
        notes.append("Treatment text includes multiple high-acuity / high-cost keywords.")
    elif hits == 1:
        notes.append("Treatment text includes a high-acuity / high-cost keyword.")
    if len(diagnosis or "") >= 90:
        notes.append("Unusually long diagnosis narrative for a simple claim.")
    if not notes:
        notes.append("No strong single-factor flags; score is driven mainly by the model.")
    return notes
