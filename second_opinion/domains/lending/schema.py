"""The shape of a loan application sent to the API, with validation rules."""

from datetime import date
from typing import Literal, Optional

import pandas as pd
from pydantic import BaseModel, ConfigDict, Field, model_validator

Purpose = Literal[
    "car", "credit_card", "debt_consolidation", "educational", "home_improvement",
    "house", "major_purchase", "medical", "moving", "other", "renewable_energy",
    "small_business", "vacation", "wedding",
]
HomeOwnership = Literal["ANY", "MORTGAGE", "NONE", "OTHER", "OWN", "RENT"]
VerificationStatus = Literal["Not Verified", "Source Verified", "Verified"]

# A count or an amount that may be missing, but can never be negative.
OptionalAmount = Optional[float]


class LoanApplication(BaseModel):
    # Unknown fields are rejected. This keeps things like zip code or state
    # from being sent to the model by accident.
    model_config = ConfigDict(extra="forbid")

    # The loan request
    loan_amnt: float = Field(gt=0, le=40000, description="Loan amount in dollars")
    term_months: Literal[36] = Field(description="Version 1 only scores 36 month loans")
    purpose: Purpose
    application_date: date = Field(default_factory=date.today)

    # The applicant
    annual_inc: float = Field(gt=0, description="Yearly income in dollars")
    dti: float = Field(ge=0, le=100, description="Debt to income ratio in percent")
    home_ownership: HomeOwnership
    verification_status: VerificationStatus
    emp_length_years: Optional[int] = Field(default=None, ge=0, le=10)

    # Credit history that is always required. These were never empty in the
    # training data, so the model has no idea what a missing value means.
    earliest_cr_line: date = Field(description="Date the first credit line was opened")
    fico_range_low: float = Field(ge=300, le=850)
    fico_range_high: float = Field(ge=300, le=850)
    delinq_2yrs: float = Field(ge=0)
    inq_last_6mths: float = Field(ge=0)
    open_acc: float = Field(ge=0)
    pub_rec: float = Field(ge=0)
    revol_bal: float = Field(ge=0)
    total_acc: float = Field(ge=0)
    acc_now_delinq: float = Field(ge=0)
    delinq_amnt: float = Field(ge=0)

    # Credit history that may be missing. Missing values are allowed because
    # the model saw them during training.
    mths_since_last_delinq: OptionalAmount = Field(default=None, ge=0)
    mths_since_last_record: OptionalAmount = Field(default=None, ge=0)
    mths_since_last_major_derog: OptionalAmount = Field(default=None, ge=0)
    revol_util: OptionalAmount = Field(default=None, ge=0)
    collections_12_mths_ex_med: OptionalAmount = Field(default=None, ge=0)
    tot_coll_amt: OptionalAmount = Field(default=None, ge=0)
    tot_cur_bal: OptionalAmount = Field(default=None, ge=0)
    total_rev_hi_lim: OptionalAmount = Field(default=None, ge=0)
    acc_open_past_24mths: OptionalAmount = Field(default=None, ge=0)
    avg_cur_bal: OptionalAmount = Field(default=None, ge=0)
    bc_open_to_buy: OptionalAmount = Field(default=None, ge=0)
    bc_util: OptionalAmount = Field(default=None, ge=0)
    chargeoff_within_12_mths: OptionalAmount = Field(default=None, ge=0)
    mo_sin_old_il_acct: OptionalAmount = Field(default=None, ge=0)
    mo_sin_old_rev_tl_op: OptionalAmount = Field(default=None, ge=0)
    mo_sin_rcnt_rev_tl_op: OptionalAmount = Field(default=None, ge=0)
    mo_sin_rcnt_tl: OptionalAmount = Field(default=None, ge=0)
    mort_acc: OptionalAmount = Field(default=None, ge=0)
    mths_since_recent_bc: OptionalAmount = Field(default=None, ge=0)
    mths_since_recent_bc_dlq: OptionalAmount = Field(default=None, ge=0)
    mths_since_recent_inq: OptionalAmount = Field(default=None, ge=0)
    mths_since_recent_revol_delinq: OptionalAmount = Field(default=None, ge=0)
    num_accts_ever_120_pd: OptionalAmount = Field(default=None, ge=0)
    num_actv_bc_tl: OptionalAmount = Field(default=None, ge=0)
    num_actv_rev_tl: OptionalAmount = Field(default=None, ge=0)
    num_bc_sats: OptionalAmount = Field(default=None, ge=0)
    num_bc_tl: OptionalAmount = Field(default=None, ge=0)
    num_il_tl: OptionalAmount = Field(default=None, ge=0)
    num_op_rev_tl: OptionalAmount = Field(default=None, ge=0)
    num_rev_accts: OptionalAmount = Field(default=None, ge=0)
    num_rev_tl_bal_gt_0: OptionalAmount = Field(default=None, ge=0)
    num_sats: OptionalAmount = Field(default=None, ge=0)
    num_tl_120dpd_2m: OptionalAmount = Field(default=None, ge=0)
    num_tl_30dpd: OptionalAmount = Field(default=None, ge=0)
    num_tl_90g_dpd_24m: OptionalAmount = Field(default=None, ge=0)
    num_tl_op_past_12m: OptionalAmount = Field(default=None, ge=0)
    pct_tl_nvr_dlq: OptionalAmount = Field(default=None, ge=0, le=100)
    percent_bc_gt_75: OptionalAmount = Field(default=None, ge=0, le=100)
    pub_rec_bankruptcies: OptionalAmount = Field(default=None, ge=0)
    tax_liens: OptionalAmount = Field(default=None, ge=0)
    tot_hi_cred_lim: OptionalAmount = Field(default=None, ge=0)
    total_bal_ex_mort: OptionalAmount = Field(default=None, ge=0)
    total_bc_limit: OptionalAmount = Field(default=None, ge=0)
    total_il_high_credit_limit: OptionalAmount = Field(default=None, ge=0)

    @model_validator(mode="after")
    def check_values_agree(self):
        if self.fico_range_high < self.fico_range_low:
            raise ValueError("fico_range_high must not be below fico_range_low")
        if self.earliest_cr_line > self.application_date:
            raise ValueError("earliest_cr_line must not be after application_date")
        return self

    def to_case(self) -> dict:
        """Return the application in the form the scorer expects."""
        case = self.model_dump()
        # The model code calls the application date "issue_date".
        case["issue_date"] = pd.Timestamp(case.pop("application_date"))
        case["earliest_cr_line"] = pd.Timestamp(case["earliest_cr_line"])
        return case
