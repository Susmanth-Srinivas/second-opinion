"""Scores one healthcare case with the saved model.

Run from the project root with an example case:
    python -m second_opinion.domains.healthcare.scorer examples/healthcare_discharge.json
"""

import json
import sys
from pathlib import Path

import joblib

from second_opinion.domains.healthcare import features, reason_codes
from second_opinion.domains.healthcare.decision import make_decision
from second_opinion.domains.healthcare.schema import DischargeCase
from second_opinion.model.score import Scorer

MODEL_PATH = Path("models/healthcare_xgboost.joblib")
MODEL_S3_KEY = "healthcare/models/healthcare_xgboost.joblib"


def load_scorer(path: Path = MODEL_PATH) -> Scorer:
    """Load the saved model bundle and wrap it in a Scorer."""
    if not path.exists():
        raise FileNotFoundError(f"No model at {path}. Run train_models first.")
    bundle = joblib.load(path)
    return Scorer(
        bundle,
        add_features=features.add_engineered_features,
        make_reason=reason_codes.make_reason,
    )


def score_case(scorer: Scorer, case: DischargeCase) -> dict:
    """Score a validated discharge case. Returns the score, reasons and decision."""
    result = scorer.score(case.to_case())
    return {**result, "decision": make_decision(result["score"])}


if __name__ == "__main__":
    discharge = DischargeCase(**json.loads(Path(sys.argv[1]).read_text()))
    print(json.dumps(score_case(load_scorer(), discharge), indent=2))
