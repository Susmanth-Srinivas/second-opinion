"""Loads the raw Lending Club data for the lending domain."""

from pathlib import Path

import pandas as pd

RAW_DATA_PATH = Path("data/raw/accepted_2007_to_2018Q4.csv.gz")


def load_raw_loans(path: Path = RAW_DATA_PATH) -> pd.DataFrame:
    """Read the raw Lending Club CSV (gzip compressed) into a DataFrame."""
    if not path.exists():
        raise FileNotFoundError(f"Raw data not found at {path}. Download it first.")
    return pd.read_csv(path, low_memory=False)
