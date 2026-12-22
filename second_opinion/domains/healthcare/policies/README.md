# Healthcare policy documents

The public rules that the agent checks a discharge decision against.

| File | What it is |
|---|---|
| `discharge_planning.md` | 42 CFR 482.43. What a hospital must do when it plans a patient's discharge. |
| `nondiscrimination.md` | 45 CFR 92.2, 92.101 and 92.210. The ban on discrimination, including when a tool supports decisions about patients. |
| `readmissions_program.md` | 42 CFR 412.150 to 412.154. The program that lowers payments to hospitals with many readmissions. |

All three come from the government eCFR site and are in the public domain.
The version date is at the top of each file. To update them, run:

```bash
python -m second_opinion.domains.healthcare.fetch_policies
```

These are federal rules for hospitals. They are not clinical guidelines, so
the agent checks the process around a discharge, not the medicine.

Keep only public documents in this folder.
