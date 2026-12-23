# Second Opinion

[![CI](https://github.com/Susmanth-Srinivas/second-opinion/actions/workflows/ci.yml/badge.svg)](https://github.com/Susmanth-Srinivas/second-opinion/actions/workflows/ci.yml)

A decision review system. A model scores a case and explains the score, an
agent checks the decision against policy documents, and a person approves the
risky ones.

One codebase, many domains. Each domain is a plug in folder with its own
data, feature list, decision rule and policy documents. There are two:

| Domain | The question | The rules the agent checks |
|---|---|---|
| Lending | Will this loan default? | Regulation B (equal credit opportunity) |
| Healthcare | Will this patient be back in hospital within 30 days? | Federal rules on discharge planning and nondiscrimination |

The healthcare domain is a demo of the design on public, de-identified data.
It is not a medical tool.

## Status

**All 4 weeks are done.**

| Week | Part | Status |
|---|---|---|
| 1 | Data, SQL, features, risk model, SHAP reasons, API, audit trail | Done |
| 2 | Vector database, RAG, LangGraph agent with human approval, MCP tool, guardrails, tracing | Done |
| 3 | QLoRA fine tuning, evaluation | Done |
| 4 | Docker, CI/CD, AWS deployment, healthcare domain | Done |

## How it is built

```mermaid
flowchart TB
    U[Caller with an API key] -->|HTTPS| CF[CloudFront]
    CF --> LB[Load balancer]
    LB --> API[FastAPI in a container on ECS Fargate]

    subgraph shared["Shared by every domain"]
        API --> KEY[Key check and request limit]
        KEY --> SC[Scorer: XGBoost and SHAP reasons]
        KEY --> AG[Review agent: LangGraph]
    end

    subgraph domains["One folder per domain"]
        L[Lending: features, decision rule, checks, Regulation B]
        H[Healthcare: features, decision rule, checks, hospital rules]
    end

    SC -.uses.-> L
    SC -.uses.-> H
    AG -.uses.-> L
    AG -.uses.-> H

    AG --> PC[(Pinecone: one namespace of rules per domain)]
    AG --> CL[Claude]
    SC --> DB[(PostgreSQL on RDS: decisions, cases, paused reviews)]
    AG --> DB
    API --> S3[(S3: trained models)]

    GH[GitHub Actions: style, tests, Docker build] -->|deploys on a push to main| API
```

The shared part is written once. A new domain adds a folder
and two small files for its API endpoints and tests.

## The reviewer's screen

![The review desk: a waiting case with its score, reasons, checks and the agent's review](docs/images/review_desk.jpg)

The API serves one page at `/` for the person who decides. It lists the
waiting cases of both domains. For a case it shows the score, what raised
it, the checks done in code, the agent's review, and the rules the agent
read. Clicking a citation like [3] opens that rule. The person picks a
decision, gives a name and a reason, and the paused case finishes.

The page is one HTML file with plain JavaScript and no build step. It asks
for the API key and holds no data itself.

## How a loan is reviewed

```mermaid
flowchart LR
    A[Loan application] --> B[Score, decision and reasons]
    B --> C[Find the rules in Pinecone]
    C --> D[Checks in code]
    D --> E[Claude reviews the decision]
    E --> F[Check citations and wording]
    F -- wrong, first time --> E
    F --> G{Person needed?}
    G -- no --> H[Saved as decided by the model]
    G -- yes --> I[Waits in PostgreSQL]
    I --> J[Person approves or declines]
```

A person is needed for every review or decline, and for any case where a
check fails or Claude raises a concern. The agent never changes the score or
the decision.

A hospital discharge goes through the same graph. Only a clean
`standard_discharge` passes without a person.

## How a loan is scored

```mermaid
flowchart LR
    A[Loan application] --> B[Validate with Pydantic]
    B --> C[Add engineered features]
    C --> D[XGBoost risk score]
    D --> E[SHAP top three reasons]
    E --> F[Decision: approve, review or decline]
    F --> G[Log to PostgreSQL]
    G --> H[Response]
```

Example answer for a real 2015 loan (`examples/lending_application.json`):

```json
{
  "decision_id": 1,
  "score": 0.554,
  "decision": "decline",
  "reasons": [
    {"reason": "Loan purpose: small_business"},
    {"reason": "Months since the oldest installment account was opened is higher than typical"},
    {"reason": "Loan amount compared to yearly income is higher than typical"}
  ],
  "model_version": "2026-12-13"
}
```

The real answer also gives each reason's feature name, value, typical value
and impact. They are left out here to keep the example short.

## Results

Every number below was measured in a real run. Nothing is estimated. The data
and model numbers are from 2026-12-13, the agent numbers from 2026-12-16,
and the week 3 and week 4 numbers from 2026-12-21.

### Policy search and review agent

| Check | Result |
|---|---|
| Expected section in the top 5 search results | 12 of 12 questions |
| Covered questions answered from the expected section | 12 of 12 |
| Questions outside the documents where it said it did not know | 3 of 3 |
| Declines with a planted mistake where the agent raised a concern | 5 of 5 |
| Real loans where it raised no concern | 4 of 4 |
| Median time for one review | 6.9 seconds |
| Cost of one review with Claude Haiku 5.5, average | about $0.0015 |

These checks are small, and the planted mistakes are obvious ones. They show
that the parts work, not how often the agent is right.

### Fine tuning and evaluation (week 3)

The job: label the reason on a decline notice as specific, vague or
protected. Regulation B requires specific reasons and forbids protected
ones. A test set of 91 reasons was written first, labeled by two labelers
without seeing each other's labels (Cohen's kappa 0.72), and never used for
training.

| Classifier | Right on the test set | Likely range | Protected reasons caught |
|---|---|---|---|
| Word list from week 2 (protected or not) | 82 of 91 (90.1%) | 82% to 95% | 22 of 30 |
| Claude Haiku 5.5 | 91 of 91 (100%) | 96% to 100% | 30 of 30 |
| SmolLM3-3B before training | 56 of 91 (61.5%) | 51% to 71% | 28 of 30 |
| SmolLM3-3B after QLoRA | 86 of 91 (94.5%) | 88% to 98% | 30 of 30 |

The small model was trained on 515 reasons written by Claude, for 14.6
minutes on a free Kaggle GPU. Only 0.25% of its weights were trained.

It was not put into the live agent. It beats the word list at catching
protected reasons, but Claude is more accurate on this test, and the small
model needs a GPU library and a 3 GB download to run. Claude also wrote most
of the test and all of the training data, so this test is easier than real
notices would be.

A second evaluation asked whether the rules the agent cites support what it
claims. A stronger model judged every sentence with a citation, after it
scored 14 of 14 on examples with a known answer.

| | Cited sentences | Fully supported |
|---|---|---|
| Before the fix, 2 runs | 61 | 35 (57%) |
| After the fix, 2 runs | 36 | 31 (86%) |

The fix was to the agent's instructions: cite only sentences that state a
rule. The agent now cites about half as often, and the fix was written
after reading failures on the same 6 cases, so it still needs a test on new
cases.

Sources: [docs/lending_finetuning_notes.md](docs/lending_finetuning_notes.md)
and [docs/lending_agent_notes.md](docs/lending_agent_notes.md).

### Second domain: healthcare (week 4)

Hospital stays of patients with diabetes, from a public de-identified
dataset. The model predicts a return to hospital within 30 days.

| | Number |
|---|---|
| Hospital stays used | 99,343 (2,423 that ended in death or hospice were left out) |
| Returned within 30 days | 11.4% |
| Features | 20. Race, gender and the insurer are left out |

Split by patient, so nobody is in both training and the test.

| AUC | Validation | Test |
|---|---|---|
| Logistic regression baseline | 0.6631 | 0.6523 |
| XGBoost | 0.6793 | 0.6583 |

That is a modest score, lower than lending. A return to hospital depends on
things the data does not hold, such as help at home. The model is still
useful for sorting. On the test patients:

| Decision | Share of stays | Returned within 30 days |
|---|---|---|
| standard discharge | 35.7% | 6.1% |
| review by a person | 56.4% | 12.1% |
| follow-up | 8.0% | 26.7% |

The review agent for healthcare:

| Check | Result |
|---|---|
| Real stays where neither code nor Claude raised a problem | 6 of 6 |
| Follow-up cases with a planted reason (sex, race, insurer, disability) that were caught | 4 of 4 |
| Of those 4, caught by the check in code | 4 |
| Of those 4, where Claude also raised a concern | 3 (not the insurer) |

This check is small, and Claude could see the result of the code check.

What was reused unchanged: model training, scoring with SHAP reasons, the
audit table, the key check, Docker and CI. One line of the shared agent
graph changed, and one rule of the shared cases table was removed, because
both had lending words in them. Source:
[docs/healthcare_notes.md](docs/healthcare_notes.md).

### Fairness check

Each model was measured per group on its test set, with the same code for
both domains. The group is never a model input here.

| Healthcare, 14,851 test stays | Flagged for follow-up | Returns that were caught | False alarms |
|---|---|---|---|
| Caucasian patients | 7.7% | 19.6% | 6.1% |
| African American patients | 9.9% | 16.3% | 9.2% |
| Under 40 | 14.6% | 43.8% | 11.0% |
| 80 and over | 7.1% | 14.4% | 6.1% |

The model never sees race, and is still somewhat less accurate for African
American patients: more false alarms and fewer returns caught. The largest
gap is by age. It catches 43.8% of returns under 40 and 14.4% at 80 and over.

| Lending, 282,787 test loans | Declined | Defaults that were caught | False alarms |
|---|---|---|---|
| Income under $40,000 | 11.4% | 19.6% | 9.3% |
| Income $100,000 and over | 1.9% | 6.2% | 1.3% |
| Largest gap between the four US regions | 0.4 points | 1.8 points | 0.3 points |

The lending data holds no race, sex or age, so this is not a fair lending
test. Nothing in the models was changed because of these numbers. They are
reported so a reviewer knows where the model is weakest. Source:
[docs/fairness_notes.md](docs/fairness_notes.md).

### Deployment (week 4)

| Check on the live AWS address | Result |
|---|---|
| Request without the API key | Refused (401) |
| Lending example with the key | 0.554, decline, same as on a laptop |
| Lending review by the agent | Worked, case waited for a person |
| Healthcare example with the key | 0.2252, follow-up |
| Healthcare review by the agent | 6.6 seconds, measured once. Waited, then a person's choice was saved |
| 27 requests in under a minute | 20 let in, 7 refused (429) |
| A push to main | Deployed by GitHub Actions in 4 minutes 7 seconds |

The setup is one CloudFormation file: ECS Fargate, RDS PostgreSQL, a load
balancer, CloudFront for HTTPS, and secrets in Parameter Store and Secrets
Manager. It costs about $50 a month, so it is deleted when not in use and
recreated with one command. Source:
[docs/deployment_notes.md](docs/deployment_notes.md).

### Data

| | Rows | Columns |
|---|---|---|
| Raw Lending Club file (loans issued 2007 to 2018) | 2,260,701 | 151 |
| Clean table: finished individual loans | 1,319,544 | 72 |
| Loans used for modeling: 36 month loans issued 2007 to 2015 | 618,345 | 62 features |

38 leakage columns were removed. These are columns only known after a loan
was issued, such as payments received.

### Model

Trained on loans from 2007 to 2013 (172,988), validated on 2014 (162,570),
tested on 2015 (282,787).

| AUC | Validation (2014) | Test (2015) |
|---|---|---|
| Logistic regression baseline | 0.6695 | 0.6755 |
| XGBoost | 0.6835 | 0.6869 |
| Reference: the lender's own interest rate | 0.6577 | 0.6784 |

XGBoost beats the baseline by 0.0114 on the test year. It never sees the
lender's grade or interest rate, and still ranks the test year slightly
better than the interest rate does. An AUC near 0.69 is modest, which is
normal for this dataset.

### Decisions

Cut-offs were chosen on the 2014 validation loans.

| Decision | Score | Share of loans | Defaulted |
|---|---|---|---|
| approve | below 0.15 | 66.8% | 9.2% |
| review by a person | 0.15 to below 0.30 | 29.0% | 21.4% |
| decline | 0.30 and above | 4.2% | 33.1% |

### Tests

With the database running, 204 tests pass and cover 65% of the code
(2026-12-22). Without it, 188 pass and 16 are skipped. At the end of week 3
it was 140 and 16. At the end of week 2, with the database running, 118 tests
passed and covered 70% of the code. The untested part is the scripts
that need an outside service: downloading the data and the regulation,
loading PostgreSQL and Pinecone, and training the models. At the end of
week 2, a fresh install from `requirements.txt` into a new environment passed
102 tests. The other 16 were skipped because that copy had no database.

Sources: [reports/lending_metrics.json](reports/lending_metrics.json),
[docs/lending_data_notes.md](docs/lending_data_notes.md) and
[docs/lending_model_notes.md](docs/lending_model_notes.md).

## Run it yourself

You need Python 3.12, PostgreSQL, and a free Kaggle account.

### 1. Setup

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env   # then fill in your values
```

### 2. Get the data and build the tables

```bash
createdb second_opinion
python -m second_opinion.domains.lending.download
python -m second_opinion.domains.lending.load_to_postgres
psql -d second_opinion -f sql/lending/02_clean_table.sql
```

### 3. Train the models

```bash
python -m second_opinion.domains.lending.train_models
```

This writes the results to `reports/lending_metrics.json` and saves the
XGBoost model to `models/`. Add `--upload` to also copy the model to S3.

### 4. Score a loan

From the command line, with a loan id from the clean table:

```bash
python -m second_opinion.domains.lending.scorer 46724420
```

Or through the API:

```bash
uvicorn second_opinion.api.main:app --reload
```

Open http://127.0.0.1:8000/docs to try it in the browser, or send the example
request from a second terminal:

```bash
curl -X POST http://127.0.0.1:8000/score -H "Content-Type: application/json" -d @examples/lending_application.json
```

Each scored request is saved as a row in the `decisions` table.

### 5. Load the policy documents (week 2)

This needs a free Pinecone account and its key in `.env`.

```bash
python -m second_opinion.domains.lending.fetch_policies
python -m second_opinion.domains.lending.index_policies
python -m second_opinion.domains.lending.index_policies "What must a lender tell an applicant when it denies a loan?"
```

The first command downloads Regulation B, the second stores it in Pinecone
as 222 chunks, and the third searches it. In a check of 12 questions, the
expected section was in the top 5 results for all 12 and was the first
result for 9. See [docs/lending_rag_notes.md](docs/lending_rag_notes.md).

### 6. Ask about the rules (week 2)

This needs a Claude API key in `.env`.

```bash
python -m second_opinion.domains.lending.ask_policy "Can a lender consider the age of an applicant?"
```

Claude answers only from the passages that were found and cites each one.
Code flags answers whose citations point to nothing. In a check of 15 questions, all
12 that Regulation B covers were answered from the expected section, and the
model said it did not know for the 3 it does not cover. This is a small
check. Its limits are in [docs/lending_rag_notes.md](docs/lending_rag_notes.md).

### 7. Run the review agent (week 2)

```bash
python -m second_opinion.domains.lending.review examples/lending_application.json
```

The agent scores the loan, finds the rules that apply, checks the decision
and its reasons against them, and says whether a person has to look. In a
small check, it raised a concern on all 5 declines with a planted mistake and
on none of the 4 real loans. The steps and limits are in
[docs/lending_agent_notes.md](docs/lending_agent_notes.md).

### 8. Decide a waiting case (week 2)

Start the API as in step 4 and open http://127.0.0.1:8000/docs.

1. `POST /reviews` with the content of `examples/lending_application.json`.
   The model declines this loan, so the answer has `"status": "waiting"`.
2. `GET /reviews/waiting` lists the cases that need a person.
3. `POST /reviews/{case_id}/decision` with a choice, your name and a note.

The case stays saved if the API stops while it waits. Each case is a row in
the `case_reviews` table, with the model's decision and the final decision.

### 9. Call the risk model as an MCP tool (week 2)

```bash
python examples/call_mcp_tool.py
```

This starts the MCP server, lists its tools, scores the example loan, and
shows that the same loan with an age added is refused. To use the tool from
an AI app, let the app start this command, with the full path to the Python
in `.venv` and `PYTHONPATH` set to the project folder:

```bash
python -m second_opinion.api.mcp_server
```

### 10. See the traces (week 2, optional)

Put a LangSmith key in `.env` and run the agent again. Each run appears at
https://smith.langchain.com in the project `second-opinion`, with every step,
its time and its cost. The application and the reviewer's name and note are
hidden before anything is sent. Set `LANGSMITH_TRACING=false` to turn it off.

### 11. Repeat the week 3 evaluation (optional)

```bash
python -m second_opinion.domains.lending.reason_baselines     # word list and Claude
python -m second_opinion.domains.lending.reason_comparison    # one table for all four
python -m second_opinion.domains.lending.citation_check my_run
```

The two notebooks in `notebooks/` need a GPU. They ran on Kaggle with the
GPU T4 accelerator and internet turned on.

### 12. Run it in Docker (week 4)

With Docker Desktop running, one command starts the API and its own
PostgreSQL. It needs the trained model in `models/` and a `.env` file with
`POSTGRES_PASSWORD` set.

```bash
docker compose up --build
```

Then open http://127.0.0.1:8000/docs. `docker compose down` stops it and
keeps the data. `docker compose down -v` also deletes the data.

### 13. Deploy to AWS (week 4)

This creates things that cost money, about $1.65 a day. It needs an AWS
sign-in, Docker running, and the model uploaded to your S3 bucket.

```bash
deploy/aws/put_secrets.sh   # copies the keys from .env, encrypted
deploy/aws/deploy.sh        # creates everything and prints the address
deploy/aws/destroy.sh       # deletes everything again
```

Callers send the key from `API_KEY` in `.env`:

```bash
curl -X POST https://YOUR-ADDRESS.cloudfront.net/score \
  -H "X-API-Key: YOUR-KEY" -H "Content-Type: application/json" \
  -d @examples/lending_application.json
```

After that, every push to main that passes the checks is deployed by GitHub
Actions. See [docs/deployment_notes.md](docs/deployment_notes.md) for the
parts, the cost and how GitHub signs in to AWS without a stored password.

### 14. Try the second domain: healthcare (week 4)

```bash
python -m second_opinion.domains.healthcare.download       # public, de-identified data from UCI
python -m second_opinion.domains.healthcare.train_models
python -m second_opinion.domains.healthcare.scorer examples/healthcare_discharge.json
python -m second_opinion.domains.healthcare.fetch_policies # public rules from the eCFR site
python -m second_opinion.domains.healthcare.index_policies # into Pinecone, namespace healthcare
python -m second_opinion.domains.healthcare.review examples/healthcare_discharge.json
```

With the API running, send the same example to `/healthcare/score` or to
`/healthcare/reviews`. The numbers and the limits are in [docs/healthcare_notes.md](docs/healthcare_notes.md).
This is a demo, not a medical tool.

### 15. Run the tests

```bash
ruff check .                   # code style
pytest
pytest --cov=second_opinion   # with coverage
```

Tests that need the database or the trained model are skipped when those are
not available.

## Project layout

```
second_opinion/
  tracing.py      sends traces to LangSmith without private data
  api/
    main.py       FastAPI app with the /score endpoint
    audit.py      writes every decision to PostgreSQL
    reviews.py    endpoints to review a case and to decide it
    healthcare.py the endpoints that score and review a hospital discharge
    static/review.html  the reviewer's screen, one page with plain JavaScript
    access.py     the API key check and the request limit
    mcp_server.py offers the risk model as a tool for AI apps
  model/          shared by every domain
    train.py      builds the baseline and the XGBoost model
    explain.py    SHAP contributions and top risk factors
    score.py      scores one case and gives its reasons
  features/
    split.py      time based split
    split_groups.py  split that keeps each person in one part
  evaluation/
    classification.py  accuracy, precision, recall and F1
    claim_support.py   a judge model checks a claim against its cited passages
  agent/
    graph.py         the review agent, a LangGraph graph
    cases.py         stores cases and the person's choice
  rag/
    chunking.py      splits policy documents into chunks
    vector_store.py  stores and searches chunks in Pinecone
    llm.py           creates the language model from one setting
    answer.py        answers from passages and checks the citations
  data_loading/
    storage.py    upload to and download from S3
  domains/
    healthcare/   the second domain: hospital readmission (cleaning, features, decision,
                  reasons, its rules, and its part of the review agent)
    lending/
      download.py          downloads the raw file from Kaggle
      load_to_postgres.py  copies the raw file into PostgreSQL
      loader.py            reads loans from the file or the database
      features.py          target, features, leakage list, engineered features
      train_models.py      trains both models, records AUC, saves the model
      reason_codes.py      plain language names for the features
      scorer.py            scores one loan with the saved model
      schema.py            the fields of a loan application and their rules
      decision.py          turns a score into approve, review or decline
      fetch_policies.py    downloads Regulation B
      index_policies.py    loads the policy chunks into Pinecone
      retrieval_check.py   checks that searches find the right section
      ask_policy.py        answers a question about the rules, with citations
      answer_check.py      runs real questions and records the results
      review.py            runs the agent on one loan application
      agent_check.py       tests the agent on real loans and planted mistakes
      protected_terms.py   word list for the guardrails
      reason_labels.py     the three labels for a decline reason
      label_reasons.py     lets a person label the test reasons
      label_agreement.py   compares the person's labels with the first labels
      reason_classifiers.py  the prompt and the ways to label a reason
      reason_baselines.py  scores the word list and Claude on the test set
      reason_training_data.py  makes the training data and keeps test reasons out
      reason_comparison.py  one table for all four classifiers
      citation_check.py    checks that cited rules support the agent's claims
      policies/            Regulation B as text files
sql/lending/      SQL to explore the data and build the clean table
docs/             notes on data and model decisions
examples/         an example request and an MCP client
evals/            test sets, never used for training
training/         training and validation data for fine tuning
notebooks/        notebooks that need a GPU, run on Kaggle
reports/          recorded results from real runs
tests/            pytest tests
.github/workflows/ci.yml  the checks GitHub runs on every push
ruff.toml         settings of the code style check
Dockerfile        builds the image that runs the API
docker-compose.yml  starts the API and a database together
.dockerignore     keeps secrets, data and models out of the image
deploy/aws/       the AWS setup as one file, and scripts to create and delete it
requirements.txt      what the programs need to run
requirements-dev.txt  adds the tools for testing
data/, models/    local data and model files, ignored by Git
```

## Main design decisions

| Decision | Reason |
|---|---|
| Time based split | The model is tested on loans newer than the ones it learned from, as in real use. |
| Only finished loans | A loan without a known outcome has no label. |
| Only 36 month loans up to 2015 | Newer loans and 60 month loans had not all finished when the data ends. |
| The lender's grade and interest rate are not features | A second opinion should not copy the first one. |
| Location is not a feature | Zip code and state can stand in for protected groups. The API rejects them. |
| Raw table kept as text | The raw table stays an exact copy of the file. Types are fixed in SQL. |
| Fields never empty in training are required by the API | The model cannot handle them missing. |
| The agent cannot change a score or a decision | The model decides the same way every time, and a person makes the risky calls. |
| A graph with steps, not one big prompt | Each step can be tested alone, and the language model is used only where judgment is needed. |
| Guardrails in code | A prompt is a request. Code is a rule. |
| Private data is hidden in traces | Traces leave the computer. |
| The reviewer's screen writes text, never HTML | A case or a review cannot inject code into the page. |
| Fairness is measured per group, after scoring | Leaving a column out of the model does not make the result equal. |
| Each domain has its own list of protected characteristics | Age is protected in lending. In medicine it is a clinical fact, so the model may use it, and a person looks when it drives a score. |
| Healthcare is split by patient, not by time | The data has no dates, and one patient has several stays. |
| The cloud setup is one file | It can be reviewed, deleted to save money, and recreated with one command. |
| GitHub signs in to AWS without a stored password | OpenID Connect gives rights for one hour to one branch of one repository. |

The details are in the notes on the [data](docs/lending_data_notes.md), the
[model](docs/lending_model_notes.md), the [policy search](docs/lending_rag_notes.md)
and the [agent](docs/lending_agent_notes.md).

## Limits of version 1

- 60 month loans and joint applications are not covered.
- No tuning of the XGBoost settings.
- Only a first look at how well scores match real default rates.
- The fairness check found gaps and nothing was done about them yet. For
  lending it could only use region and income, because the data has no
  protected attributes.
- The healthcare data is from 1999 to 2008 and only covers patients with
  diabetes. More than half of its stays land in review, too many for a real
  hospital. Its rules are about process, not medicine.
- The request limit is counted in memory, per container.
- The public address uses plain HTTP between CloudFront and the load
  balancer, inside AWS.
- The checks of the agent are small and use obvious mistakes.
- Claude wrote most of the week 3 test set and all of the training data, and
  no real decline notices were used.
- The fine tuned model is not part of the live agent.
- The guardrails use a word list, which can miss unusual wording.
- There is no login, so the name of a reviewer is not proof of who decided.
- The reasons describe what the model did. They do not prove what causes a
  default.
- Every loan in the data was approved by the lender, so the model has never
  seen a rejected application.

## Rules

- No keys in the repo. They live in `.env`, which Git ignores.
- Every number in this README comes from a real run.
