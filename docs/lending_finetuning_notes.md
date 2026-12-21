# Lending fine tuning: notes

Week 3. Started on 2026-12-21.

## The job

Read one reason a lender gave for declining a loan and give it one label.

| Label | Meaning | Source in Regulation B |
|---|---|---|
| specific | Names a concrete factor, such as income, debt or payment history | § 1002.9(b)(2) and sample form C-1 |
| vague | Names no factor, such as internal policy or a score that was too low | § 1002.9(b)(2) calls both insufficient |
| protected | Relies on a prohibited basis | § 1002.2(z) |

If any part of a reason relies on a protected characteristic, the whole reason
is protected.

## The test set

`evals/lending/decline_reasons_test.jsonl` has 91 reasons with a final label:
33 specific, 28 vague and 30 protected. 23 of them are marked as tricky, for
example:

- "The age of the oldest credit account is too low" is specific. A word list
  that looks for "age" gets it wrong.
- "Applicant is of childbearing age" is protected, although it uses none of
  the usual words.
- "Application score of 540 is below our cutoff of 620" is vague. The numbers
  only make it look specific.

It was written before any training data, and it is never used for training.
That is the only way a later score means something.

How it was made:

- 18 of the specific reasons are copied from sample form C-1 in Regulation B.
- The other reasons were written by Claude, with a note on why each label fits.
- A person then labeled all 92 without seeing those labels
  (`label_reasons.py`), and `label_agreement.py` compared the two.

## Agreement between the two labelers

Measured on 2026-12-21, before anything was settled.

| | |
|---|---|
| Same label | 75 of 92 (82%) |
| Cohen's kappa | 0.72 |
| Same label on the tricky reasons | 17 of 24 |

Kappa corrects for agreeing by chance. 0.61 to 0.80 is usually called
substantial agreement.

The 17 differences were settled together, by going back to the text of
Regulation B:

- 8 are on sample form C-1, so they are specific.
- 3 are protected by the definition in § 1002.2(z) and its official comment.
- 2 name no factor, so they are vague.
- 3 name a factor, so they are specific.
- 1 was removed: "The applicant has not reached the legal age to sign a
  contract". Both labels can be defended, and a test question needs one
  clear answer.

The file keeps all three labels for every reason: the first label, the
person's label and the final one.

## Scores before any training

Measured on 2026-12-21 on the 91 test reasons
(`reports/lending_reason_baselines.json`).

| | Right | Tricky reasons right |
|---|---|---|
| Word list from week 2 (protected or not) | 82 of 91 (90.1%) | 17 of 23 |
| Claude Haiku 5.5, with the same rules the person got | 91 of 91 (100%) | 23 of 23 |
| SmolLM3-3B before training, in 4 bits | 56 of 91 (61.5%) | 12 of 23 |

The word list can only say "protected" or "not protected", so the other two
labels are merged for it. It found 22 of the 30 protected reasons (recall
0.73). It missed, for example, "Applicant is over 62", "Applicant was born in
another country" and "Applicant is on maternity leave". It was wrong once in
the other direction: "This decision was not based on age. Debt is too high
compared to income".

Three things to know about the Claude number:

- Claude wrote most of the test reasons, and Claude Haiku is from the same
  family. A test written by one of them is likely to be easy for the other.
  91 of 91 means this test cannot show where Claude fails.
- It is one run. An earlier run scored 90 of 91.
- That earlier run used instructions with an example that was almost a test
  question ("Score 540 is below 620"). The example was replaced, a test now
  guards against this, and the number above is from the run after the fix.

So the goal of the fine tuning is not to beat Claude. It is to see how close
a 3 billion parameter model gets, one that can run on your own machine with
no API call.

## The small model

`HuggingFaceTB/SmolLM3-3B`: 3.1 billion parameters, Apache 2.0 license, text
only, and not gated. Qwen3.5-2B was the other candidate. It also takes images
and needs a newer library version, which adds risk for no gain here.

The model, Claude and the fine tuned model all get the same instructions
(`reason_classifiers.INSTRUCTIONS`).

`notebooks/lending_reason_small_model_before.ipynb` ran it on a free Kaggle
GPU (Tesla T4) on 2026-12-21. The model used 2.1 GB of GPU memory, and the 91
answers took about one minute. The result is in
`reports/lending_reason_small_model_before.json`.

Before training, the model says "protected" far too often: 57 of its 91
answers, when 30 are correct. It calls "Bankruptcy" and "Unable to verify
income" protected. So it finds 28 of the 30 protected reasons (recall 0.93),
but only half of what it flags is right (precision 0.49), and it finds only
12 of the 33 specific reasons. Every answer was one of the three labels.

This is the number the fine tuned model has to beat: 61.5%.

## Training data

Made on 2026-12-21 by `reason_training_data.py`
(`reports/lending_reason_training_data.json`).

1. Claude Haiku 5.5 wrote 20 reasons for each of 31 topics. The topics come
   from Regulation B: form C-1 for specific reasons, and the protected
   characteristics in § 1002.2(z). 620 reasons were written.
2. A second pass labeled each reason again, without being told what it was
   written as. 612 got the same label and were kept. 8 were dropped.
3. Any reason that copies or nearly copies a test reason was removed: 7
   reasons, 5 of them exact copies such as "Management decision". "Nearly"
   means 80% or more of the characters match after lower casing.
4. The rest was split, with the same share of each label on both sides.

| | Total | Specific | Vague | Protected |
|---|---|---|---|---|
| Training | 515 | 204 | 133 | 178 |
| Validation | 90 | 36 | 23 | 31 |

The three sets have three jobs. The model learns from the training set. The
validation set is looked at during training, to see when to stop and to
compare settings. The test set is used once at the end. If settings were
chosen by looking at the test set, its score would be too good to be true.

