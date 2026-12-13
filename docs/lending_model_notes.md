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

## Reasons for a score (day 4)

Every score comes with the top three reasons that pushed the risk up.

How it works:

1. **SHAP** splits one prediction into a contribution per feature. A positive
   contribution pushed the risk up, a negative one pushed it down. The
   contributions plus a base value add up exactly to the model's raw output.
   A test checks this.
2. A text feature such as `purpose` is spread over several one-hot columns.
   Their contributions are added up, so each feature gets one number.
3. The three features with the largest positive contribution become the
   reasons.
4. Each reason is worded by comparing the applicant's value with the typical
   value, which is the median in the training data. For example: "Debt to
   income ratio is higher than typical".

Example from a real 2015 loan with a score of 0.554:

| Reason | Value | Typical |
|---|---|---|
| Loan purpose: small_business | small_business | |
| Months since the oldest installment account was opened is higher than typical | 415 | 126 |
| Loan amount compared to yearly income is higher than typical | 0.36 | 0.18 |

Limits to keep in mind:

- The reasons describe what the model did. They are not proof of what causes
  a default. Some look odd, like the second one above.
- For a very low risk loan the three "reasons" are tiny effects and can sound
  strange. Reasons matter most for the risky loans a person will review.
- "Typical" is the median of loans from 2007 to 2013.

The saved model file holds the fitted pipeline, the feature names and the
typical values. It is stored locally in `models/` (ignored by Git) and in S3.

## From score to decision (day 5)

The API turns the score into one of three decisions:

| Decision | Score | Share of 2014 loans | Defaulted |
|---|---|---|---|
| approve | below 0.15 | 66.8% | 9.2% |
| review (a person looks at it) | 0.15 to below 0.30 | 29.0% | 21.4% |
| decline | 0.30 and above | 4.2% | 33.1% |

The cut-offs were picked on the 2014 validation loans, never on the test
year. They are a business choice and live in
`second_opinion/domains/lending/decision.py`. Moving them trades the amount
of human review against the risk that is let through.

Keep in mind that every loan in this data was approved by the lender. The
decision here is a second opinion on those loans.

### Do the scores match reality?

On the 2014 validation loans, the average score in each band is close to the
share that really defaulted:

| Score band | Loans | Average score | Really defaulted |
|---|---|---|---|
| 0 to 0.05 | 20,512 | 3.4% | 3.5% |
| 0.05 to 0.10 | 47,826 | 7.5% | 8.1% |
| 0.10 to 0.15 | 40,210 | 12.4% | 13.4% |
| 0.15 to 0.20 | 25,577 | 17.3% | 18.9% |
| 0.20 to 0.25 | 14,231 | 22.3% | 22.9% |
| 0.25 to 0.30 | 7,364 | 27.2% | 27.3% |
| 0.30 to 0.40 | 5,431 | 33.8% | 32.2% |
| above 0.40 | 1,419 | 45.9% | 36.4% |

So a score of 0.20 does mean roughly a 20% chance of default, except at the
very top, where the model is too pessimistic. This is a first look, not a
full calibration study.

### What the API requires

18 fields are required and 46 may be left empty.

A field is required when it was never empty in the training data. The model
has no idea what an empty value there means. This was found by testing: the
same real loan scored 0.554 with all its data, but 0.7795 when everything
except ten basic fields was removed. After the eight never-empty credit
fields were made required, the same loan with only required fields scores
0.4234. Scores are most reliable when the full credit history is sent.

Fields that the API does not know are rejected. This keeps location data
such as zip code or state from reaching the model.

### Audit trail

Every scored application is written to the `decisions` table in PostgreSQL:
time, domain, model version, score, decision, reasons and the full request.
An application that fails validation is not scored and not logged.

## Not done yet

- No tuning of XGBoost settings.
- Only a first look at how well the scores match real default rates. No full
  calibration study.
- No fairness checks.
- 60 month loans and joint applications are not covered.
