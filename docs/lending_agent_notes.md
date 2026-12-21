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
| Explanations sent back once by the guardrail | 1 of 9 |
| Explanations still wrong after the second try, so blocked | 0 of 9 |

The word list is measured on its own. Claude is not told its result.

The check was run several times, and the answers differ a little each time.
Claude raised the right concerns in every run. The number of explanations
sent back was 0, 3 and 1 of 9. All were fixed on the second try. One of the
3 was a false alarm: "the age of the oldest installment account". The word
list now allows that wording. A final block has only been seen in the tests.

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

## Tracing

Every run of the agent is sent to LangSmith as a trace. It shows each step,
its time, and the tokens used. `second_opinion/tracing.py` sets this up.

Measured from the 9 traces of the agent check on 2026-12-16:

| | |
|---|---|
| Time for one review, median | 6.9 seconds (2.9 to 14.6) |
| Time to find the rules, median | 1.6 seconds |
| Time for one Claude answer, median | 5.0 seconds |
| Tokens for all 9 reviews | 90,154 in, 8,628 out |
| Cost of all 9 reviews | $0.0133, about $0.0015 each |

The slowest review was the one that was sent back, because Claude was asked
twice.

Traces leave the computer, so private data is removed first:

- The application, the exact value behind a reason, and the name and note of
  the reviewer are replaced with "[hidden]".
- Errors are cut down to their type, because the full text can contain values.
- This was checked by reading real traces back and searching them for the
  income, the loan amount and the reviewer name.
- The reasons stay readable, for example "Credit score is lower than typical".
- The tests never send traces.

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

## Do the citations support the claims? (week 3)

Week 2 checks in code that each citation points to a passage that exists.
That does not show the passage says what the review claims. This check does.

How it works (`citation_check.py`, `reports/lending_citation_check_before_1.json`):

1. The agent reviewed 6 cases: the example loan and the 5 planted mistakes.
2. Each review was split into sentences. A sentence with a citation is a claim.
3. A judge model read each claim next to the passages it cites and answered
   supported, partly or not supported. The judge is Claude Sonnet 5.5, a
   different and stronger model than the one that wrote the reviews.
4. The judge itself was tested first on 14 claims with a known answer
   (`evals/lending/judge_calibration.jsonl`). It got 14 of 14.

Result on 2026-12-21, one run:

| Sentences with a citation | Supported | Partly | Not supported |
|---|---|---|---|
| 32 | 18 | 10 | 4 |

Another 14 sentences had no citation and were not judged.

What the 14 that are not fully supported look like:

- Most mix a rule with a statement about the case or advice to the reviewer,
  and put a citation on the whole sentence. Example: "The reviewer should
  confirm ... that it was sent within 30 days [4]". The passage has the 30
  days, not the advice.
- Some cite the wrong passage. One review said a factor "falls under a
  prohibited basis [16]". Passage 16 forbids using a prohibited basis, but
  the list of them is in passage 21.
- One overstated a rule: it said reasons must include "the factor that fell
  furthest below the comparison average". The passage gives that as one
  acceptable method, not a requirement.

So the week 2 code check passed all 6 reviews, and this check still found
that 14 of 32 cited sentences claim more than their passage says.

### The fix, and what it changed

The agent's instructions told it to cite "after each statement about a
rule". It put citations on advice and on facts about the case too. The new
instructions say: cite only a sentence that states what a rule says, cite
the passage that contains it, say no more than the passage says, and write
case facts and advice in their own sentences without a citation.

The same check was run twice before and twice after the change, on the same
6 cases, all on 2026-12-21:

| Run | Cited sentences | Supported | Partly | Not supported | Uncited sentences |
|---|---|---|---|---|---|
| Before, run 1 | 32 | 18 | 10 | 4 | 14 |
| Before, run 2 | 29 | 17 | 9 | 3 | 15 |
| After, run 1 | 16 | 15 | 1 | 0 | 26 |
| After, run 2 | 20 | 16 | 4 | 0 | 25 |

Together: 35 of 61 supported before (57%), 31 of 36 after (86%). No
sentence was judged not supported after the change. The agent still raised
a concern on all 5 planted mistakes in every run, and every review still
passed the week 2 citation check in code.

What to keep in mind:

- The agent now cites about half as often. The share went up because it
  stopped citing sentences that are not about a rule, not because it knows
  the rules better. That is the intended effect, but sentences without a
  citation are not judged at all.
- The new instructions were written after reading the failures on these
  same 6 cases. A fair test of the fix needs cases it has not seen.
- The 5 remaining "partly" sentences mostly still mix a rule with advice in
  one sentence.
- The 4 real loans of the week 2 agent check were not run again, because
  PostgreSQL was not running.

Limits: 6 reviews, 5 of them planted cases, so this is not what a normal day
of loans looks like. One judge and one run. The 14 examples for the judge
are few and clear cut, so 14 of 14 does not prove it is right on hard cases.
