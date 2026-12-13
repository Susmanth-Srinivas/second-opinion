-- Day 2 exploration of the raw Lending Club table.
-- Run with: psql -d second_opinion -f sql/lending/01_explore.sql

-- 1. How many loans are in each status?
SELECT loan_status, count(*) AS loans
FROM lending_loans_raw
GROUP BY loan_status
ORDER BY loans DESC;

-- 2. What are the rows with no loan amount?
SELECT id, count(*) AS row_count
FROM lending_loans_raw
WHERE loan_amnt IS NULL
GROUP BY id
ORDER BY row_count DESC
LIMIT 10;

-- 3. How many loans were issued each year?
SELECT right(issue_d, 4) AS issue_year, count(*) AS loans
FROM lending_loans_raw
WHERE issue_d IS NOT NULL
GROUP BY issue_year
ORDER BY issue_year;

-- 4. Loan term, application type and policy code.
SELECT term, count(*) AS loans FROM lending_loans_raw GROUP BY term ORDER BY loans DESC;
SELECT application_type, count(*) AS loans FROM lending_loans_raw GROUP BY application_type ORDER BY loans DESC;
SELECT policy_code, count(*) AS loans FROM lending_loans_raw GROUP BY policy_code ORDER BY loans DESC;

-- 5. Are loan ids unique?
SELECT count(*) AS total_rows, count(DISTINCT id) AS distinct_ids
FROM lending_loans_raw
WHERE loan_amnt IS NOT NULL;

-- 6. Finished loans by issue year: how many are done, and how many went bad?
--    "Finished" means we know the outcome: Fully Paid, Charged Off or Default.
SELECT right(issue_d, 4) AS issue_year,
       count(*) AS all_loans,
       count(*) FILTER (WHERE loan_status IN ('Fully Paid', 'Charged Off', 'Default')) AS finished,
       round(100.0 * count(*) FILTER (WHERE loan_status IN ('Fully Paid', 'Charged Off', 'Default')) / count(*), 1) AS pct_finished,
       round(100.0 * count(*) FILTER (WHERE loan_status IN ('Charged Off', 'Default'))
             / nullif(count(*) FILTER (WHERE loan_status IN ('Fully Paid', 'Charged Off', 'Default')), 0), 1) AS pct_bad_of_finished
FROM lending_loans_raw
WHERE issue_d IS NOT NULL
GROUP BY issue_year
ORDER BY issue_year;

-- 7. Same view split by loan term.
SELECT trim(term) AS term,
       count(*) FILTER (WHERE loan_status IN ('Fully Paid', 'Charged Off', 'Default')) AS finished,
       round(100.0 * count(*) FILTER (WHERE loan_status IN ('Charged Off', 'Default'))
             / nullif(count(*) FILTER (WHERE loan_status IN ('Fully Paid', 'Charged Off', 'Default')), 0), 1) AS pct_bad_of_finished
FROM lending_loans_raw
WHERE issue_d IS NOT NULL
GROUP BY trim(term);

-- 8. Date range and format of issue_d.
SELECT min(to_date(issue_d, 'Mon-YYYY')) AS first_month,
       max(to_date(issue_d, 'Mon-YYYY')) AS last_month
FROM lending_loans_raw
WHERE issue_d IS NOT NULL;
