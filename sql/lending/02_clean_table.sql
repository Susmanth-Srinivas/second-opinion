-- Builds lending_loans_clean from lending_loans_raw.
-- Run with: psql -d second_opinion -f sql/lending/02_clean_table.sql
--
-- What this does (the reasons are in docs/lending_data_notes.md):
--   1. Keeps only finished loans, where the outcome is known.
--   2. Keeps only individual applications.
--   3. Adds the target column "defaulted".
--   4. Leaves out leakage columns and other columns we decided not to use.
--   5. Turns text into real types (numbers and dates).

DROP TABLE IF EXISTS lending_loans_clean;

CREATE TABLE lending_loans_clean AS
SELECT
    -- Reference columns. Kept for tracing and analysis, NOT model features.
    id::bigint                                   AS id,
    to_date(issue_d, 'Mon-YYYY')                 AS issue_date,
    loan_status,
    grade,
    sub_grade,
    int_rate::double precision                   AS int_rate,
    installment::double precision                AS installment,
    addr_state,

    -- Target: 1 = the loan went bad, 0 = it was paid back in full.
    CASE WHEN loan_status IN ('Charged Off', 'Default') THEN 1 ELSE 0 END AS defaulted,

    -- The loan request.
    loan_amnt::double precision                  AS loan_amnt,
    substring(term FROM '[0-9]+')::integer       AS term_months,
    purpose,

    -- The applicant.
    CASE
        WHEN emp_length IS NULL      THEN NULL
        WHEN emp_length = '< 1 year' THEN 0
        ELSE substring(emp_length FROM '[0-9]+')::integer
    END                                          AS emp_length_years,
    home_ownership,
    annual_inc::double precision                 AS annual_inc,
    verification_status,
    dti::double precision                        AS dti,

    -- Credit history at the time of application.
    to_date(earliest_cr_line, 'Mon-YYYY')        AS earliest_cr_line,
    fico_range_low::double precision             AS fico_range_low,
    fico_range_high::double precision            AS fico_range_high,
    delinq_2yrs::double precision                AS delinq_2yrs,
    inq_last_6mths::double precision             AS inq_last_6mths,
    mths_since_last_delinq::double precision     AS mths_since_last_delinq,
    mths_since_last_record::double precision     AS mths_since_last_record,
    mths_since_last_major_derog::double precision AS mths_since_last_major_derog,
    open_acc::double precision                   AS open_acc,
    pub_rec::double precision                    AS pub_rec,
    revol_bal::double precision                  AS revol_bal,
    revol_util::double precision                 AS revol_util,
    total_acc::double precision                  AS total_acc,
    collections_12_mths_ex_med::double precision AS collections_12_mths_ex_med,
    acc_now_delinq::double precision             AS acc_now_delinq,
    tot_coll_amt::double precision               AS tot_coll_amt,
    tot_cur_bal::double precision                AS tot_cur_bal,
    total_rev_hi_lim::double precision           AS total_rev_hi_lim,
    acc_open_past_24mths::double precision       AS acc_open_past_24mths,
    avg_cur_bal::double precision                AS avg_cur_bal,
    bc_open_to_buy::double precision             AS bc_open_to_buy,
    bc_util::double precision                    AS bc_util,
    chargeoff_within_12_mths::double precision   AS chargeoff_within_12_mths,
    delinq_amnt::double precision                AS delinq_amnt,
    mo_sin_old_il_acct::double precision         AS mo_sin_old_il_acct,
    mo_sin_old_rev_tl_op::double precision       AS mo_sin_old_rev_tl_op,
    mo_sin_rcnt_rev_tl_op::double precision      AS mo_sin_rcnt_rev_tl_op,
    mo_sin_rcnt_tl::double precision             AS mo_sin_rcnt_tl,
    mort_acc::double precision                   AS mort_acc,
    mths_since_recent_bc::double precision       AS mths_since_recent_bc,
    mths_since_recent_bc_dlq::double precision   AS mths_since_recent_bc_dlq,
    mths_since_recent_inq::double precision      AS mths_since_recent_inq,
    mths_since_recent_revol_delinq::double precision AS mths_since_recent_revol_delinq,
    num_accts_ever_120_pd::double precision      AS num_accts_ever_120_pd,
    num_actv_bc_tl::double precision             AS num_actv_bc_tl,
    num_actv_rev_tl::double precision            AS num_actv_rev_tl,
    num_bc_sats::double precision                AS num_bc_sats,
    num_bc_tl::double precision                  AS num_bc_tl,
    num_il_tl::double precision                  AS num_il_tl,
    num_op_rev_tl::double precision              AS num_op_rev_tl,
    num_rev_accts::double precision              AS num_rev_accts,
    num_rev_tl_bal_gt_0::double precision        AS num_rev_tl_bal_gt_0,
    num_sats::double precision                   AS num_sats,
    num_tl_120dpd_2m::double precision           AS num_tl_120dpd_2m,
    num_tl_30dpd::double precision               AS num_tl_30dpd,
    num_tl_90g_dpd_24m::double precision         AS num_tl_90g_dpd_24m,
    num_tl_op_past_12m::double precision         AS num_tl_op_past_12m,
    pct_tl_nvr_dlq::double precision             AS pct_tl_nvr_dlq,
    percent_bc_gt_75::double precision           AS percent_bc_gt_75,
    pub_rec_bankruptcies::double precision       AS pub_rec_bankruptcies,
    tax_liens::double precision                  AS tax_liens,
    tot_hi_cred_lim::double precision            AS tot_hi_cred_lim,
    total_bal_ex_mort::double precision          AS total_bal_ex_mort,
    total_bc_limit::double precision             AS total_bc_limit,
    total_il_high_credit_limit::double precision AS total_il_high_credit_limit
FROM lending_loans_raw
WHERE loan_status IN ('Fully Paid', 'Charged Off', 'Default')
  AND application_type = 'Individual';

ALTER TABLE lending_loans_clean ADD PRIMARY KEY (id);
CREATE INDEX lending_loans_clean_issue_date_idx ON lending_loans_clean (issue_date);

-- Quick check of the result.
SELECT count(*)                          AS loans,
       sum(defaulted)                    AS defaulted_loans,
       round(100.0 * avg(defaulted), 2)  AS pct_defaulted,
       min(issue_date)                   AS first_issue_date,
       max(issue_date)                   AS last_issue_date
FROM lending_loans_clean;
