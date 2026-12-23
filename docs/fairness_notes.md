# Fairness check

Run on 2026-12-22. Numbers are from `reports/healthcare_fairness.json` and
`reports/lending_fairness.json`.

## The question

A model can be accurate on average and still work worse for one group of
people. Leaving race or sex out of the inputs does not prevent that, because
other inputs can carry the same information. So the result has to be
measured per group.

The group is never a model input. It is read only after the model has
scored, for the test cases, to compare results.

## What is measured for each group

All of it is in `second_opinion/evaluation/fairness.py`, shared by both
domains. "Flagged" means the strictest decision: `follow_up` in healthcare,
`decline` in lending.

| Number | Plain meaning | Its usual name |
|---|---|---|
| flagged rate | How often the model flags this group | Selection rate. Equal rates are called demographic parity |
| caught rate | Of the people where the bad outcome happened, how many were flagged | True positive rate. Equal rates are called equal opportunity |
| false alarm rate | Of the people where it did not happen, how many were flagged anyway | False positive rate |
| average score next to outcome rate | Does the model expect what really happens | Calibration |
| AUC | How well it ranks people inside the group | |

These cannot all be equal at once when groups differ in how often the
outcome happens. That is a known result, so a fairness report shows the
numbers and names the trade-off. It does not end in "fair" or "unfair".

A group with fewer than 200 people is shown but left out of the gaps.

## Healthcare: return to hospital within 30 days

14,851 test stays, the same test patients as in training. Flagged means a
score of 0.20 or more.

### By race (not a model input)

| Group | Stays | Returned | Average score | Flagged | Caught | False alarm | AUC |
|---|---|---|---|---|---|---|---|
| Everyone | 14,851 | 11.1% | 11.5% | 8.0% | 19.2% | 6.6% | 0.658 |
| Caucasian | 11,177 | 11.4% | 11.6% | 7.7% | 19.6% | 6.1% | 0.657 |
| African American | 2,764 | 10.4% | 11.5% | 9.9% | 16.3% | 9.2% | 0.643 |
| Not recorded | 317 | 8.2% | 10.0% | 4.4% | 7.7% | 4.1% | 0.640 |
| Hispanic | 263 | 10.3% | 10.5% | 8.7% | 33.3% | 5.9% | 0.778 |
| Other | 229 | 9.6% | 10.0% | 6.6% | 36.4% | 3.4% | 0.725 |
| Asian | 101 | 8.9% | 9.4% | 3.0% | 0.0% | 3.3% | 0.663 |

The finding that matters is between the two large groups. African American
patients are flagged more often (9.9% against 7.7%, and the likely ranges of
8.9% to 11.1% and 7.2% to 8.2% do not overlap), although they return a
little less often. For them the model raises more false alarms (9.2%
against 6.1%) and catches fewer of the patients who really return (16.3%
against 19.6%). The average score is also further above the real rate for
them. So the model is somewhat less accurate for African American patients,
without ever seeing race.

The other groups are too small to read. The caught rate for Hispanic
patients rests on 27 patients who returned, for "Other" on 22, for Asian on 9.

### By gender (not a model input)

| Group | Stays | Returned | Average score | Flagged | Caught | False alarm | AUC |
|---|---|---|---|---|---|---|---|
| Female | 7,990 | 11.0% | 11.8% | 8.6% | 20.5% | 7.1% | 0.664 |
| Male | 6,861 | 11.3% | 11.1% | 7.2% | 17.6% | 5.9% | 0.653 |

Small gaps. Women are flagged a little more often, about 1.4 points.

### By age (a model input)

| Group | Stays | Returned | Average score | Flagged | Caught | False alarm | AUC |
|---|---|---|---|---|---|---|---|
| Under 40 | 943 | 11.1% | 11.4% | 14.6% | 43.8% | 11.0% | 0.745 |
| 40 to 59 | 4,008 | 10.5% | 10.3% | 8.1% | 22.5% | 6.4% | 0.683 |
| 60 to 79 | 7,031 | 11.2% | 11.7% | 7.4% | 16.1% | 6.3% | 0.640 |
| 80 and over | 2,869 | 11.8% | 12.7% | 7.1% | 14.4% | 6.1% | 0.629 |

This is the largest gap. The model works clearly better for younger
patients: it catches 43.8% of the returns under 40 and only 14.4% at 80 and
over, and its AUC falls with every age band. The oldest patients return most
often and are flagged least. One likely reason is that a younger patient
with many earlier hospital stays stands out, while among older patients
many have a long history.

### What follows from it

- The rule on decision support tools (45 CFR 92.210) asks a hospital to
  find such risks and lower them. This table is the "find" step.
- Ways to lower the gap, none of them done here: a separate cut-off per age
  band, more data on older patients, or inputs that describe them better.
  A different cut-off by race is not an option a hospital could simply
  take, so the first step there is to find which input carries the
  difference.
- The check on age in the review agent stays. It sends a case to a person
  whenever age is a main factor.

## Lending: default on a loan

282,787 test loans from 2015. Flagged means decline, a score of 0.30 or more.

The Lending Club data holds no race, sex or age. So this is not a fair
lending test, and the README says so. It compares the two groups the data
does have.

### By region (location is not a model input)

| Region | Loans | Defaulted | Average score | Declined | Caught | False alarm | AUC |
|---|---|---|---|---|---|---|---|
| South | 100,903 | 15.3% | 13.3% | 4.9% | 11.5% | 3.8% | 0.684 |
| West | 74,433 | 14.5% | 13.1% | 4.6% | 11.4% | 3.5% | 0.692 |
| Northeast | 57,070 | 15.1% | 12.9% | 4.6% | 10.2% | 3.5% | 0.682 |
| Midwest | 50,381 | 14.4% | 13.4% | 5.0% | 12.0% | 3.8% | 0.692 |

The model treats the four regions almost alike. The largest gap in the
decline rate is 0.4 points.

### By yearly income (income is a model input)

| Income | Loans | Defaulted | Average score | Declined | Caught | False alarm | AUC |
|---|---|---|---|---|---|---|---|
| Under $40,000 | 52,350 | 19.9% | 18.8% | 11.4% | 19.6% | 9.3% | 0.643 |
| $40,000 to $69,999 | 110,080 | 15.6% | 14.0% | 4.5% | 10.1% | 3.5% | 0.675 |
| $70,000 to $99,999 | 64,587 | 13.1% | 10.8% | 2.5% | 7.1% | 1.8% | 0.692 |
| $100,000 and over | 55,770 | 10.8% | 9.1% | 1.9% | 6.2% | 1.3% | 0.702 |

Applicants under $40,000 are declined about six times as often as those
over $100,000 (11.4% against 1.9%). Part of that is real: they default
almost twice as often. But two things are worth a reviewer's attention.
Among people who would have repaid, 9.3% of the lowest band are declined
against 1.3% of the highest. And the model ranks the lowest band worst
(AUC 0.643 against 0.702), so it is least sure exactly where it declines
most. Income is a lawful input, but income differs between protected
groups, so a gap like this is where a fair lending review would look next.

Also visible: in every row the average score is below the real default
rate. The model, trained on loans up to 2013, expects too few defaults in
2015.

## Limits

- One test set per domain and one cut-off. No ranges on the caught rate or
  the false alarm rate.
- Lending has no protected attributes at all. A real test would need them,
  or an accepted way to estimate them.
- Race in the healthcare data is recorded by the hospitals, with 5 broad
  groups and 317 stays without a value.
- Groups are looked at one at a time. Older African American women, for
  example, are not looked at as a group of their own.
- Nothing was changed in the models because of these numbers.