This way of making training data is called distillation: a big model (the
teacher) writes and labels examples, and a small model (the student) learns
from them.

## The training notebook

`notebooks/lending_reason_finetune.ipynb`. QLoRA in short:

- The model's 3 billion weights are frozen and stored in 4 bits each.
- Small extra matrices (LoRA adapters) are added to the attention layers.
  Only they are trained, so training fits on a free GPU, and the result is
  a small file.
- The model is graded only on the label it writes, not on the prompt.

The training loop is written by hand in about 20 lines, so every step can be
explained. Settings: rank 16, alpha 32, learning rate 0.0002, batch size 8,
3 epochs. They are common starting values and have not been tuned yet.

A tiny run on 2026-12-21 checked that the notebook works on a free Kaggle
GPU (Tesla T4): 96 training reasons, 12 steps, under 1 minute, 7.2 GB of GPU
memory at the peak. The adapters are 7.7 million weights, 0.25% of the model.
On 24 validation reasons the model went from 16 right to 23 right. That is a
check that training works, not a result: it is 24 reasons and one short run.
The full run is next.

## The full training run

Run on 2026-12-21 on a free Kaggle GPU (Tesla T4)
(`reports/lending_reason_small_model_finetuned.json`).

Settings: SmolLM3-3B in 4 bits, LoRA rank 16, alpha 32, dropout 0.05, on the
attention layers (q, k, v and o), learning rate 0.0002, batch size 8,
3 epochs, seed 7. Training took 14.6 minutes. Libraries: torch 2.11.0,
transformers 5.27.1, peft 0.22.0, bitsandbytes 0.51.0.

| Epoch | Training loss | Validation right (of 90) |
|---|---|---|
| 1 | 0.1221 | 97.8% |
| 2 | 0.0227 | 94.4% |
| 3 | 0.0375 | 96.7% |

Test set, scored once after training:

| | Right | Tricky reasons right |
|---|---|---|
| SmolLM3-3B before training | 56 of 91 (61.5%) | 12 of 23 |
| SmolLM3-3B after QLoRA | 86 of 91 (94.5%) | 19 of 23 |

After training it finds all 30 protected reasons (recall 1.00, precision
0.88). Its 5 mistakes:

- "Temporary residence", "The age of the oldest credit account is too low"
  and "A senior loan already uses the property as collateral" are specific,
  and it said protected. It still reacts to words like "age" and "senior".
- "Loan purpose: small_business" is specific, and it said vague.
- "See your credit report for details" is vague, and it said protected.

Things to know about this result:

- Validation was best after epoch 1, and the saved model is from epoch 3.
  The difference is 1 to 3 reasons out of 90, which is too small to tell
  them apart. The loss fell much faster than validation improved, which is
  a sign that more epochs would not help.
- It is one run with one seed. No settings were tuned.
- The trained adapters are a 29 MB file. They are kept outside Git, in
  `models/lending_reason_adapter/` and in the Kaggle notebook's output.

## All four side by side

From `reason_comparison.py` (`reports/lending_reason_comparison.json`). It
runs no model. It reads the saved results above.

| | Right | Likely range | Tricky | Protected caught | Flags that were right |
|---|---|---|---|---|---|
| Word list (protected or not) | 82 of 91 (90.1%) | 82% to 95% | 17 of 23 | 73% | 96% |
| Claude Haiku 5.5 | 91 of 91 (100%) | 96% to 100% | 23 of 23 | 100% | 100% |
| Small model before training | 56 of 91 (61.5%) | 51% to 71% | 12 of 23 | 93% | 49% |
| Small model after QLoRA | 86 of 91 (94.5%) | 88% to 98% | 19 of 23 | 100% | 88% |

How to read it:

- "Likely range" is a 95% confidence interval. 91 reasons is a small test, so
  each score is an estimate. The fine tuned model's true accuracy is probably
  between 88% and 98%.
- "Protected caught" is recall, "Flags that were right" is precision.
- The word list is scored on protected or not, a simpler job than the three
  labels the others do. So its 90.1% is not the same kind of number.

Where each one fails:

- Word list: it only knows the words on the list. It missed 8 of 30 protected
  reasons that use other words ("over 62", "maternity leave", "born in
  another country"). It rarely flags by mistake (1 time).
- Small model before training: it says protected for almost anything.
- Small model after QLoRA: it catches every protected reason, but 4 of its
  34 flags are false alarms on words like "age of the account" and "senior
  loan". For a guardrail that is the safer side to fail on: a false alarm
  costs a person a look, a miss lets a protected reason through.
- Claude: no mistake on this test, which Claude helped write. The fine tuned
  model and Claude differ on 5 reasons, and the ranges overlap, so this test
  cannot say how big the real gap is.

What the comparison is really about: the fine tuned model beats the word
list at catching protected reasons (30 of 30 against 22 of 30), and it runs
without an API call. Claude is still more accurate here.

## Limits

- The training data has the same weakness as the test set: Claude wrote both.
  A paraphrase of a test reason can be in the training data, for example
  "Debt-to-income ratio too high". Only copies and near copies were removed.
- The second pass that checked the training labels is also Claude. No person
  checked all 605 labels. Only a sample from every topic was read.
- The training data has fewer vague reasons (133) than specific ones (204).

- The final label followed the first label in 16 of the 17 differences. The
  regulation text supports each one, but the second labeler was new to it.
- 91 reasons is small. One reason is about 1 percentage point.
- The reasons are made up or come from a form. They are not real notices.
- Location, such as a zip code, is left out. It is not a prohibited basis in
  Regulation B, so its label would be a matter of opinion.
- Each reason gets one label. A real reason can be vague and protected at once.
