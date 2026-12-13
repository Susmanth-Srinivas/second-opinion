"""Trains the baseline and the XGBoost model on lending data and records AUC.

Run from the project root:
    python -m second_opinion.domains.lending.train_models
    python -m second_opinion.domains.lending.train_models --upload

Results are written to reports/lending_metrics.json. The XGBoost model is
saved to models/lending_xgboost.joblib. With --upload it is also copied to S3.
"""

import json
import sys
from datetime import date
from pathlib import Path

import joblib
from sklearn.metrics import roc_auc_score

from second_opinion.data_loading import storage
from second_opinion.domains.lending import features
from second_opinion.domains.lending.loader import load_clean_loans
from second_opinion.domains.lending.scorer import MODEL_PATH, MODEL_S3_KEY
from second_opinion.features.split import split_by_time
from second_opinion.model import train

# Time based split on the loan issue date.
TRAIN_END = "2013-12-31"  # train: 2007 to 2013
VALID_END = "2014-12-31"  # validation: 2014, test: 2015

METRICS_PATH = Path("reports/lending_metrics.json")


def describe(part) -> dict:
    """Row count and default rate of one part of the split."""
    return {
        "rows": int(len(part)),
        "default_rate": round(float(part[features.TARGET].mean()), 4),
        "first_issue_date": str(part["issue_date"].min().date()),
        "last_issue_date": str(part["issue_date"].max().date()),
    }


def main() -> dict:
    loans = features.add_engineered_features(load_clean_loans())
    numeric, categorical = features.get_model_features()
    columns = numeric + categorical
    target = features.TARGET

    train_part, valid_part, test_part = split_by_time(loans, "issue_date", TRAIN_END, VALID_END)

    baseline = train.build_baseline(numeric, categorical)
    baseline.fit(train_part[columns], train_part[target])

    xgboost_model = train.build_xgboost(numeric, categorical)
    train.fit_xgboost(
        xgboost_model,
        train_part[columns], train_part[target],
        valid_part[columns], valid_part[target],
    )

    metrics = {
        "run_date": str(date.today()),
        "population": "36 month individual loans issued 2007 to 2015",
        "feature_count": len(columns),
        "split": {
            "train": describe(train_part),
            "validation": describe(valid_part),
            "test": describe(test_part),
        },
        "auc": {
            "logistic_regression": {
                "validation": round(train.get_auc(baseline, valid_part[columns], valid_part[target]), 4),
                "test": round(train.get_auc(baseline, test_part[columns], test_part[target]), 4),
            },
            "xgboost": {
                "validation": round(train.get_auc(xgboost_model, valid_part[columns], valid_part[target]), 4),
                "test": round(train.get_auc(xgboost_model, test_part[columns], test_part[target]), 4),
                "trees": int(xgboost_model.named_steps["model"].best_iteration + 1),
            },
            # Not a model of ours. This is how well the lender's own interest
            # rate ranks the same loans. It is only here for comparison.
            "reference_lender_interest_rate": {
                "validation": round(float(roc_auc_score(valid_part[target], valid_part["int_rate"])), 4),
                "test": round(float(roc_auc_score(test_part[target], test_part["int_rate"])), 4),
            },
        },
    }

    METRICS_PATH.parent.mkdir(parents=True, exist_ok=True)
    METRICS_PATH.write_text(json.dumps(metrics, indent=2) + "\n")

    # Save everything needed to score a new case later. The typical values
    # (training medians) are used to word the reasons.
    bundle = {
        "pipeline": xgboost_model,
        "numeric_features": numeric,
        "categorical_features": categorical,
        "typical_values": train_part[numeric].median().to_dict(),
        "trained_on": str(date.today()),
    }
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, MODEL_PATH)

    return metrics


if __name__ == "__main__":
    results = main()
    print(json.dumps(results["auc"], indent=2))
    print(f"Saved {METRICS_PATH}")
    print(f"Saved {MODEL_PATH}")

    if "--upload" in sys.argv:
        address = storage.upload_file(MODEL_PATH, MODEL_S3_KEY)
        print(f"Uploaded {address}")
