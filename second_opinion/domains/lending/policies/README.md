# Lending policy documents

The public rules that the agent checks a lending decision against.

| File | What it is |
|---|---|
| `regulation_b.md` | Regulation B, Subpart A. The rule that implements the Equal Credit Opportunity Act. |
| `regulation_b_interpretations.md` | The official comments that explain how to apply each section. |
| `regulation_b_sample_notices.md` | The sample notices a lender can send, with the standard list of denial reasons. |

All three come from the government eCFR site and are in the public domain.
The version date is at the top of each file. To update them, run:

```bash
python -m second_opinion.domains.lending.fetch_policies
```

Not included: CFPB circulars 2022-03 and 2023-03 on adverse action notices.
The CFPB withdrew both in May 2025, so they are not current guidance.

Keep only public documents in this folder.
