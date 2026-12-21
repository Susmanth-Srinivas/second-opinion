"""Trains the baseline and the XGBoost model on hospital stays and records AUC.

Run from the project root:
    python -m second_opinion.domains.healthcare.train_models
    python -m second_opinion.domains.healthcare.train_models --upload

Results are written to reports/healthcare_metrics.json. The XGBoost model is
saved to models/healthcare_xgboost.joblib. With --upload it is also copied to S3.
"""

import json
import sys
from datetime import date
from pathlib import Path

import joblib

from second_opinion.data_loading import storage
from second_opinion.domains.healthcare import decision, features
from second_opinion.domains.healthcare.loader import load_stays
from second_opinion.domains.healthcare.scorer import MODEL_PATH, MODEL_S3_KEY
from second_opinion.features.split_groups import split_by_group
from second_opinion.model import train

METRICS_PATH = Path("reports/healthcare_metrics.json")


def describe(part) -> dict:
    """Row count, patient count and readmission rate of one part of the split."""
    return {
        "stays": int(len(part)),
        "patients": int(part["patient_id"].nunique()),
        "readmission_rate": round(float(part[features.TARGET].mean()), 4),
    }


def describe_decisions(scores, outcomes) -> dict:
    """How many stays get each decision, and how many of them came back."""
    groups = {
        decision.STANDARD: scores < decision.STANDARD_BELOW,
        decision.REVIEW: (scores >= decision.STANDARD_BELOW) & (scores < decision.FOLLOW_UP_FROM),
        decision.FOLLOW_UP: scores >= decision.FOLLOW_UP_FROM,
    }
    return {
        name: {
            "share_of_stays": round(float(chosen.mean()), 4),
            "readmission_rate": round(float(outcomes[chosen].mean()), 4),
        }
        for name, chosen in groups.items()
    }


def main() -> dict:
    stays = features.add_engineered_features(load_stays())
    numeric, categorical = features.get_model_features()
    columns = numeric + categorical
    target = features.TARGET

    # The data has no dates, so it cannot be split by time. It is split by
    # patient instead, so no patient is in both the training and the test part.
    train_part, valid_part, test_part = split_by_group(stays, "patient_id")

    baseline = train.build_baseline(numeric, categorical)
    baseline.fit(train_part[columns], train_part[target])

    xgboost_model = train.build_xgboost(numeric, categorical)
    train.fit_xgboost(
        xgboost_model,
        train_part[columns], train_part[target],
        valid_part[columns], valid_part[target],
    )

    valid_scores = xgboost_model.predict_proba(valid_part[columns])[:, 1]
    test_scores = xgboost_model.predict_proba(test_part[columns])[:, 1]

    metrics = {
        "run_date": str(date.today()),
        "population": "Hospital stays of patients with diabetes, 1999 to 2008, without deaths and hospice",
        "feature_count": len(columns),
        "split": {
            "method": "by patient, 70 / 15 / 15",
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
        },
        "decisions": {
            "validation": describe_decisions(valid_scores, valid_part[target].to_numpy()),
            "test": describe_decisions(test_scores, test_part[target].to_numpy()),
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
    print(json.dumps(results["decisions"]["test"], indent=2))
    print(f"Saved {METRICS_PATH}")
    print(f"Saved {MODEL_PATH}")

    if "--upload" in sys.argv:
        address = storage.upload_file(MODEL_PATH, MODEL_S3_KEY)
        print(f"Uploaded {address}")
