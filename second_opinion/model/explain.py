"""SHAP explanations, shared by every domain.

SHAP splits one prediction into a contribution per feature. A positive
contribution pushed the risk score up, a negative one pushed it down. The
contributions plus a base value add up exactly to the model's raw output.
"""

import shap


def build_explainer(pipeline):
    """Create the SHAP explainer for the tree model inside the pipeline."""
    return shap.TreeExplainer(pipeline.named_steps["model"])


def get_original_feature(prepared_name: str, categorical_features) -> str:
    """Map a prepared column name back to the feature it came from.

    The pipeline renames columns. "numeric__dti" comes from "dti", and
    "categorical__purpose_car" comes from "purpose".
    """
    if prepared_name.startswith("numeric__"):
        return prepared_name.removeprefix("numeric__")
    for feature in categorical_features:
        if prepared_name.startswith(f"categorical__{feature}_"):
            return feature
    raise ValueError(f"Unknown prepared column: {prepared_name}")


def explain_row(pipeline, explainer, row, categorical_features) -> dict:
    """Return the SHAP contribution of each original feature for one row.

    A text feature is spread over several one-hot columns. Their
    contributions are added up so each feature gets one number.
    """
    prepare = pipeline.named_steps["prepare"]
    prepared = prepare.transform(row)
    shap_values = explainer.shap_values(prepared)[0]

    contributions = {}
    for prepared_name, value in zip(prepare.get_feature_names_out(), shap_values):
        feature = get_original_feature(prepared_name, categorical_features)
        contributions[feature] = contributions.get(feature, 0.0) + float(value)
    return contributions


def get_top_risk_factors(contributions: dict, count: int = 3) -> list:
    """Return the features that pushed the risk up the most, largest first."""
    raised_risk = [(name, value) for name, value in contributions.items() if value > 0]
    raised_risk.sort(key=lambda item: item[1], reverse=True)
    return raised_risk[:count]
