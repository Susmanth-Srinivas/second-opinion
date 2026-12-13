"""Checks on the lending column lists. These need no database."""

from second_opinion.domains.lending import features


def test_target_is_not_a_feature():
    assert features.TARGET not in features.FEATURES


def test_no_leakage_columns_in_features():
    leaked = set(features.FEATURES) & set(features.LEAKAGE_COLUMNS)
    assert leaked == set()


def test_no_location_columns_in_features():
    proxies = set(features.FEATURES) & set(features.PROXY_COLUMNS)
    assert proxies == set()


def test_no_reference_columns_in_features():
    overlap = set(features.FEATURES) & set(features.REFERENCE_COLUMNS)
    assert overlap == set()


def test_feature_names_are_unique():
    assert len(features.FEATURES) == len(set(features.FEATURES))


def make_loans():
    import pandas as pd

    return pd.DataFrame(
        {
            "issue_date": pd.to_datetime(["2015-01-01", "2015-01-01"]),
            "earliest_cr_line": pd.to_datetime(["2005-01-01", "2010-01-01"]),
            "fico_range_low": [675.0, 700.0],
            "fico_range_high": [679.0, 704.0],
            "loan_amnt": [10000.0, 5000.0],
            "annual_inc": [50000.0, 0.0],
            "dti": [15.0, -1.0],
        }
    )


def test_engineered_features_are_calculated():
    loans = features.add_engineered_features(make_loans())
    assert round(loans["credit_history_years"][0]) == 10
    assert loans["fico_score"][0] == 677.0
    assert loans["loan_to_income"][0] == 0.2


def test_bad_values_become_empty():
    loans = features.add_engineered_features(make_loans())
    assert loans["loan_to_income"].isna()[1]  # income of 0
    assert loans["dti"].isna()[1]             # negative dti


def test_engineering_does_not_change_the_input():
    original = make_loans()
    features.add_engineered_features(original)
    assert "fico_score" not in original.columns
    assert original["dti"][1] == -1.0


def test_model_features_are_safe():
    numeric, categorical = features.get_model_features()
    model_columns = set(numeric + categorical)
    blocked = set(features.LEAKAGE_COLUMNS + features.REFERENCE_COLUMNS + features.PROXY_COLUMNS)
    assert model_columns & blocked == set()
    assert features.TARGET not in model_columns


def test_every_model_feature_has_a_plain_language_label():
    from second_opinion.domains.lending import reason_codes

    numeric, categorical = features.get_model_features()
    missing = set(numeric + categorical) - set(reason_codes.FEATURE_LABELS)
    assert missing == set()


def test_reasons_are_worded_by_comparison_with_typical():
    from second_opinion.domains.lending.reason_codes import make_reason

    assert make_reason("dti", 30.0, 16.0) == "Debt to income ratio is higher than typical"
    assert make_reason("fico_score", 650.0, 690.0) == "Credit score is lower than typical"
    assert make_reason("dti", float("nan"), 16.0) == "Debt to income ratio is not on record"
    assert make_reason("purpose", "car") == "Loan purpose: car"


def test_reason_for_a_value_equal_to_typical():
    from second_opinion.domains.lending.reason_codes import make_reason

    assert make_reason("pct_tl_nvr_dlq", 100.0, 100.0) == "Share of accounts never paid late is at the typical level"
