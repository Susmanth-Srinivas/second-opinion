"""Downloads the raw Lending Club accepted loans file from Kaggle.

Run from the project root:
    python -m second_opinion.domains.lending.download

Needs KAGGLE_API_TOKEN in the .env file.
"""

import shutil
from pathlib import Path

import kagglehub
from dotenv import load_dotenv

DATASET = "wordsforthewise/lending-club"
FILE_NAME = "accepted_2007_to_2018Q4.csv.gz"
RAW_DIR = Path("data/raw")


def download_raw_loans() -> Path:
    """Download the file into data/raw and return its path."""
    load_dotenv(".env")
    cached_path = kagglehub.dataset_download(DATASET, path=FILE_NAME)

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    target = RAW_DIR / FILE_NAME
    shutil.copy2(cached_path, target)
    return target


if __name__ == "__main__":
    path = download_raw_loans()
    size_mb = path.stat().st_size / 1_000_000
    print(f"Saved {path} ({size_mb:.0f} MB)")
