"""Scores one lending case with the saved model.

Run from the project root with a loan id from the clean table:
    python -m second_opinion.domains.lending.scorer 68407277
"""

import json
import os
import sys
from pathlib import Path

import joblib
import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine

from second_opinion.domains.lending import features, reason_codes
from second_opinion.domains.lending.decision import make_decision
from second_opinion.domains.lending.loader import CLEAN_TABLE
from second_opinion.domains.lending.schema import LoanApplication
from second_opinion.model.score import Scorer

MODEL_PATH = Path("models/lending_xgboost.joblib")
MODEL_S3_KEY = "lending/models/lending_xgboost.joblib"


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


def score_application(scorer: Scorer, application: LoanApplication) -> dict:
    """Score a validated application. Returns the score, reasons and decision."""
    result = scorer.score(application.to_case())
    return {**result, "decision": make_decision(result["score"])}


def load_loan(loan_id: int) -> dict:
    """Read one loan from the clean table as a dictionary."""
    load_dotenv(".env")
    database_url = os.environ["DATABASE_URL"].replace(
        "postgresql://", "postgresql+psycopg://", 1
    )
    engine = create_engine(database_url)
    loans = pd.read_sql(
        f"SELECT * FROM {CLEAN_TABLE} WHERE id = %(id)s",
        engine,
        params={"id": loan_id},
        parse_dates=["issue_date", "earliest_cr_line"],
    )
    if loans.empty:
        raise ValueError(f"Loan {loan_id} is not in {CLEAN_TABLE}")
    return loans.iloc[0].to_dict()


if __name__ == "__main__":
    loan = load_loan(int(sys.argv[1]))
    result = load_scorer().score(loan)
    print(json.dumps(result, indent=2))
