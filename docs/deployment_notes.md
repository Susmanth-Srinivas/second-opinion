# Deployment notes

## Docker (week 4, day 1)

Checked on 2026-12-21 with Docker 29.9.2 on an Apple silicon Mac.

### The words

- **Image**: a packed copy of the program with everything it needs: Python,
  the libraries and the code. Built once from the `Dockerfile`.
- **Container**: a running copy of an image. It is isolated from the Mac.
- **Compose**: a file that starts several containers together. Here: the
  API and PostgreSQL.
- **Volume**: storage that outlives a container. The database files are in one.

Why: "it works on my machine" stops being a problem. The same image runs on
the Mac, in CI and in the cloud.

### What is in the image and what is not

| | In the image? | Where it comes from |
|---|---|---|
| Python 3.12, the libraries, the code | Yes | `Dockerfile` |
| API keys, the database password | No | `.env`, passed in when the container starts |
| The trained model (1 MB) | No | the `models/` folder, mounted read only |
| Loan data | No | the API does not need it |

Secrets are kept out on purpose. Anyone who gets the image can read every
file in it, so a key in an image is a leaked key. `.dockerignore` keeps
`.env` out even if a later line in the `Dockerfile` copies too much.

### Choices

- The libraries are installed before the code is copied. Docker stores each
  step as a layer and reuses it when nothing above it changed, so a code
  change rebuilds in seconds.
- The API runs as a normal user, not as root.
- The database has no port open to the Mac. Only the API can reach it, by
  the name `db`.
- The API waits for the database's health check before it starts.
- `requirements.txt` was split. Test tools and the Kaggle tool are now in
  `requirements-dev.txt` and are not installed in the image.

### What was checked

All inside Docker, with a new empty database:

- `/health` answered.
- `/score` on the example loan returned 0.554 and decline, the same as
  outside Docker.
- `/reviews` ran the whole agent (Pinecone and Claude) and the case waited
  for a person.
- The API container was restarted. The case was still waiting, a decision
  was accepted, and a second decision was refused with 409.
- The process in the container runs as `appuser`, and the Kaggle and AWS
  settings from `.env` are not passed into it.

The test rows were deleted with the test database afterwards.

### Known gaps

- The image is 1.63 GB. About 200 MB of that is a GPU library that XGBoost
  installs and the API never uses.
- The image was built for Apple silicon (arm64). A cloud server may need
  another build.
- In the cloud the model cannot come from a folder on the Mac. That is
  solved on day 3.

## CI with GitHub Actions (week 4, day 2)

CI means continuous integration: on every push, a fresh machine at GitHub
checks the code. A mistake shows up as a red cross on the commit within
minutes, and not weeks later on someone else's machine.

`.github/workflows/ci.yml` has two jobs that run side by side:

| Job | What it does |
|---|---|
| Style and tests | Installs the libraries, runs `ruff check .`, then `pytest` against a PostgreSQL that exists only for that run |
| Docker image builds | Builds the image and checks that the code in it can be imported |

Choices:

- The workflow gets no API keys. Tests use stand-ins for Claude and
  Pinecone, so CI costs nothing and cannot leak a key.
- The workflow may only read the code (`permissions: contents: read`).
- The CI database password is written in the file. That database is empty
  and is deleted after each run, so it is not a secret.
- The trained model and the loan data are not in Git, so the tests that
  need them are skipped in CI.

A rehearsal on the Mac on 2026-12-21, with a copy of the code without keys,
model or data and a throwaway PostgreSQL: 153 tests passed, 7 were skipped,
and 68% of the code was covered.

Known gaps: CI does not start the API or run a review, because that needs
the model and the keys. It does not deploy anything yet. That is day 4.
