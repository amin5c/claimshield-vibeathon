"""
Train fraud classifier on synthetic labeled data (~10s).
Run once after install:  python train_fraud_model.py
Writes models/fraud_model.joblib
"""

from __future__ import annotations

import os

import numpy as np
from joblib import dump
from sklearn.ensemble import HistGradientBoostingClassifier

# Same order as fraud_features.FEATURE_NAMES
RNG = np.random.default_rng(42)
N = 25_000

amount = RNG.lognormal(mean=5.2, sigma=1.35, size=N) * 45.0
amount = np.clip(amount, 0.0, 120_000.0)
diagnosis_len = RNG.integers(8, 140, size=N)
treatment_len = RNG.integers(10, 120, size=N)
dup_count = RNG.binomial(1, 0.07, size=N).astype(np.float64)
prior_member = RNG.poisson(1.8, size=N).astype(np.float64)
weekday = RNG.integers(0, 7, size=N).astype(np.float64)
month = RNG.integers(1, 13, size=N).astype(np.float64)
keyword_hits = RNG.binomial(3, 0.18, size=N).astype(np.float64)

amount_term = np.clip(amount / 8_000.0, 0.0, 6.0)
# Noisy fraud label — minority fraud ~18–25%, strong amount / dup / keyword signal
z = (
    0.78 * amount_term
    + 1.15 * dup_count
    + 0.32 * keyword_hits
    + 0.07 * np.clip(prior_member - 1, 0, None)
    + RNG.normal(0, 0.45, size=N)
)
fraud_prob = 1.0 / (1.0 + np.exp(-(z - 2.65)))
y = (fraud_prob > RNG.uniform(0.0, 1.0, size=N)).astype(np.int32)

X = np.column_stack(
    [
        amount,
        np.log1p(amount),
        diagnosis_len.astype(np.float64),
        treatment_len.astype(np.float64),
        dup_count,
        prior_member,
        weekday,
        month,
        keyword_hits,
    ]
).astype(np.float64)

clf = HistGradientBoostingClassifier(
    max_iter=180,
    max_depth=8,
    learning_rate=0.06,
    min_samples_leaf=20,
    l2_regularization=1e-3,
    random_state=42,
)
clf.fit(X, y)

out_dir = os.path.join(os.path.dirname(__file__), "models")
os.makedirs(out_dir, exist_ok=True)
path = os.path.join(out_dir, "fraud_model.joblib")
dump({"model": clf, "feature_version": 1}, path)
print(f"Saved {path}  (fraud rate in synth data: {y.mean():.1%})")
