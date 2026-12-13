"""Model building, shared by every domain.

Two models are trained on the same features:
  1. Logistic regression, a simple baseline.
  2. XGBoost, the main model.

A domain supplies the data and the column names. Nothing in this file knows
about lending.
"""

from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from xgboost import XGBClassifier


def build_baseline(numeric_features, categorical_features) -> Pipeline:
    """Logistic regression with the preparation it needs.

    Logistic regression cannot handle empty values or text, and works best
    when numbers are on a similar scale. So empty numbers are filled with the
    median (plus a flag saying the value was empty), numbers are scaled, and
    text columns are one-hot encoded.
    """
    numeric_steps = Pipeline(
        [
            ("fill_empty", SimpleImputer(strategy="median", add_indicator=True)),
            ("scale", StandardScaler()),
        ]
    )
    prepare = ColumnTransformer(
        [
            ("numeric", numeric_steps, numeric_features),
            ("categorical", OneHotEncoder(handle_unknown="ignore"), categorical_features),
        ]
    )
    return Pipeline(
        [
            ("prepare", prepare),
            ("model", LogisticRegression(max_iter=1000)),
        ]
    )


def build_xgboost(numeric_features, categorical_features) -> Pipeline:
    """XGBoost with one-hot encoded text columns.

    XGBoost handles empty numbers by itself, so they are passed through
    untouched. Trees do not care about scale, so there is no scaling.
    """
    prepare = ColumnTransformer(
        [
            ("numeric", "passthrough", numeric_features),
            ("categorical", OneHotEncoder(handle_unknown="ignore"), categorical_features),
        ]
    )
    model = XGBClassifier(
        n_estimators=2000,          # upper limit, early stopping picks the real number
        learning_rate=0.05,
        max_depth=4,
        subsample=0.8,
        colsample_bytree=0.8,
        tree_method="hist",
        eval_metric="auc",
        early_stopping_rounds=50,
        random_state=42,
    )
    return Pipeline([("prepare", prepare), ("model", model)])


def fit_xgboost(pipeline: Pipeline, train_x, train_y, valid_x, valid_y) -> Pipeline:
    """Fit the XGBoost pipeline, using the validation set for early stopping.

    Early stopping keeps adding trees until the validation AUC stops
    improving for 50 rounds, then keeps the best number of trees.
    """
    prepare = pipeline.named_steps["prepare"]
    model = pipeline.named_steps["model"]

    train_prepared = prepare.fit_transform(train_x)
    valid_prepared = prepare.transform(valid_x)
    model.fit(train_prepared, train_y, eval_set=[(valid_prepared, valid_y)], verbose=False)
    return pipeline


def get_auc(pipeline: Pipeline, x, y) -> float:
    """AUC of the model's predicted probability of the positive class."""
    scores = pipeline.predict_proba(x)[:, 1]
    return float(roc_auc_score(y, scores))
