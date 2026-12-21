# Healthcare domain: hospital readmission

Built on 2026-12-21 (week 4, day 5). All numbers are from
`reports/healthcare_metrics.json`.

This is a demo of how a second domain plugs into Second Opinion. It is not a
medical tool and must not be used to make decisions about real patients.

## The question

A patient with diabetes is about to leave hospital. How likely are they to
be back within 30 days? A return that soon often means something was missed
at discharge, and US hospitals are penalised for high rates.

| Score | Decision | Meaning |
|---|---|---|
| under 0.08 | `standard_discharge` | The usual discharge |
| 0.08 to 0.20 | `review` | A person looks at the case |
| 0.20 and up | `follow_up` | Arrange a follow-up before the patient leaves |

## The data

"Diabetes 130-US Hospitals for Years 1999-2008" from the UCI repository
(Clore, Cios, DeShazo and Strack, 2014, https://doi.org/10.24432/C5230J),
licensed CC BY 4.0. The paper that published it says the records were
de-identified under HIPAA before the researchers received them. There are no
names, dates or addresses. The raw file is not in Git.

- 101,766 hospital stays in the raw file.
- 2,423 stays that ended in death or hospice care are left out. Those
  patients cannot come back, so keeping them would teach the model that very
  sick means low risk. That leaves 99,343 stays.
- 11.4% of those stays were followed by a return within 30 days.

## What the model may use

20 features, all known on the day of discharge: age group, how the patient
was admitted, days in hospital, counts of lab tests, procedures, medicines
and diagnoses, the main diagnosis, blood sugar tests, diabetes medicines,
where the patient goes next, and hospital contacts in the year before.

Left out on purpose:

| Column | Why |
|---|---|
| race, gender | Protected. The API rejects them as unknown fields |
| payer_code (the insurer) | Can stand in for income |
| weight | Empty for 97% of stays |
| medical_specialty | Empty for 49% of stays |

Age is kept. In lending, age is protected. In medicine it is a clinical fact
that doctors use, so the rule differs by domain. That is why each domain has
its own feature list.

## The split

The data has no dates, so it cannot be split by time as lending is. Many
patients have several stays, so a random split would put the same patient in
training and in the test. The data is split by patient instead: 70% of
patients for training, 15% for validation, 15% for the test.

| Part | Stays | Patients | Returned within 30 days |
|---|---|---|---|
| Train | 69,470 | 48,992 | 11.45% |
| Validation | 15,022 | 10,499 | 11.39% |
| Test | 14,851 | 10,499 | 11.11% |

## Results

AUC is how often the model ranks a patient who came back above one who did
not. 0.5 is guessing, 1.0 is perfect.

| Model | Validation AUC | Test AUC |
|---|---|---|
| Logistic regression (baseline) | 0.6631 | 0.6523 |
| XGBoost (234 trees) | 0.6793 | 0.6583 |

This is a modest score, and lower than lending. Returning to hospital
depends on things this data does not hold, such as help at home and whether
the patient takes the medicine. XGBoost is only a little better than the
simple baseline, which says the limit is the data, not the model.

What the decisions mean on the test patients, which the cut-offs never saw:

| Decision | Share of stays | Returned within 30 days |
|---|---|---|
| `standard_discharge` | 35.7% | 6.1% |
| `review` | 56.4% | 12.1% |
| `follow_up` | 8.0% | 26.7% |

So the model is useful for sorting even with a modest AUC: patients it flags
for follow-up came back about four times as often as those it passed. More
than half of the stays land in `review`, which is honest about how unsure
the model is, and would be too much work for a real hospital.

## What is reused from lending, unchanged

| Shared part | File |
|---|---|
| Building and training both models | `second_opinion/model/train.py` |
| Scoring one case and explaining it with SHAP | `second_opinion/model/score.py` |
| The audit table | `second_opinion/api/audit.py` |
| The key and the request limit | `second_opinion/api/access.py` |
| Docker, CI and the deploy | no change |

What healthcare brings itself is the folder
`second_opinion/domains/healthcare/`: the data cleaning, the feature list,
the decision rule, the wording of the reasons and the shape of a case. One
shared file was added, `second_opinion/features/split_groups.py`, because
lending never needed a split by person.

## Checked end to end

In Docker with a fresh database, the example in
`examples/healthcare_discharge.json` (age 72, 3 hospital stays in the last
year) scored 0.2252, decision `follow_up`, with these reasons:

1. Hospital stays in the last year is higher than typical
2. Number of different medicines during the stay is higher than typical
3. Main diagnosis: circulatory

The decision was written to the same `decisions` table as a lending decision
made right after it. A request without the key was refused.

## Limits

- The data is from 1999 to 2008. Care has changed since.
- It only covers patients with diabetes, at the hospitals in the data.
- A stay counts as "not returned" if the patient went to a hospital outside
  the data, so the true rate is higher.
- Whether the model is equally good for different groups of patients has
  not been checked. That check would need race and gender, which are kept
  out of the model but are in the raw data.
- The cut-offs were picked by looking at the validation numbers, not from a
  cost a hospital gave.
- On AWS the healthcare endpoint answers "model not loaded" until the model
  file is uploaded. That is part of day 6.
- The agent with its policy check and human approval does not cover
  healthcare yet. That is day 6.
