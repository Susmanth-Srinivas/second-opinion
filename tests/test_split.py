"""Checks on the time based split."""

import pandas as pd

from second_opinion.features.split import split_by_time


def make_rows():
    dates = pd.to_datetime(["2013-06-01", "2013-12-01", "2014-01-01", "2014-12-01", "2015-01-01"])
    return pd.DataFrame({"issue_date": dates, "value": range(5)})


def test_every_row_lands_in_exactly_one_part():
    train, valid, test = split_by_time(make_rows(), "issue_date", "2013-12-31", "2014-12-31")
    assert len(train) + len(valid) + len(test) == 5
    assert (len(train), len(valid), len(test)) == (2, 2, 1)


def test_parts_do_not_overlap_in_time():
    train, valid, test = split_by_time(make_rows(), "issue_date", "2013-12-31", "2014-12-31")
    assert train["issue_date"].max() < valid["issue_date"].min()
    assert valid["issue_date"].max() < test["issue_date"].min()
