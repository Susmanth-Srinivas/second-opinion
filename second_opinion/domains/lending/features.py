"""Column lists for the lending domain.

These match the table lending_loans_clean, built by sql/lending/02_clean_table.sql.
The reasons behind each list are in docs/lending_data_notes.md.
"""

# Column we are trying to predict. 1 = charged off or defaulted, 0 = fully paid.
TARGET = "defaulted"

# Columns the model is allowed to use. All of them are known at application time.
FEATURES = [
    # The loan request
    "loan_amnt",
    "term_months",
    "purpose",
    # The applicant
    "emp_length_years",
    "home_ownership",
    "annual_inc",
    "verification_status",
    "dti",
    # Credit history at the time of application
    "earliest_cr_line",  # a date, turned into length of credit history on day 3
    "fico_range_low",
    "fico_range_high",
    "delinq_2yrs",
    "inq_last_6mths",
    "mths_since_last_delinq",
    "mths_since_last_record",
    "mths_since_last_major_derog",
    "open_acc",
    "pub_rec",
    "revol_bal",
    "revol_util",
    "total_acc",
    "collections_12_mths_ex_med",
    "acc_now_delinq",
    "tot_coll_amt",
    "tot_cur_bal",
    "total_rev_hi_lim",
    "acc_open_past_24mths",
    "avg_cur_bal",
    "bc_open_to_buy",
    "bc_util",
    "chargeoff_within_12_mths",
    "delinq_amnt",
    "mo_sin_old_il_acct",
    "mo_sin_old_rev_tl_op",
    "mo_sin_rcnt_rev_tl_op",
    "mo_sin_rcnt_tl",
    "mort_acc",
    "mths_since_recent_bc",
    "mths_since_recent_bc_dlq",
    "mths_since_recent_inq",
    "mths_since_recent_revol_delinq",
    "num_accts_ever_120_pd",
    "num_actv_bc_tl",
    "num_actv_rev_tl",
    "num_bc_sats",
    "num_bc_tl",
    "num_il_tl",
    "num_op_rev_tl",
    "num_rev_accts",
    "num_rev_tl_bal_gt_0",
    "num_sats",
    "num_tl_120dpd_2m",
    "num_tl_30dpd",
    "num_tl_90g_dpd_24m",
    "num_tl_op_past_12m",
    "pct_tl_nvr_dlq",
    "percent_bc_gt_75",
    "pub_rec_bankruptcies",
    "tax_liens",
    "tot_hi_cred_lim",
    "total_bal_ex_mort",
    "total_bc_limit",
    "total_il_high_credit_limit",
]

# Columns kept in the clean table for tracing and analysis. Never model inputs.
REFERENCE_COLUMNS = [
    "id",
    "issue_date",    # used for the time based split
    "loan_status",   # the target is made from this
    "grade",         # the lender's own risk decision
    "sub_grade",
    "int_rate",      # set by the lender from the grade
    "installment",   # follows from the interest rate
    "addr_state",    # location can stand in for protected groups
]

# Raw columns that are only known after the loan was issued. Using them would
# let the model see the answer, so they never enter the clean table.
LEAKAGE_COLUMNS = [
    # Payments and balances
    "out_prncp",
    "out_prncp_inv",
    "total_pymnt",
    "total_pymnt_inv",
    "total_rec_prncp",
    "total_rec_int",
    "total_rec_late_fee",
    "recoveries",
    "collection_recovery_fee",
    "last_pymnt_d",
    "last_pymnt_amnt",
    "next_pymnt_d",
    "pymnt_plan",
    # Credit checks done after the loan was issued
    "last_credit_pull_d",
    "last_fico_range_high",
    "last_fico_range_low",
    # Hardship plans
    "hardship_flag",
    "hardship_type",
    "hardship_reason",
    "hardship_status",
    "deferral_term",
    "hardship_amount",
    "hardship_start_date",
    "hardship_end_date",
    "payment_plan_start_date",
    "hardship_length",
    "hardship_dpd",
    "hardship_loan_status",
    "orig_projected_additional_accrued_interest",
    "hardship_payoff_balance_amount",
    "hardship_last_payment_amount",
    # Debt settlements
    "debt_settlement_flag",
    "debt_settlement_flag_date",
    "settlement_status",
    "settlement_date",
    "settlement_amount",
    "settlement_percentage",
    "settlement_term",
]

# Location columns. They can act as a stand-in for protected groups, so the
# model does not use them and the agent must not cite them.
PROXY_COLUMNS = ["zip_code", "addr_state"]


# ---------------------------------------------------------------------------
# Model inputs (day 3)
# ---------------------------------------------------------------------------

# Text columns. They are one-hot encoded before modeling.
CATEGORICAL_FEATURES = ["purpose", "home_ownership", "verification_status"]

# New columns made by add_engineered_features().
ENGINEERED_FEATURES = ["credit_history_years", "fico_score", "loan_to_income"]

# Clean table columns that do not go into the model as they are.
REPLACED_FEATURES = [
    "earliest_cr_line",  # replaced by credit_history_years
    "fico_range_low",    # replaced by fico_score
    "fico_range_high",   # replaced by fico_score
    "term_months",       # always 36 in version 1, so it carries no information
]


def add_engineered_features(loans):
    """Return a copy of the loans with the engineered columns added."""
    loans = loans.copy()

    # How long the applicant has had credit, measured at the application date.
    days_of_history = (loans["issue_date"] - loans["earliest_cr_line"]).dt.days
    loans["credit_history_years"] = days_of_history / 365.25

    # The data gives a FICO range (for example 675 to 679). Use the middle.
    loans["fico_score"] = (loans["fico_range_low"] + loans["fico_range_high"]) / 2

    # Loan size compared to yearly income. Income of 0 gives an empty value.
    income = loans["annual_inc"].where(loans["annual_inc"] > 0)
    loans["loan_to_income"] = loans["loan_amnt"] / income

    # A negative debt to income ratio is not possible. Treat it as missing.
    loans["dti"] = loans["dti"].where(loans["dti"] >= 0)

    return loans


def get_model_features():
    """Return the numeric and categorical column names the model uses."""
    numeric = [
        name
        for name in FEATURES + ENGINEERED_FEATURES
        if name not in CATEGORICAL_FEATURES and name not in REPLACED_FEATURES
    ]
    return numeric, list(CATEGORICAL_FEATURES)
