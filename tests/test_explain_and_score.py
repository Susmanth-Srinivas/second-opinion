"""Checks on SHAP explanations and the scorer, using a tiny made-up dataset."""

import numpy as np
import pandas as pd
import pytest

from second_opinion.model import explain, train
from second_opinion.model.score import Scorer

NUMERIC = ["debt", "income"]
CATEGORICAL = ["purpose"]


@pytest.fixture(scope="module")
def pipeline():
    """A small XGBoost pipeline where high debt and purpose 'risky' mean default."""
    rng = np.random.default_rng(0)
    rows = 600
    data = pd.DataFrame(
        {
            "debt": rng.uniform(0, 40, rows),
            "income": rng.uniform(20, 120, rows),
            "purpose": rng.choice(["safe", "risky"], rows),
        }
    )
    risk = data["debt"] / 40 + (data["purpose"] == "risky") * 0.5
    target = (risk + rng.normal(0, 0.2, rows) > 0.8).astype(int)

    model = train.build_xgboost(NUMERIC, CATEGORICAL)
    model.named_steps["model"].set_params(n_estimators=50, early_stopping_rounds=10)
    train.fit_xgboost(model, data[:400], target[:400], data[400:], target[400:])
    return model


def test_prepared_names_map_back_to_features():
    assert explain.get_original_feature("numeric__debt", CATEGORICAL) == "debt"
    assert explain.get_original_feature("categorical__purpose_risky", CATEGORICAL) == "purpose"
    with pytest.raises(ValueError):
        explain.get_original_feature("something_else", CATEGORICAL)


def test_top_risk_factors_are_positive_and_sorted():
    contributions = {"a": 0.5, "b": -0.9, "c": 0.1, "d": 0.3, "e": 0.2}
    top = explain.get_top_risk_factors(contributions, count=3)
    assert top == [("a", 0.5), ("d", 0.3), ("e", 0.2)]


def test_contributions_add_up_to_the_model_output(pipeline):
    row = pd.DataFrame([{"debt": 35.0, "income": 50.0, "purpose": "risky"}])
    explainer = explain.build_explainer(pipeline)
    contributions = explain.explain_row(pipeline, explainer, row, CATEGORICAL)

    assert set(contributions) == {"debt", "income", "purpose"}

    prepared = pipeline.named_steps["prepare"].transform(row)
    raw_output = pipeline.named_steps["model"].predict(prepared, output_margin=True)[0]
    total = sum(contributions.values()) + float(explainer.expected_value)
    assert total == pytest.approx(float(raw_output), abs=1e-3)


def test_scorer_returns_score_and_reasons(pipeline):
    bundle = {
        "pipeline": pipeline,
        "numeric_features": NUMERIC,
        "categorical_features": CATEGORICAL,
        "typical_values": {"debt": 20.0, "income": 70.0},
    }
    scorer = Scorer(
        bundle,
        add_features=lambda frame: frame,
        make_reason=lambda feature, value, typical=None: f"{feature} reason",
    )

    risky = scorer.score({"debt": 38.0, "income": 50.0, "purpose": "risky"})
    safe = scorer.score({"debt": 2.0, "income": 50.0, "purpose": "safe"})

    assert 0 <= safe["score"] < risky["score"] <= 1
    assert 1 <= len(risky["reasons"]) <= 3
    impacts = [reason["impact"] for reason in risky["reasons"]]
    assert all(impact > 0 for impact in impacts)
    assert impacts == sorted(impacts, reverse=True)
    assert {reason["feature"] for reason in risky["reasons"]} <= {"debt", "income", "purpose"}
