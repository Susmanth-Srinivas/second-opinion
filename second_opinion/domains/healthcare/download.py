"""Downloads the hospital readmission data from the UCI repository.

Run from the project root:
    python -m second_opinion.domains.healthcare.download

The data is "Diabetes 130-US Hospitals for Years 1999-2008" (Clore, Cios,
DeShazo and Strack, 2014), licensed CC BY 4.0. It was de-identified before
it was published and holds no names, dates or addresses.
"""

import urllib.request
import zipfile
from pathlib import Path

URL = "https://archive.ics.uci.edu/static/public/296/diabetes+130-us+hospitals+for+years+1999-2008.zip"
RAW_DIR = Path("data/raw/healthcare")


def download_raw_stays() -> Path:
    """Download and unpack the files into data/raw/healthcare."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    zip_path = RAW_DIR / "diabetes_130.zip"
    urllib.request.urlretrieve(URL, zip_path)
    with zipfile.ZipFile(zip_path) as archive:
        archive.extractall(RAW_DIR)
    return RAW_DIR / "diabetic_data.csv"


if __name__ == "__main__":
    path = download_raw_stays()
    size_mb = path.stat().st_size / 1_000_000
    print(f"Saved {path} ({size_mb:.0f} MB)")
