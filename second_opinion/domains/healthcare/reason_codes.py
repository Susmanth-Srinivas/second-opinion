"""Plain language names for the healthcare features.

Used to turn a SHAP result like ("inpatient_stays_last_year", 0.4) into a
sentence a person can read.
"""

import pandas as pd

FEATURE_LABELS = {
    "age_group_middle": "Age",
    "days_in_hospital": "Days in hospital",
    "lab_tests": "Number of lab tests during the stay",
    "procedures": "Number of procedures during the stay",
    "medicines": "Number of different medicines during the stay",
    "diagnoses": "Number of diagnoses on record",
    "outpatient_visits_last_year": "Outpatient visits in the last year",
    "emergency_visits_last_year": "Emergency visits in the last year",
    "inpatient_stays_last_year": "Hospital stays in the last year",
    "hospital_contacts_last_year": "Contacts with a hospital in the last year",
    "diabetes_medicines": "Number of diabetes medicines",
    "medicine_changed": "Diabetes medicine changed during the stay",
    "on_diabetes_medicine": "Diabetes medicine prescribed",
    "admission_type": "Type of admission",
    "admission_source": "Where the patient was admitted from",
    "discharge_to": "Where the patient goes after discharge",
    "main_diagnosis": "Main diagnosis",
    "blood_sugar_test": "Long term blood sugar test (HbA1c)",
    "glucose_test": "Glucose test",
    "insulin": "Insulin",
}

# Features that are 1 for yes and 0 for no.
YES_NO_FEATURES = ["medicine_changed", "on_diabetes_medicine"]


def make_reason(feature: str, value, typical_value=None) -> str:
    """Write one reason as a sentence.

    For a number, the value is compared with the typical (median) value in the
    training data. For a text feature, the value itself is shown.
    """
    label = FEATURE_LABELS[feature]

    if pd.isna(value):
        return f"{label} is not on record"
    if feature in YES_NO_FEATURES:
        return f"{label}: {'yes' if value else 'no'}"
    if typical_value is None:
        return f"{label}: {str(value).replace('_', ' ')}"
    if value > typical_value:
        return f"{label} is higher than typical"
    if value < typical_value:
        return f"{label} is lower than typical"
    return f"{label} is at the typical level"
