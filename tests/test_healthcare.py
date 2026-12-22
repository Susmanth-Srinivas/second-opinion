"""Checks on the healthcare domain: cleaning, features, decisions and the endpoint."""

import json
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from second_opinion.api import audit
from second_opinion.api.main import app
from second_opinion.domains.healthcare import decision, features, loader, reason_codes
from second_opinion.domains.healthcare.schema import DischargeCase
from second_opinion.features.split_groups import split_by_group

EXAMPLE = json.loads(Path("examples/healthcare_discharge.json").read_text())


def make_raw_stay(**changes) -> dict:
    """One row shaped like the raw file."""
    stay = {
        "encounter_id": 1, "patient_nbr": 10, "race": "Caucasian", "gender": "Female",
        "age": "[70-80)", "admission_type_id": 1, "discharge_disposition_id": 1,
        "admission_source_id": 7, "time_in_hospital": 3, "payer_code": "MC",
        "num_lab_procedures": 40, "num_procedures": 1, "num_medications": 12,
        "number_outpatient": 0, "number_emergency": 1, "number_inpatient": 2,
        "diag_1": "428", "number_diagnoses": 8, "max_glu_serum": None, "A1Cresult": ">8",
        "change": "Ch", "diabetesMed": "Yes", "readmitted": "<30",
    }
    for name in loader.MEDICINE_COLUMNS:
        stay[name] = "No"
    stay["insulin"] = "Up"
    stay["metformin"] = "Steady"
    stay.update(changes)
    return stay


def test_cleaning_makes_readable_columns():
    stay = loader.clean_stays(pd.DataFrame([make_raw_stay()])).iloc[0]
    assert stay["age"] == 70
    assert stay["admission_type"] == "emergency"
    assert stay["admission_source"] == "emergency_room"
    assert stay["discharge_to"] == "home"
    assert stay["main_diagnosis"] == "circulatory"
    assert stay["blood_sugar_test"] == "above_8"
    assert stay["glucose_test"] == "not_measured"
    assert stay["insulin"] == "raised"
    assert stay["diabetes_medicines"] == 2
    assert stay["medicine_changed"] == 1
    assert stay["readmitted_30_days"] == 1


def test_only_a_return_within_30_days_counts():
    raw = pd.DataFrame([make_raw_stay(readmitted=">30"), make_raw_stay(readmitted="NO")])
    assert loader.clean_stays(raw)["readmitted_30_days"].tolist() == [0, 0]


def test_deaths_and_hospice_are_left_out():
    raw = pd.DataFrame([make_raw_stay(discharge_disposition_id=11), make_raw_stay(discharge_disposition_id=13)])
    assert loader.clean_stays(raw).empty


@pytest.mark.parametrize(
    "code, group",
    [("250.83", "diabetes"), ("428", "circulatory"), ("486", "respiratory"), ("V57", "other"),
     ("E909", "other"), ("820", "injury"), ("162", "cancer"), (None, "other")],
)
def test_diagnosis_codes_are_grouped(code, group):
    assert loader.group_diagnosis(code) == group


def test_protected_columns_are_not_model_features():
    numeric, categorical = features.get_model_features()
    for name in ("race", "gender", "payer_code", "patient_id"):
        assert name not in numeric + categorical
    cleaned = loader.clean_stays(pd.DataFrame([make_raw_stay()]))
    assert "race" not in cleaned.columns and "gender" not in cleaned.columns


def test_age_is_moved_to_the_middle_of_its_group():
    stays = loader.clean_stays(pd.DataFrame([make_raw_stay()]))
    assert features.add_engineered_features(stays)["age_group_middle"].iloc[0] == 75
    case = pd.DataFrame([DischargeCase(**EXAMPLE).to_case()])   # age 72
    assert features.add_engineered_features(case)["age_group_middle"].iloc[0] == 75


def test_every_model_feature_has_a_label():
    numeric, categorical = features.get_model_features()
    assert set(numeric + categorical) <= set(reason_codes.FEATURE_LABELS)


def test_reasons_read_as_sentences():
    make = reason_codes.make_reason
    assert make("inpatient_stays_last_year", 3, 0) == "Hospital stays in the last year is higher than typical"
    assert make("discharge_to", "home_with_care") == "Where the patient goes after discharge: home with care"
    assert make("medicine_changed", 1, 0) == "Diabetes medicine changed during the stay: yes"


def test_decision_follows_the_score():
    assert decision.make_decision(0.05) == "standard_discharge"
    assert decision.make_decision(0.08) == "review"
    assert decision.make_decision(0.20) == "follow_up"


