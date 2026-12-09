"""Basic check that the package and the lending domain import."""


def test_lending_domain_imports():
    from second_opinion.domains.lending import features, loader

    assert hasattr(loader, "load_raw_loans")
    assert isinstance(features.FEATURES, list)
