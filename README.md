# Second Opinion

A decision review system. An XGBoost model scores a case, a LangGraph agent
checks the decision against policy documents with RAG, and a human approves
the risky ones.

One codebase, many domains. Each domain is a plug in folder with its own data
loader, feature list and policy documents. Lending is the first domain.

**Status:** week 1, day 5. The data is loaded and cleaned, two models are
trained, and an API returns a risk score, a decision and the top three
reasons for a loan, and logs every decision to PostgreSQL.

## Project layout

```
second_opinion/
  data_loading/   shared code to load and clean data
  features/       shared feature engineering
  model/          training and scoring (week 1)
  api/
    main.py       FastAPI app with the /score endpoint
    audit.py      writes every decision to PostgreSQL
  domains/
    lending/
      loader.py   reads the Lending Club data
      features.py target, allowed and excluded columns
      policies/   public fair lending documents for RAG
      download.py          downloads the raw file from Kaggle
      load_to_postgres.py  copies the raw file into PostgreSQL
      train_models.py      trains both models, records AUC, saves the model
      reason_codes.py      plain language names for the features
      scorer.py            scores one loan and gives its top three reasons
      schema.py            the fields of a loan application and their rules
      decision.py          turns a score into approve, review or decline
sql/lending/      SQL to explore the data and build the clean table
docs/             notes on data and model decisions
examples/         an example request for the API
reports/          recorded results from real runs
tests/            pytest tests
data/             local data, ignored by Git
```

## Setup

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then fill in your values
pytest
```

## Lending data

These steps need a Kaggle token and a PostgreSQL database set in `.env`.

```bash
python -m second_opinion.domains.lending.download
python -m second_opinion.domains.lending.load_to_postgres
psql -d second_opinion -f sql/lending/02_clean_table.sql
```

| Table | Rows | Columns |
|---|---|---|
| `lending_loans_raw` | 2,260,701 | 151 |
| `lending_loans_clean` | 1,319,544 | 72 |

In the clean table, 19.87% of loans defaulted. What was dropped and why is in
[docs/lending_data_notes.md](docs/lending_data_notes.md).

## First models

```bash
python -m second_opinion.domains.lending.train_models
```

Trained on 36 month loans issued 2007 to 2013, validated on 2014, tested on
2015. AUC from the run on 2026-12-13:

| | Validation (2014) | Test (2015) |
|---|---|---|
| Logistic regression | 0.6695 | 0.6755 |
| XGBoost | 0.6835 | 0.6869 |

The decisions behind these numbers are in
[docs/lending_model_notes.md](docs/lending_model_notes.md).

## Score one loan

```bash
python -m second_opinion.domains.lending.scorer 46724420
```

This returns the risk score and the three reasons that raised it most, found
with SHAP and worded in plain language.

## Run the API

```bash
uvicorn second_opinion.api.main:app --reload
```

Open http://127.0.0.1:8000/docs to try it in the browser, or send the example
request from a second terminal:

```bash
curl -X POST http://127.0.0.1:8000/score -H "Content-Type: application/json" -d @examples/lending_application.json
```

The answer has the score, the decision (approve, review or decline) and the
reasons. Each scored request is also saved as a row in the `decisions` table.

## Rules

- No keys in the repo. They live in `.env`, which Git ignores.
- Every number in this README comes from a real run.
