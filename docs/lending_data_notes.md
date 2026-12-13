# Lending data notes

What was kept, what was dropped, and why. Every number here was measured on
the real data on 2026-12-13 with the queries in `sql/lending/`.

## Source

- Kaggle dataset `wordsforthewise/lending-club`, file `accepted_2007_to_2018Q4.csv.gz`.
- 2,260,701 rows and 151 columns.
- Loans issued from June 2007 to December 2018.

## Tables

| Table | Rows | Columns | What it is |
|---|---|---|---|
| `lending_loans_raw` | 2,260,701 | 151 | Exact copy of the file. Every column is text. |
| `lending_loans_clean` | 1,319,544 | 72 | Finished individual loans with real types and the target. |

The raw table is never edited. The clean table can always be rebuilt from it
with `sql/lending/02_clean_table.sql`.

## Target

`defaulted` = 1 if `loan_status` is `Charged Off` or `Default`, and 0 if it is
`Fully Paid`.

- 262,249 of 1,319,544 loans defaulted, which is 19.87%.
- `Default` means the loan is more than 120 days late and not yet written off.
  There are only 40 such loans in the file. They are counted as bad.

## Rows dropped

| Rows | Count | Why |
|---|---|---|
| Summary lines at the end of the file | 33 | Not loans. They hold text like "Total amount funded in policy code 1". |
| Unfinished loans (Current, In Grace Period, Late) | 912,569 | The outcome is not known yet, so there is no label. |
| "Does not meet the credit policy" loans | 2,749 | Old loans approved under rules the lender stopped using. |
| Finished joint applications | 25,806 | See below. |
| **Kept** | **1,319,544** | |

33 + 912,569 + 2,749 + 25,806 + 1,319,544 = 2,260,701.

### Why joint applications are out of scope for version 1

A joint application is judged on the combined income of two people. That
combined income sits in separate columns that are 98% empty across the data.
The main income column only covers the first applicant, which gives wrong
values: among finished joint loans, 361 have an income of zero and 533 have a
debt to income ratio above 100. Individual loans have none of either.

## Columns dropped

151 raw columns become 72 in the clean table: 63 features, 1 target and
8 reference columns.

| Group | Columns | Why |
|---|---|---|
| Leakage | 38 | Only known after the loan was issued. |
| Second applicant | 16 | About 98% empty, and joint loans are out of scope. |
| Added late by the lender | 14 | 60% or more empty. They only exist for loans from December 2015 onward. |
| No useful information | 6 | Empty, constant, or free text. |
| Lender side details | 4 | Describe how the loan was funded, not the applicant. |
| Location | 1 | `zip_code`. Can stand in for protected groups. |
| Application type | 1 | Always "Individual" after the row filter. |

The full leakage list is in `second_opinion/domains/lending/features.py`.

### Leakage (38 columns)

Leakage means a column contains information from after the decision. A model
trained on it looks excellent in testing and fails in real use, because that
information does not exist when a new application arrives.

- **Payments and balances (13):** for example `total_pymnt`, `recoveries`,
  `last_pymnt_d`. A loan with recoveries has already defaulted.
- **Later credit checks (3):** `last_fico_range_high`, `last_fico_range_low`,
  `last_credit_pull_d`. These are updated after the loan is issued. The FICO
  score from application time (`fico_range_low`, `fico_range_high`) is kept.
- **Hardship plans (15)** and **debt settlements (7):** these only happen to
  borrowers who are already in trouble.

### Added late by the lender (14 columns)

Columns such as `open_acc_6m` and `all_util` are empty for every loan before
December 2015. With a time based split, the model would train on years where
they are empty and be tested on years where they are filled. They are left
out of version 1.

### No useful information (6 columns)

`member_id` (100% empty), `policy_code` (always 1), `url`, `desc` (91% empty),
`title` and `emp_title` (free text).

### Lender side details (4 columns)

`funded_amnt`, `funded_amnt_inv`, `initial_list_status`, `disbursement_method`.

## Reference columns (kept, but not features)

| Column | Why it is not a feature |
|---|---|
| `id` | Identifier. |
| `issue_date` | Used for the time based split. |
| `loan_status` | The target is made from it. |
| `grade`, `sub_grade`, `int_rate`, `installment` | The lender's own risk decision and the price that follows from it. A second opinion should not copy the first one. They are kept to compare our model against the lender later. |
| `addr_state` | Location can stand in for protected groups. Kept for fairness checks later. |

## Columns that are empty for a reason

Some kept columns are often empty, and the emptiness carries meaning. For
example `mths_since_last_delinq` (months since the last late payment) is 50%
empty among finished loans, most likely because the borrower was never late.
These are kept as they are. How to handle empty values is a day 3 decision.

## Type changes

| Raw column | Clean column | Change |
|---|---|---|
| `term` (" 36 months") | `term_months` | Integer, 36 or 60. |
| `emp_length` ("10+ years", "< 1 year") | `emp_length_years` | Integer from 0 to 10. "10+ years" becomes 10. Empty stays empty. |
| `issue_d` ("Dec-2015") | `issue_date` | Date, first day of the month. |
| `earliest_cr_line` ("Aug-2003") | `earliest_cr_line` | Date, first day of the month. |
| All numeric columns | same name | Text to double precision. |

## Open issues for day 3

1. **Recent loans are a biased sample.** Only finished loans are kept, and a
   recent loan can only be "finished" if it defaulted early or was paid off
   early. Share of all loans that are finished, by issue year: 100% for 2011
   to 2013, 89% for 2015, 68% for 2016, 38% for 2017 and 11% for 2018. The
   time based split has to account for this.
2. **One loan has a debt to income ratio of -1.** It is kept for now.
3. **Very large incomes.** The highest annual income is 10,999,200. Outliers
   are not removed here.
4. **Empty values.** 74,768 loans have no employment length.
