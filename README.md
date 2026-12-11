# Second Opinion

A decision review system. An XGBoost model scores a case, a LangGraph agent
checks the decision against policy documents with RAG, and a human approves
the risky ones.

One codebase, many domains. Each domain is a plug in folder with its own data
loader, feature list and policy documents. Lending is the first domain.

**Status:** day 1, project skeleton only. No model yet.

## Project layout

```
second_opinion/
  data_loading/   shared code to load and clean data
  features/       shared feature engineering
  model/          training and scoring (week 1)
  api/            FastAPI service (week 1)
  domains/
    lending/
      loader.py   reads the Lending Club data
      features.py target, allowed and excluded columns
      policies/   public fair lending documents for RAG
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

## Rules

- No keys in the repo. They live in `.env`, which Git ignores.
- Every number in this README comes from a real run.
