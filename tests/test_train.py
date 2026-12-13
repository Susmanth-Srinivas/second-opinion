"""Checks on the model building code, using a tiny made-up dataset."""

import numpy as np
import pandas as pd

from second_opinion.model import train

NUMERIC = ["debt", "income"]
CATEGORICAL = ["purpose"]


def make_data(rows=400):
    rng = np.random.default_rng(1)
    data = pd.DataFrame(
        {
            "debt": rng.uniform(0, 40, rows),
            "income": rng.uniform(20, 120, rows),
            "purpose": rng.choice(["safe", "risky"], rows),
        }
    )
    target = ((data["debt"] > 20) | (data["purpose"] == "risky")).astype(int)
    return data, target


def test_baseline_learns_a_clear_pattern():
    data, target = make_data()
    model = train.build_baseline(NUMERIC, CATEGORICAL).fit(data[:300], target[:300])
    assert train.get_auc(model, data[300:], target[300:]) > 0.9


def test_baseline_handles_empty_numbers_and_new_text_values():
    data, target = make_data()
    model = train.build_baseline(NUMERIC, CATEGORICAL).fit(data, target)

    new_rows = pd.DataFrame(
        {"debt": [np.nan, 30.0], "income": [50.0, np.nan], "purpose": ["never_seen", "safe"]}
    )
    scores = model.predict_proba(new_rows)[:, 1]
    assert len(scores) == 2
    assert ((scores >= 0) & (scores <= 1)).all()


def test_xgboost_handles_empty_numbers():
    data, target = make_data()
    model = train.build_xgboost(NUMERIC, CATEGORICAL)
    model.named_steps["model"].set_params(n_estimators=30, early_stopping_rounds=5)
    train.fit_xgboost(model, data[:300], target[:300], data[300:], target[300:])

    new_rows = pd.DataFrame({"debt": [np.nan], "income": [np.nan], "purpose": ["safe"]})
    score = model.predict_proba(new_rows)[0, 1]
    assert 0 <= score <= 1
