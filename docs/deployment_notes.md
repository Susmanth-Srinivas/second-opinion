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

The first run on GitHub, for commit b2a6131 on 2026-12-21, passed both jobs
in under 2 minutes.

Known gaps: CI does not start the API or run a review, because that needs
the model and the keys. It does not deploy anything yet. That is day 4.

## AWS (week 4, day 3)

Deployed and checked on 2026-12-21 in us-east-2 (Ohio).

```
internet -> load balancer -> API container (ECS Fargate) -> PostgreSQL (RDS)
                                  |
                                  +-> trained model from S3, keys from the secret stores
```

### The parts

| Part | AWS service | Why |
|---|---|---|
| Image store | ECR | Holds the Docker image. Keeps the 5 newest |
| API | ECS on Fargate | AWS runs the container, there is no server to look after |
| Public address | Application Load Balancer | Sends requests to a healthy container |
| Database | RDS PostgreSQL 17 | Managed: backups and updates are done by AWS |
| Secrets | Parameter Store and Secrets Manager | Keys and the database password, encrypted |
| Logs | CloudWatch | What the API prints, kept for 7 days |

All of it is described in `deploy/aws/stack.yml` (CloudFormation). This is
called infrastructure as code: the setup is a file in Git, so it can be
reviewed, repeated and deleted with one command.

### Security choices

- Three firewall rules form a chain: the internet may reach only the load
  balancer, only the load balancer may reach the API, only the API may reach
  the database. The database has no public address.
- No secret is in the image or in the setup file. AWS makes up the database
  password itself and hands it to the container when it starts.
- Two roles with the least rights that work. One lets AWS start the
  container (pull the image, read the secrets). The other is for the running
  API and allows one thing: reading the model file from S3.
- On day 3 the load balancer only accepted requests from one internet
  address. Day 4 replaced that with HTTPS and a key, see below.

### What was checked on the public address

- `/health` answered.
- `/score` on the example loan returned 0.554 and decline, the same as on
  the Mac and in Docker.
- `/reviews` ran the whole agent and the case waited for a person. It took
  8.2 seconds, measured once from the Mac.
- A decision was accepted and a second one was refused with 409.
- The database is not publicly reachable and is encrypted. The API's log
  had no errors.

The whole setup, with the database, was created by one run of
`deploy/aws/deploy.sh`.

### Cost

From the AWS price list for us-east-2 on 2026-12-21, running all month:

| Part | Per month |
|---|---|
| Load balancer | $16.43 |
| RDS db.t4g.micro with 20 GB | $13.98 |
| 3 public IPv4 addresses | $10.95 |
| Fargate, 0.25 vCPU and 1 GB on ARM | $8.51 |
| 1 secret | $0.40 |
| Total | about $50, or $1.65 a day |

It is not left running. `deploy/aws/destroy.sh` deletes everything, and
`deploy/aws/deploy.sh` brings it back in about 15 minutes.

### Known gaps

- The address is plain HTTP. HTTPS needs a certificate, planned for day 4.
- One container and one database in one zone. If either fails, the API is
  down until AWS replaces it.
- The container has a public address so it can reach Pinecone and Claude.
  A private network with a NAT gateway is the stricter setup, and costs
  about $32 a month more.
- The first image was built on the Mac from code that was not committed yet.
  From day 4 on, images are built by GitHub from a commit.
- The demo database is deleted with the stack and has no long term backup.

## Lock, HTTPS and automatic deploys (week 4, day 4)

Checked on the live address on 2026-12-21.

```
internet -> CloudFront (HTTPS) -> load balancer -> API container -> PostgreSQL
```

### The key and the limit

Every review calls a language model, which costs money. So `/score` and
everything under `/reviews` ask for a key in the `X-API-Key` header, and
allow 20 requests a minute. `/health` stays open, because the load balancer
uses it. The code is in `second_opinion/api/access.py`.

- The key is compared with `secrets.compare_digest`, which takes the same
  time for a right and a wrong key.
- The key lives in `.env` on a laptop and in Parameter Store on AWS.
- A wrong key does not use up the limit.

Limits of this lock: there is one key for everyone, so it cannot tell
callers apart. The count is kept in memory, so it is per container and
starts again after a restart. With several containers the count would move
to a shared store such as Redis, or to the API gateway.

### HTTPS

CloudFront sits in front of the load balancer and gives the API an
`https://....cloudfront.net` address with a certificate, with no domain name
to buy. Plain HTTP is redirected to HTTPS. Nothing is cached. The load
balancer's firewall rule now only lets CloudFront's addresses in, using a
list of them that AWS keeps up to date.

Gap: between CloudFront and the load balancer the request travels as plain
HTTP inside AWS's network. HTTPS on that part needs an own domain name and
certificate.

### What was checked on the live address

| Check | Result |
|---|---|
| `/health` over HTTPS | ok |
| Plain HTTP | redirected (301) |
| `/score` without a key | refused (401) |
| `/reviews` with a wrong key | refused (401) |
| `/score` with the right key | 0.554, decline |
| `/reviews` with the right key | ran the agent, case waited, 8.1 seconds, measured once |
| Load balancer address called directly | no answer |
| 27 requests in under a minute | 20 let in, 7 refused (429) |

One mistake found by these checks: after the first update the API still ran
the old image, and requests without a key were let in. The deploy script had
not told AWS which image tag to run, so AWS kept the old one. The script now
always passes it, and the checks above are from after that fix.

### Automatic deploys (CD)

The `deploy` job in `.github/workflows/ci.yml` runs after the style check,
the tests and the Docker build have passed on main. It builds the image on
an ARM machine, pushes it with two tags (the commit and `live`), tells ECS
to start new containers, and waits until they are healthy. If the new
version does not become healthy, ECS goes back to the old one.

GitHub holds no AWS password. For each run GitHub signs a short note saying
which repository and branch the run is for (OpenID Connect). AWS checks it
and gives rights for one hour. The role in `deploy/aws/github_role.yml` only
accepts the main branch of this repository, and may only push to this one
image store and restart this one service.

The job only runs while the repository variable `DEPLOY_ENABLED` is `true`,
so pushes still pass when the AWS setup is deleted.

The first automatic deploy failed at the sign-in. The role expected the
repository to be named `repo:owner/name`, but GitHub now names it with its
id numbers as well, like `repo:owner@123/name@456`. AWS refused, which is
the check working as it should. The role now uses the exact text GitHub
reports for this repository.

After that fix the same run deployed commit 33a6b1e on 2026-12-21: the
deploy job took 4 minutes 7 seconds, and the container on AWS was then
running the image GitHub had built from that commit. The key check and the
example score (0.554, decline) still worked on the live address.

Gap: CD ships the code. A change to `stack.yml` itself is still applied by
running `deploy/aws/deploy.sh` by hand.
