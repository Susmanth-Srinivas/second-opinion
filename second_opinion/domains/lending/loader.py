"""Loads the raw Lending Club data for the lending domain."""

from pathlib import Path

import pandas as pd

RAW_DATA_PATH = Path("data/raw/lending_club.csv")


def load_raw_loans(path: Path = RAW_DATA_PATH) -> pd.DataFrame:
    """Read the raw Lending Club CSV into a DataFrame."""
    if not path.exists():
        raise FileNotFoundError(f"Raw data not found at {path}. Download it first.")
    return pd.read_csv(path, low_memory=False)
