"""Loads Lending Club data for the lending domain."""

import os
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine

RAW_DATA_PATH = Path("data/raw/accepted_2007_to_2018Q4.csv.gz")
CLEAN_TABLE = "lending_loans_clean"

# Version 1 models 36 month loans issued up to the end of 2015. Every one of
# these loans has had time to finish, so its outcome is known.
MODEL_TERM_MONTHS = 36
MODEL_LAST_ISSUE_DATE = "2015-12-31"


def load_raw_loans(path: Path = RAW_DATA_PATH) -> pd.DataFrame:
    """Read the raw Lending Club CSV (gzip compressed) into a DataFrame."""
    if not path.exists():
        raise FileNotFoundError(f"Raw data not found at {path}. Download it first.")
    return pd.read_csv(path, low_memory=False)


def load_clean_loans() -> pd.DataFrame:
    """Read the loans used for modeling from the clean table in PostgreSQL."""
    load_dotenv(".env")
    # SQLAlchemy needs to be told to use the psycopg (version 3) driver.
    database_url = os.environ["DATABASE_URL"].replace(
        "postgresql://", "postgresql+psycopg://", 1
    )
    engine = create_engine(database_url)

    query = f"""
        SELECT *
        FROM {CLEAN_TABLE}
        WHERE term_months = %(term)s
          AND issue_date <= %(last_date)s
    """
    params = {"term": MODEL_TERM_MONTHS, "last_date": MODEL_LAST_ISSUE_DATE}
    return pd.read_sql(query, engine, params=params, parse_dates=["issue_date", "earliest_cr_line"])
