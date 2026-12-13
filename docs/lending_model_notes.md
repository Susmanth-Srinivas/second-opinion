# Lending model notes

Decisions and results for the first models. Every number here comes from a
real run on 2026-12-13. The machine readable copy is in
`reports/lending_metrics.json`.

## Which loans are modeled

Version 1 models **36 month individual loans issued from 2007 to 2015**:
618,345 loans.

A loan can only be used once its outcome is known. The data ends in early
2019. Share of loans that had finished, by issue year:

| Issue year | 36 month loans | 60 month loans |
|---|---|---|
| 2013 | 100% | 100% |
| 2014 | 100% | 82.9% |
| 2015 | 99.9% | 67.1% |
| 2016 | 71.9% | 55.0% |
| 2017 | 40.6% | 34.2% |

A 60 month loan from 2015 can only be finished if it defaulted or was paid
off early. Training on those would teach the model a distorted picture. So
version 1 does not score 60 month loans.

## Time based split

| Part | Issue years | Loans | Default rate |
|---|---|---|---|
| Train | 2007 to 2013 | 172,988 | 12.43% |
| Validation | 2014 | 162,570 | 13.73% |
| Test | 2015 | 282,787 | 14.88% |

The model trains on older loans and is tested on newer ones, the way it would
be used in real life. A random split would let it learn from loans issued
after the ones it is tested on.

- **Validation** is used for early stopping and for choices between options.
- **Test** is only used to report the final number. No choice was made by
  looking at it.

## Features

62 model inputs: 59 numbers and 3 text columns (`purpose`, `home_ownership`,
`verification_status`).

Three are engineered:

| Feature | How it is made |
|---|---|
| `credit_history_years` | Years between the first credit line and the loan issue date. |
| `fico_score` | Middle of the FICO range given in the data. |
| `loan_to_income` | Loan amount divided by yearly income. |

A negative debt to income ratio is treated as empty.

## Models

| Model | Preparation |
|---|---|
| Logistic regression (baseline) | Empty numbers filled with the median plus a flag, numbers scaled, text one-hot encoded. |
| XGBoost | Text one-hot encoded. Empty numbers left as they are, since XGBoost handles them. |

XGBoost settings: learning rate 0.05, tree depth 4, 80% of rows and 80% of
columns per tree, early stopping after 50 rounds without improvement on the
validation year. It stopped at 550 trees. No other tuning was done.

## Results

AUC, where 0.5 is random guessing and 1.0 is perfect ranking.

| | Validation (2014) | Test (2015) |
|---|---|---|
| Logistic regression | 0.6695 | 0.6755 |
| XGBoost | 0.6835 | 0.6869 |
| Reference: lender's interest rate | 0.6577 | 0.6784 |

How to read this:

- XGBoost beats the baseline by 0.0114 AUC on the test year. That is a small
  gain.
- The last row is not a model of ours. It shows how well the lender's own
  interest rate ranks the same loans. Our XGBoost model, which never sees the
  interest rate or grade, ranks the test year slightly better (0.6869 against
  0.6784).
- An AUC near 0.69 is modest. One likely reason, which was not tested here:
  these are loans the lender already approved, so the obvious bad risks were
  rejected before they reached this data.
- The XGBoost validation number is slightly flattering, because early stopping
  used the validation year. The test number is the honest one.

## Check: does the training window matter?

Many credit history columns are empty for every loan before 2012 and are only
fully filled from October 2012. In the training years, 30% of rows have them
empty. In validation and test, almost none do.

To see if that hurts, both models were also trained on October 2012 to
December 2013 only (115,603 loans) and compared on the validation year:

| Training window | Logistic regression | XGBoost |
|---|---|---|
| 2007 to 2013 (172,988 loans) | 0.6695 | 0.6835 |
| October 2012 to 2013 (115,603 loans) | 0.6714 | 0.6828 |

The difference is too small to matter, so the full window is kept.

## Not done yet

- No tuning of XGBoost settings.
- No check of how well the predicted probabilities match real default rates
  (calibration).
- No fairness checks.
- 60 month loans and joint applications are not covered.
