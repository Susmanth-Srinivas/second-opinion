# Lending review agent: notes

Built and measured on 2026-12-16.

## The steps

```mermaid
flowchart LR
    A[score_case] --> B[find_rules] --> C[run_checks] --> D[write_review] --> E[check_citations]
    E -- bad citation, first time --> D
    E -- ok, or second time --> F[finish]
```

| Step | What it does | Uses a language model |
|---|---|---|
| score_case | XGBoost score, decision and top reasons, the same code as the API | No |
| find_rules | Searches Regulation B with fixed questions for this decision | No |
| run_checks | Checks that code can do with certainty | No |
| write_review | Claude compares the decision and reasons with the rules | Yes |
| check_citations | Every citation must point to a passage that was found | No |
| finish | Decides whether a person has to look, and lists why | No |

A person is needed when the decision is review or decline, a code check
fails, Claude raises a concern, or the citations are still wrong after two
tries. The agent never changes the score or the decision.

Claude sees the score, the decision, the reasons and the check results. It
does not see the rest of the application.

## Agent check

`agent_check.py` runs 4 real loans and 5 declines with a planted mistake.

| | Result |
|---|---|
| Planted mistakes where Claude raised a concern | 5 of 5 |
| Real loans where it raised no concern | 4 of 4 |

The planted reasons were: the score was too low, internal policy, age,
marital status, and public assistance income.

The first version of this check was unfair. The planted reasons had a made up
feature name, so a code check failed and told Claude where to look. Now they
carry a real feature name, all code checks pass, and Claude has to find the
problem in the wording alone. The numbers above are from the fair version.

Limits: 9 cases, one run, and the planted mistakes are obvious ones. This
shows the agent is not a rubber stamp. It does not measure how well it finds
subtle problems.

## Known gaps

- The code check for protected characteristics looks at the model's feature
  names. It does not read the wording of a reason. Claude does that part.
- `credit_history_years` and account ages can be linked to a person's age.
  Regulation B has special rules for older applicants. No fairness test has
  been done.
- Some loans are for a small business. Regulation B has other notice rules
  for business credit, which the agent mentions but does not apply.
- Nothing pauses for a person yet. That is the next step.

This is a portfolio project, not legal advice or a compliance tool.
