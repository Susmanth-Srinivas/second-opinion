"""Scores one case and explains the score, shared by every domain."""

import pandas as pd

from second_opinion.model import explain


class Scorer:
    """Holds a trained model and returns a score with reasons for one case.

    A domain supplies two functions besides the model bundle:
      add_features   - adds the engineered columns
      make_reason    - writes one reason as a sentence
    """

    def __init__(self, bundle: dict, add_features, make_reason):
        self.pipeline = bundle["pipeline"]
        self.numeric_features = bundle["numeric_features"]
        self.categorical_features = bundle["categorical_features"]
        self.typical_values = bundle["typical_values"]
        self.model_version = bundle.get("trained_on", "unknown")
        self.add_features = add_features
        self.make_reason = make_reason
        self.explainer = explain.build_explainer(self.pipeline)

    def score(self, case: dict, reason_count: int = 3) -> dict:
        """Return the risk score and the top reasons that raised it."""
        columns = self.numeric_features + self.categorical_features
        row = self.add_features(pd.DataFrame([case]))[columns]
        # A missing number arrives as None. The model needs it as NaN.
        row = row.astype({name: float for name in self.numeric_features})

        probability = float(self.pipeline.predict_proba(row)[0, 1])

        contributions = explain.explain_row(
            self.pipeline, self.explainer, row, self.categorical_features
        )
        reasons = []
        for feature, impact in explain.get_top_risk_factors(contributions, reason_count):
            value = row[feature].iloc[0]
            if hasattr(value, "item"):
                value = value.item()  # numpy number to plain Python number
            typical = self.typical_values.get(feature)
            reasons.append(
                {
                    "feature": feature,
                    "reason": self.make_reason(feature, value, typical),
                    "value": None if pd.isna(value) else value,
                    "typical_value": typical,
                    "impact": round(impact, 4),
                }
            )

        return {"score": round(probability, 4), "reasons": reasons}
