"""Plain language names for the lending features.

Used to turn a SHAP result like ("dti", 0.21) into a sentence a person can
read, such as "Debt to income ratio is higher than typical".
"""

import pandas as pd

FEATURE_LABELS = {
    # The loan request
    "loan_amnt": "Loan amount",
    "purpose": "Loan purpose",
    "loan_to_income": "Loan amount compared to yearly income",
    # The applicant
    "emp_length_years": "Years in current job",
    "home_ownership": "Home ownership",
    "annual_inc": "Yearly income",
    "verification_status": "Income verification",
    "dti": "Debt to income ratio",
    # Credit history
    "credit_history_years": "Length of credit history in years",
    "fico_score": "Credit score",
    "delinq_2yrs": "Late payments in the last 2 years",
    "inq_last_6mths": "Credit inquiries in the last 6 months",
    "mths_since_last_delinq": "Months since the last late payment",
    "mths_since_last_record": "Months since the last public record",
    "mths_since_last_major_derog": "Months since the last payment 90 or more days late",
    "open_acc": "Number of open credit accounts",
    "pub_rec": "Number of negative public records",
    "revol_bal": "Revolving credit balance",
    "revol_util": "Share of revolving credit in use",
    "total_acc": "Total number of credit accounts",
    "collections_12_mths_ex_med": "Collections in the last 12 months, excluding medical",
    "acc_now_delinq": "Accounts currently past due",
    "tot_coll_amt": "Total amount ever in collections",
    "tot_cur_bal": "Total balance across all accounts",
    "total_rev_hi_lim": "Total revolving credit limit",
    "acc_open_past_24mths": "Accounts opened in the last 24 months",
    "avg_cur_bal": "Average balance per account",
    "bc_open_to_buy": "Unused credit on bank cards",
    "bc_util": "Share of bank card credit in use",
    "chargeoff_within_12_mths": "Charge-offs in the last 12 months",
    "delinq_amnt": "Amount currently past due",
    "mo_sin_old_il_acct": "Months since the oldest installment account was opened",
    "mo_sin_old_rev_tl_op": "Months since the oldest revolving account was opened",
    "mo_sin_rcnt_rev_tl_op": "Months since the newest revolving account was opened",
    "mo_sin_rcnt_tl": "Months since the newest account was opened",
    "mort_acc": "Number of mortgage accounts",
    "mths_since_recent_bc": "Months since the newest bank card was opened",
    "mths_since_recent_bc_dlq": "Months since the last late bank card payment",
    "mths_since_recent_inq": "Months since the last credit inquiry",
    "mths_since_recent_revol_delinq": "Months since the last late revolving account payment",
    "num_accts_ever_120_pd": "Accounts ever 120 or more days past due",
    "num_actv_bc_tl": "Number of active bank cards",
    "num_actv_rev_tl": "Number of active revolving accounts",
    "num_bc_sats": "Number of bank cards in good standing",
    "num_bc_tl": "Number of bank cards",
    "num_il_tl": "Number of installment accounts",
    "num_op_rev_tl": "Number of open revolving accounts",
    "num_rev_accts": "Number of revolving accounts",
    "num_rev_tl_bal_gt_0": "Number of revolving accounts with a balance",
    "num_sats": "Number of accounts in good standing",
    "num_tl_120dpd_2m": "Accounts currently 120 days past due",
    "num_tl_30dpd": "Accounts currently 30 days past due",
    "num_tl_90g_dpd_24m": "Accounts 90 or more days past due in the last 24 months",
    "num_tl_op_past_12m": "Accounts opened in the last 12 months",
    "pct_tl_nvr_dlq": "Share of accounts never paid late",
    "percent_bc_gt_75": "Share of bank cards above 75% of their limit",
    "pub_rec_bankruptcies": "Number of bankruptcies on record",
    "tax_liens": "Number of tax liens",
    "tot_hi_cred_lim": "Total credit limit across all accounts",
    "total_bal_ex_mort": "Total balance excluding mortgage",
    "total_bc_limit": "Total bank card credit limit",
    "total_il_high_credit_limit": "Total installment credit limit",
}


def make_reason(feature: str, value, typical_value=None) -> str:
    """Write one reason as a sentence.

    For a number, the value is compared with the typical (median) value in the
    training data. For a text feature, the value itself is shown.
    """
    label = FEATURE_LABELS[feature]

    if pd.isna(value):
        return f"{label} is not on record"
    if typical_value is None:
        return f"{label}: {value}"
    if value > typical_value:
        return f"{label} is higher than typical"
    if value < typical_value:
        return f"{label} is lower than typical"
    return f"{label} is at the typical level"
