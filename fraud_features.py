"""Numeric feature vector for fraud model — must match training script order."""

from __future__ import annotations

from datetime import date
from sqlite3 import Connection

import numpy as np

FEATURE_NAMES = [
    "amount",
    "log1p_amount",
    "diagnosis_len",
    "treatment_len",
    "dup_count",
    "prior_member_claims",
    "weekday",
    "month",
    "treatment_keyword_hits",
]

_RISKY_TOKENS = (
    "mri",
    "ct scan",
    "ct ",
    "surgery",
    "emergency",
    "er visit",
    "dialysis",
    "chemo",
    "inpatient",
)


def treatment_keyword_hits(treatment: str) -> float:
    t = (treatment or "").lower()
    return float(sum(1 for k in _RISKY_TOKENS if k in t))


def duplicate_count(
    conn: Connection, member_id: str, service_date: str, treatment: str
) -> int:
    row = conn.execute(
        """
        SELECT COUNT(*) AS c FROM claims
        WHERE member_id = ? AND service_date = ? AND treatment = ?
        """,
        (member_id, service_date, treatment),
    ).fetchone()
    return int(row["c"]) if row else 0


def _prior_member_claims(conn: Connection, member_id: str) -> int:
    row = conn.execute(
        "SELECT COUNT(*) AS c FROM claims WHERE member_id = ?",
        (member_id,),
    ).fetchone()
    return int(row["c"]) if row else 0


def build_feature_matrix(
    conn: Connection | None,
    member_id: str,
    amount: float,
    diagnosis: str,
    treatment: str,
    service_date: str,
) -> np.ndarray:
    d = date.fromisoformat(service_date)
    if conn is not None:
        dup = float(duplicate_count(conn, member_id, service_date, treatment))
        prior = float(_prior_member_claims(conn, member_id))
    else:
        dup = 0.0
        prior = 0.0
    return np.array(
        [
            [
                float(amount),
                float(np.log1p(max(amount, 0.0))),
                float(len(diagnosis or "")),
                float(len(treatment or "")),
                dup,
                prior,
                float(d.weekday()),
                float(d.month),
                treatment_keyword_hits(treatment),
            ]
        ],
        dtype=np.float64,
    )
