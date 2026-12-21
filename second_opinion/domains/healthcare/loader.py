"""Loads and cleans the hospital readmission data for the healthcare domain."""

from pathlib import Path

import pandas as pd

RAW_DATA_PATH = Path("data/raw/healthcare/diabetic_data.csv")

# Stays that ended in death or hospice care. These patients cannot come back,
# so keeping them would teach the model that very sick means low risk.
DEATH_OR_HOSPICE = [11, 13, 14, 19, 20, 21]

# The raw data uses id numbers. These turn them into a few readable groups.
ADMISSION_TYPES = {1: "emergency", 2: "urgent", 3: "planned", 7: "emergency"}
ADMISSION_SOURCES = {
    1: "referral", 2: "referral", 3: "referral",
    4: "transfer", 5: "transfer", 6: "transfer", 10: "transfer", 22: "transfer", 25: "transfer",
    7: "emergency_room",
}
DISCHARGE_PLACES = {
    1: "home",
    6: "home_with_care", 8: "home_with_care",
    2: "another_hospital", 5: "another_hospital", 9: "another_hospital", 23: "another_hospital",
    3: "nursing_or_rehab", 4: "nursing_or_rehab", 15: "nursing_or_rehab",
    22: "nursing_or_rehab", 24: "nursing_or_rehab",
    7: "left_against_advice",
}

MEDICINE_COLUMNS = [
    "metformin", "repaglinide", "nateglinide", "chlorpropamide", "glimepiride",
    "acetohexamide", "glipizide", "glyburide", "tolbutamide", "pioglitazone",
    "rosiglitazone", "acarbose", "miglitol", "troglitazone", "tolazamide",
    "examide", "citoglipton", "insulin", "glyburide-metformin", "glipizide-metformin",
    "glimepiride-pioglitazone", "metformin-rosiglitazone", "metformin-pioglitazone",
]


def group_diagnosis(code) -> str:
    """Turn an ICD-9 diagnosis code into one of nine groups.

    The groups are the ones used in the paper that published the data
    (Strack and others, 2014).
    """
    if pd.isna(code):
        return "other"
    code = str(code)
    if code.startswith("250"):
        return "diabetes"
    if code[0] in "VE":
        return "other"
    number = int(float(code))
    if 390 <= number <= 459 or number == 785:
        return "circulatory"
    if 460 <= number <= 519 or number == 786:
        return "respiratory"
    if 520 <= number <= 579 or number == 787:
        return "digestive"
    if 580 <= number <= 629 or number == 788:
        return "genitourinary"
    if 140 <= number <= 239:
        return "cancer"
    if 710 <= number <= 739:
        return "musculoskeletal"
    if 800 <= number <= 999:
        return "injury"
    return "other"


def clean_stays(raw: pd.DataFrame) -> pd.DataFrame:
    """Turn the raw file into the columns listed in features.py."""
    raw = raw[~raw["discharge_disposition_id"].isin(DEATH_OR_HOSPICE)]

    stays = pd.DataFrame(index=raw.index)
    stays["stay_id"] = raw["encounter_id"]
    stays["patient_id"] = raw["patient_nbr"]   # only used to split the data

    # Age comes as text like "[70-80)". Keep the start of the group.
    stays["age"] = raw["age"].str.extract(r"\[(\d+)-")[0].astype(int)
    stays["days_in_hospital"] = raw["time_in_hospital"]
    stays["lab_tests"] = raw["num_lab_procedures"]
    stays["procedures"] = raw["num_procedures"]
    stays["medicines"] = raw["num_medications"]
    stays["diagnoses"] = raw["number_diagnoses"]
    stays["outpatient_visits_last_year"] = raw["number_outpatient"]
    stays["emergency_visits_last_year"] = raw["number_emergency"]
    stays["inpatient_stays_last_year"] = raw["number_inpatient"]
    stays["diabetes_medicines"] = (raw[MEDICINE_COLUMNS] != "No").sum(axis=1)
    stays["medicine_changed"] = (raw["change"] == "Ch").astype(int)
    stays["on_diabetes_medicine"] = (raw["diabetesMed"] == "Yes").astype(int)

    stays["admission_type"] = raw["admission_type_id"].map(ADMISSION_TYPES).fillna("other")
    stays["admission_source"] = raw["admission_source_id"].map(ADMISSION_SOURCES).fillna("other")
    stays["discharge_to"] = raw["discharge_disposition_id"].map(DISCHARGE_PLACES).fillna("other")
    stays["main_diagnosis"] = raw["diag_1"].map(group_diagnosis)
    stays["blood_sugar_test"] = raw["A1Cresult"].map(
        {"Norm": "normal", ">7": "above_7", ">8": "above_8"}
    ).fillna("not_measured")
    stays["glucose_test"] = raw["max_glu_serum"].map(
        {"Norm": "normal", ">200": "above_200", ">300": "above_300"}
    ).fillna("not_measured")
    stays["insulin"] = raw["insulin"].map(
        {"No": "none", "Steady": "steady", "Up": "raised", "Down": "lowered"}
    )

    stays["readmitted_30_days"] = (raw["readmitted"] == "<30").astype(int)
    return stays.reset_index(drop=True)


def load_stays(path: Path = RAW_DATA_PATH) -> pd.DataFrame:
    """Read the raw file and return the cleaned hospital stays."""
    if not path.exists():
        raise FileNotFoundError(f"Raw data not found at {path}. Run the download first.")
    # The file writes an empty value as a question mark.
    raw = pd.read_csv(path, na_values="?", low_memory=False)
    return clean_stays(raw)
