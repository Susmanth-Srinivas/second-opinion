"""Group based split, shared by every domain.

Used when the data has no dates and one person can appear in several rows.
"""

import pandas as pd
from sklearn.model_selection import GroupShuffleSplit


def split_by_group(data: pd.DataFrame, group_column: str, valid_share=0.15, test_share=0.15, seed=42):
    """Split rows into train, validation and test, keeping each group together.

    All rows of one group (for example one patient) land in the same part.
    Otherwise the model could be tested on a person it has already seen.
    """
    first = GroupShuffleSplit(n_splits=1, test_size=test_share, random_state=seed)
    rest_rows, test_rows = next(first.split(data, groups=data[group_column]))
    rest, test = data.iloc[rest_rows], data.iloc[test_rows]

    second = GroupShuffleSplit(n_splits=1, test_size=valid_share / (1 - test_share), random_state=seed)
    train_rows, valid_rows = next(second.split(rest, groups=rest[group_column]))
    return rest.iloc[train_rows], rest.iloc[valid_rows], test
