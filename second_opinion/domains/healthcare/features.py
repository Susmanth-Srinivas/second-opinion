"""Column lists for the healthcare domain (hospital readmission).

One row is one hospital stay of a patient with diabetes. The reasons behind
each list are in docs/healthcare_notes.md.
"""

# Column we are trying to predict. 1 = back in hospital within 30 days.
TARGET = "readmitted_30_days"

# Columns the model is allowed to use. All are known on the day of discharge.
NUMERIC_FEATURES = [
    "age",                      # replaced by age_group_middle, see below
    "days_in_hospital",
    "lab_tests",
    "procedures",
    "medicines",
    "diagnoses",
    "outpatient_visits_last_year",
    "emergency_visits_last_year",
    "inpatient_stays_last_year",
    "diabetes_medicines",
    "medicine_changed",         # 1 if a diabetes medicine was changed during the stay
    "on_diabetes_medicine",     # 1 if any diabetes medicine was prescribed
]

CATEGORICAL_FEATURES = [
    "admission_type",
    "admission_source",
    "discharge_to",
    "main_diagnosis",
    "blood_sugar_test",   # the HbA1c test, a 3 month average of blood sugar
    "glucose_test",
    "insulin",
]

# New columns made by add_engineered_features().
ENGINEERED_FEATURES = ["age_group_middle", "hospital_contacts_last_year"]

# Columns that do not go into the model as they are.
REPLACED_FEATURES = ["age"]

# Columns of the raw data the model must not use.
EXCLUDED_COLUMNS = [
    "race",          # protected
    "gender",        # protected
    "payer_code",    # the insurer, which can stand in for income
    "weight",        # empty for 97% of stays
    "medical_specialty",  # empty for 49% of stays
]


def add_engineered_features(stays):
    """Return a copy of the stays with the engineered columns added."""
    stays = stays.copy()

    # The data only gives age in 10 year groups, such as 70 to 80. So an
    # exact age is moved to the middle of its group, here 75.
    stays["age_group_middle"] = (stays["age"] // 10) * 10 + 5

    # All contacts with a hospital in the year before this stay.
    stays["hospital_contacts_last_year"] = (
        stays["outpatient_visits_last_year"]
        + stays["emergency_visits_last_year"]
        + stays["inpatient_stays_last_year"]
    )
    return stays


def get_model_features():
    """Return the numeric and categorical column names the model uses."""
    numeric = [
        name
        for name in NUMERIC_FEATURES + ENGINEERED_FEATURES
        if name not in REPLACED_FEATURES
    ]
    return numeric, list(CATEGORICAL_FEATURES)