def test_a_patient_is_never_in_two_parts_of_the_split():
    data = pd.DataFrame({"patient_id": [n // 3 for n in range(300)], "value": range(300)})
    train, valid, test = split_by_group(data, "patient_id")
    assert len(train) + len(valid) + len(test) == 300
    assert not set(train["patient_id"]) & set(test["patient_id"])
    assert not set(train["patient_id"]) & set(valid["patient_id"])
    assert not set(valid["patient_id"]) & set(test["patient_id"])


def test_unknown_fields_are_rejected():
    with pytest.raises(ValidationError):
        DischargeCase(**EXAMPLE, race="Caucasian")
    with pytest.raises(ValidationError):
        DischargeCase(**{**EXAMPLE, "days_in_hospital": 40})


class FakeScorer:
    """Stands in for the real model. Always returns the score it was given."""

    model_version = "test"

    def __init__(self, score):
        self.fixed_score = score

    def score(self, case):
        reason = {
            "feature": "inpatient_stays_last_year",
            "reason": "Hospital stays in the last year is higher than typical",
            "value": 3,
            "typical_value": 0,
            "impact": 0.5,
        }
        return {"score": self.fixed_score, "reasons": [reason]}


@pytest.fixture
def logged(monkeypatch):
    rows = []

    def fake_log_decision(database_url, **row):
        rows.append(row)
        return len(rows)

    monkeypatch.setattr(audit, "log_decision", fake_log_decision)
    return rows


def test_endpoint_scores_decides_and_logs(logged):
    app.state.database_url = "not-used"
    app.state.healthcare_scorer = FakeScorer(score=0.25)
    response = TestClient(app).post("/healthcare/score", json=EXAMPLE)

    assert response.status_code == 200
    assert response.json()["decision"] == "follow_up"
    assert logged[0]["domain"] == "healthcare"
    assert logged[0]["request"]["age"] == 72


def test_endpoint_says_so_when_the_model_is_missing(logged):
    app.state.healthcare_scorer = None
    assert TestClient(app).post("/healthcare/score", json=EXAMPLE).status_code == 503


def test_endpoint_needs_the_key(monkeypatch):
    monkeypatch.setenv("API_KEY", "the-right-key")
    assert TestClient(app).post("/healthcare/score", json=EXAMPLE).status_code == 401


# ---------------------------------------------------------------------------
# The review agent for healthcare
# ---------------------------------------------------------------------------

from second_opinion.agent.graph import build_graph  # noqa: E402
from second_opinion.domains.healthcare import protected_terms, review  # noqa: E402
from tests.test_agent import GOOD, PASSAGES, FakeModel  # noqa: E402

STAYS_REASON = {
    "feature": "inpatient_stays_last_year",
    "reason": "Hospital stays in the last year is higher than typical",
}
AGE_REASON = {"feature": "age_group_middle", "reason": "Age is higher than typical"}


def failed_checks(decision, reasons):
    return [check["name"] for check in review.run_checks(decision, reasons) if not check["passed"]]


def test_checks_pass_for_an_ordinary_case():
    assert failed_checks("follow_up", [STAYS_REASON]) == []
    assert failed_checks("standard_discharge", []) == []


def test_age_as_a_main_factor_fails_a_check():
    assert failed_checks("review", [STAYS_REASON, AGE_REASON]) == ["Age is not one of the main factors"]


def test_a_reason_the_model_did_not_score_fails_a_check():
    made_up = {"feature": "race", "reason": "Race"}
    assert failed_checks("review", [made_up]) == [
        "Every reason is a factor the model really scored",
        "No reason names a protected characteristic",
    ]


def test_every_decision_has_questions_to_look_up():
    assert set(review.RULE_QUESTIONS) == {decision.STANDARD, decision.REVIEW, decision.FOLLOW_UP}


def test_healthcare_word_list_allows_age_but_not_sex_or_insurer():
    assert protected_terms.find_protected_terms("Age is higher than typical") == []
    assert protected_terms.find_protected_terms("She is a female patient on Medicaid") == [
        "sex", "insurance or income",
    ]


def run_graph(model_decision):
    graph = build_graph(
        model=FakeModel(GOOD),
        instructions="Review the case.",
        score_case=lambda application: {"score": 0.1, "decision": model_decision, "reasons": [STAYS_REASON]},
        find_rules=lambda decision, reasons: PASSAGES,
        run_checks=review.run_checks,
        find_protected_terms=protected_terms.find_protected_terms,
        routine_decision=decision.STANDARD,
    )
    return graph.invoke({"application": EXAMPLE})


def test_only_a_standard_discharge_goes_through_without_a_person():
    assert run_graph("standard_discharge")["needs_human"] is False
    assert run_graph("review")["needs_human"] is True
    assert run_graph("follow_up")["human_reasons"] == ["The decision is follow_up"]


def test_review_endpoint_says_so_without_the_agent():
    app.state.healthcare_review_graph = None
    assert TestClient(app).post("/healthcare/reviews", json=EXAMPLE).status_code == 503
