"""Time based split, shared by every domain."""

import pandas as pd


def split_by_time(data: pd.DataFrame, date_column: str, train_end: str, valid_end: str):
    """Split rows into train, validation and test by date.

    Train is everything up to train_end. Validation is after train_end up to
    valid_end. Test is everything after valid_end. The model never trains on
    rows that are newer than the rows it is tested on.
    """
    dates = data[date_column]
    train = data[dates <= train_end]
    valid = data[(dates > train_end) & (dates <= valid_end)]
    test = data[dates > valid_end]
    return train, valid, test
