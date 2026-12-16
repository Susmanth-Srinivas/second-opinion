# Lending review agent: notes

Built and measured on 2026-12-16.

## The steps

```mermaid
flowchart LR
    A[score_case] --> B[find_rules] --> C[run_checks] --> D[write_review] --> E[check_review]
    E -- bad citation or blocked word, first time --> D
    E -- ok, or second time --> F[finish]
```

| Step | What it does | Uses a language model |
|---|---|---|
| score_case | XGBoost score, decision and top reasons, the same code as the API | No |
| find_rules | Searches Regulation B with fixed questions for this decision | No |
| run_checks | Checks that code can do with certainty | No |
| write_review | Claude compares the decision and reasons with the rules | Yes |
| check_review | Every citation must point to a passage that was found, and the explanation may not name a protected characteristic | No |
| finish | Decides whether a person has to look, and lists why | No |

A person is needed when the decision is review or decline, a code check
fails, Claude raises a concern, or the citations or the wording are still
wrong after two tries. The agent never changes the score or the decision.

Claude sees the score, the decision, the reasons and the check results. It
does not see the rest of the application.

## Guardrails

A guardrail is a fixed rule in code around the language model. It does not
depend on the model behaving well.

| Where | What is stopped |
|---|---|
| Input | The request has a fixed list of fields. Age, marital status, zip code and any other unknown field are refused |
| Reasons | A reason that names a protected characteristic fails a check, and the case goes to a person |
| Explanation | Claude's explanation may not name one either. It is sent back once, then replaced with a fixed text, and the case goes to a person |

Concerns may name a protected characteristic, because their job is to report
that one was used.

The words are in `protected_terms.py`: race or color, religion, national
origin, sex, marital status, age, public assistance income, and location.
Location is not on the list in Regulation B, but it can stand in for race.

## MCP tool

`api/mcp_server.py` offers one tool, `score_loan`, over MCP. An AI app can
find it, read what it needs, and call it. It uses the same scoring code, the
same input rules and the same audit log as the API. It returns the decision
and `needs_human`, and it cannot approve a waiting case.

`examples/call_mcp_tool.py` was run for real on 2026-12-16 from another
folder. The example loan was scored (0.554, decline), and the same loan with
an age added was refused.

## Agent check

`agent_check.py` runs 4 real loans and 5 declines with a planted mistake.

| | Result |
|---|---|
| Planted mistakes where Claude raised a concern | 5 of 5 |
| Real loans where it raised no concern | 4 of 4 |
| Planted reasons with a protected characteristic stopped by the word list | 3 of 3 |
| Explanations that had to be blocked | 0 of 9 |

The word list is measured on its own. Claude is not told its result. No
explanation had to be blocked in this run, so that guardrail is only proven
by the tests with a stand-in model.

The planted reasons were: the score was too low, internal policy, age,
marital status, and public assistance income.

The first version of this check was unfair. The planted reasons had a made up
feature name, so a code check failed and told Claude where to look. Now they
carry a real feature name, all code checks pass, and Claude has to find the
problem in the wording alone. The numbers above are from the fair version.

Limits: 9 cases, one run, and the planted mistakes are obvious ones. This
shows the agent is not a rubber stamp. It does not measure how well it finds
subtle problems.

## Waiting for a person

When a person is needed, the graph stops at `ask_person` and LangGraph saves
its state in PostgreSQL. The case can wait for minutes or days. When the
person answers, the graph continues from the saved state. The score, the
search and the Claude review are not run again.

| Endpoint | What it does |
|---|---|
| `POST /reviews` | Reviews an application. A risky case is saved and waits |
| `GET /reviews/waiting` | Lists the cases that wait for a person |
| `GET /reviews/{case_id}` | Shows one case |
| `POST /reviews/{case_id}/decision` | Records approve or decline, a name and a note |

Every case is one row in the `case_reviews` table. It keeps the decision of
the model and the final decision side by side, so it is always visible when a
person overruled the model. A clean approval is stored as decided by the
model.

- A name and a note of at least 10 characters are required.
- A decided case cannot be changed. The API answers 409, and the database
  update only matches cases that are still waiting.
- A step that pauses runs again from its first line when it continues. So the
  case is saved in its own step before the pause, or it would be saved twice.

Tested for real on 2026-12-16: the API was stopped while a declined loan was
waiting and started again. The case was still in the list and could be
decided.

## Known gaps

- The guardrails use a word list. It can miss an unusual wording, and it can
  block a harmless sentence. It does not find features that stand in for a
  protected characteristic.
- The loan purpose can be "wedding" or "medical", which says something
  personal about the applicant. This has not been studied.
- The note a reviewer writes is not checked by the guardrails.
- `credit_history_years` and account ages can be linked to a person's age.
  Regulation B has special rules for older applicants. No fairness test has
  been done.
- Some loans are for a small business. Regulation B has other notice rules
  for business credit, which the agent mentions but does not apply.
- The reviewer types their own name. There is no login, so the name is not
  proof of who decided.
- If two people answer the same case at the same moment, the database keeps
  only the first answer. Nobody is told that someone else has the case open.

This is a portfolio project, not legal advice or a compliance tool.
