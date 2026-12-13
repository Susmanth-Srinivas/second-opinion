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
