"""The shape of a discharge case sent to the API, with validation rules."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

AdmissionType = Literal["emergency", "urgent", "planned", "other"]
AdmissionSource = Literal["emergency_room", "referral", "transfer", "other"]
DischargeTo = Literal[
    "home", "home_with_care", "another_hospital", "nursing_or_rehab",
    "left_against_advice", "other",
]
Diagnosis = Literal[
    "circulatory", "respiratory", "digestive", "diabetes", "injury",
    "musculoskeletal", "genitourinary", "cancer", "other",
]
BloodSugarTest = Literal["not_measured", "normal", "above_7", "above_8"]
GlucoseTest = Literal["not_measured", "normal", "above_200", "above_300"]
Insulin = Literal["none", "steady", "raised", "lowered"]


class DischargeCase(BaseModel):
    # Unknown fields are rejected. This keeps things like a name, race or
    # insurer from being sent to the model by accident.
    model_config = ConfigDict(extra="forbid")

    # The patient
    age: int = Field(ge=0, le=99, description="Age in years")

    # This hospital stay
    admission_type: AdmissionType
    admission_source: AdmissionSource
    days_in_hospital: int = Field(ge=1, le=14, description="The model was trained on stays of 1 to 14 days")
    main_diagnosis: Diagnosis
    diagnoses: int = Field(ge=1, le=16, description="Number of diagnoses on record")
    lab_tests: int = Field(ge=0, le=150)
    procedures: int = Field(ge=0, le=6)
    medicines: int = Field(ge=0, le=100, description="Number of different medicines given")
    discharge_to: DischargeTo

    # Diabetes care during the stay
    blood_sugar_test: BloodSugarTest = Field(description="Result of the HbA1c test")
    glucose_test: GlucoseTest
    insulin: Insulin
    diabetes_medicines: int = Field(ge=0, le=23)
    medicine_changed: bool
    on_diabetes_medicine: bool

    # The year before this stay
    outpatient_visits_last_year: int = Field(ge=0, le=50)
    emergency_visits_last_year: int = Field(ge=0, le=80)
    inpatient_stays_last_year: int = Field(ge=0, le=25)

    def to_case(self) -> dict:
        """Return the case in the form the scorer expects."""
        case = self.model_dump()
        # The model takes yes and no as 1 and 0.
        case["medicine_changed"] = int(case["medicine_changed"])
        case["on_diabetes_medicine"] = int(case["on_diabetes_medicine"])
        return case
