# PRIORIX AI: backend

Email intelligence, priority prediction and workflow recommendations. FastAPI, SQLite, scikit-learn, spaCy and MiniLM, running
locally on a CPU with no paid API.

Hackathon project for local use. It has accounts and per-user data; add TLS and a security review before any real deployment.

## What it does

- Classifies emails into configurable categories and routes them to departments
- Extracts names, dates, deadlines, references, amounts and requested actions, with evidence and offsets
- Scores urgency from 0 to 100 with six bounded factors and named rules, and explains each point
- Detects fake urgency, hidden critical emails, duplicates and follow-ups
- Groups conversations and tracks resolution and reopening over time
- Recommends one task per requested action; it never executes anything
- Simulates time, answers what-if questions, stores human corrections beside the original prediction

## Architecture

```
email -> clean text -> entities, dates, actions -> signals ----------------+
                    -> category model / custom-category similarity          +-> priority engine -> review, tasks, SQLite
                    -> source-priority model -------------------------------+
                    -> embedding -> similarity -> conversation as of time T +
```

One process, one database. Models load once at startup. Priority recalculation uses stored evidence, so it runs no model.
Conversation state is computed from timestamped messages and events for any moment T, so later information cannot affect a past score.

| Path | Contents |
|---|---|
| `app/api` | Routes and dependencies |
| `app/services` | Preprocessing, extraction, signals, classifiers, similarity, conversations, priority engine, workflows, simulation, pipeline |
| `app/models`, `app/schemas`, `app/repositories` | Tables, request and response types, queries |
| `app/core`, `app/container.py` | Clock, model registry, logging, errors, startup wiring |
| `training` | Download, inspection, preprocessing, split, leakage audit, training, evaluation |
| `scripts` | Demo data, fixture, database seeding, smoke test |
| `data` | `raw`, `processed`, `splits`, `demo`, `evaluation`, `reports` |
| `artifacts` | `models`, `metadata`, `metrics` |
| `tests` | `unit`, `integration`, `leakage`, `evaluation` |

## Install

Python 3.11 or newer; training was done with 3.11. Run everything from `backend/`. The server needs about 360 MB of packages. It runs the trained models with
NumPy and ONNX Runtime; scikit-learn is needed only for training, and PyTorch not at all.

Linux and macOS:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt     # requirements.txt alone is enough to run the server
cp .env.example .env
```

Windows (PowerShell):

```powershell
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
Copy-Item .env.example .env
```

The embedding model (about 90 MB) downloads once, at first use.

## Dataset

[Tobi-Bueck/customer-support-tickets](https://huggingface.co/datasets/Tobi-Bueck/customer-support-tickets), CC-BY-NC-4.0 (non-commercial),
pinned to revision `ddf1c81a` and SHA-256 `f187c090...`. It is synthetic. The raw file is stored read-only and is not committed.

```bash
python -m training.download_dataset
python -m training.inspect_dataset     # data/reports/dataset_inspection.json
python -m training.preprocess          # cleaning, duplicates, groups
python -m training.split_dataset       # 80/10/10, group-isolated, immutable manifests
```

Another CSV with the same columns can be used with `python -m training.preprocess --input file.csv`.
Without the download, `--dataset fixture` runs each step on a small synthetic fixture and writes to `data/fixture_run/`. Such models are marked
`trained_on_real_dataset: false`.

## Train, audit, evaluate

```bash
python -m training.leakage_audit --data-only
python -m training.baseline            # keyword baseline on validation data
python -m training.train_classifier
python -m training.train_priority
python -m training.leakage_audit       # includes the fitted models
python -m training.evaluate            # final test split and scenario set
```

Training stops if a mandatory leakage check fails. `python -m training.evaluate --development-only` scores only the 300 demo emails and touches no held-out data.
After changing anything because of test results, run `python -m training.split_dataset --force --round 3` to get an unused test fold, and write new holdout scenarios.
Each full run is recorded in `artifacts/metrics/test_set_usage.json`.

## Run

```bash
python -m scripts.seed_database        # optional: load the 300 demo emails into the demo account
python -m app                          # http://127.0.0.1:8000
```

Swagger: <http://127.0.0.1:8000/docs>. Use `seed_database --init-only` for an empty database (the server also creates tables itself).
To start again, stop the server and delete `priorix.db`, `priorix.db-shm` and `priorix.db-wal`.
The demo emails run from 16 November to mid-December 2026. For a visible time simulation, pass an earlier start, for example
`{"hours": 24, "start_at": "2026-11-25T10:00:00+05:30"}`. Regenerate the demo files with `python -m scripts.generate_demo_data`.

```bash
# After signing in with -c cookies.txt; see API_DOCUMENTATION.md
curl -s -b cookies.txt http://127.0.0.1:8000/api/v1/emails/analyze -H 'Content-Type: application/json' -d '{"sender":"a@example.com","subject":"Server","body":"Our production server has stopped responding.","received_at":"2026-12-14T10:00:00+05:30"}'
```

More examples: [API_DOCUMENTATION.md](API_DOCUMENTATION.md) and [postman_collection.json](postman_collection.json).

## Accounts and data

- The first account created in the app becomes the administrator; sign-up then closes. `PRIORIX_ALLOW_SIGNUP=true` keeps it open.
- Each user has their own emails, conversations, tasks, corrections and simulated time. Categories and routing rules are shared, and only the administrator changes them.
- `python -m scripts.set_password you@example.com` sets or resets a password and signs that account out everywhere.
- The demo emails belong to `demo@priorix.local`, which cannot sign in until you set its password that way. `seed_database --owner you@example.com` loads them into another account.
- **Google sign-in** uses the same Google client and redirect address as Gmail, so it needs no extra setup. An account made with a password is linked once its address is confirmed: by connecting Gmail, or with **Link Google** under Account security.
- **Two-step verification** works with any authenticator app and gives 10 one-time recovery codes. Lost both: `python -m scripts.set_password you@example.com --turn-off-two-step`.
- **Forgotten password:** sign in with Google, then set a new one under Account security within 10 minutes. Without Google, use the command above.
- Sensitive changes ask for the password again and sign out other browsers. Account security lists every signed-in browser.
- After 5 wrong passwords or codes, an account pauses for 15 minutes. The pause and unfinished sign-ins are kept in memory, so run one server process.
- Passwords are stored as Argon2 hashes and sign-in cookies as SHA-256 hashes. `app/database.py` limits every query to the signed-in user.

The schema is versioned in `app/migrations`. When the server starts on an older database it first saves a copy beside it (`priorix-before-….db`), then upgrades it completely or not at all.
Stop the running server before starting a newer one. To go back, stop the server and put the copy in place of `priorix.db`, removing the `-shm` and `-wal` files.

## Online demo database (Neon)

**Google sign-in on the public website.** Each person who signs in with Google gets a private account beside the shared guest account; nobody can sign up with a password and nobody is administrator. It switches on when `PRIORIX_GOOGLE_CLIENT_ID`, `PRIORIX_GOOGLE_CLIENT_SECRET` and `PRIORIX_TOKEN_KEY` are all set, which `scripts/send_google_to_vercel.sh` does. The website's callback address (`/api/v1/gmail/callback`) must also be listed in the Google client. Imports run in short steps while the page is open. The nightly reset renews only the guest account.

SQLite stays the default on your own computer. Any Postgres works as well: set `PRIORIX_DATABASE_URL=postgresql://...`.

For a public demo with the 300 fictional emails:

1. Create `backend/.env.online` with one line: `PRIORIX_DATABASE_URL=postgresql://...` (in Neon: **Connect**, choose the branch, copy the address). Git ignores this file.
2. `python -m scripts.setup_online_demo --check` looks at the database and changes nothing.
3. `python -m scripts.setup_online_demo` loads the demo and asks for the visitors' password. Run it again to return the demo to its first state.

The script never reads `priorix.db`, and stops if the database holds other tables or real accounts. Run the public server with `PRIORIX_DEMO_ONLY=true`:
then nobody can create an account or connect Google.

## Live demo on Vercel

`index.py` is the entry point of the public demo: the full engine with one shared account of fictional emails. Sign-up and Google are closed there, whatever the settings say.
Deploy it from this folder with `npx vercel deploy --prod`, because the trained models are not in the repository. `.vercelignore` uploads only what it needs, never a database, key or `.env` file.
It needs two environment variables: `PRIORIX_DATABASE_URL` and `CRON_SECRET` (at least 16 characters). Every night `/api/v1/demo/reset` returns the demo to its first state.

## Connect Gmail

Each user can connect the Gmail account with the address they signed in with. Access is read-only. The demo account cannot be connected.

One-time setup in the [Google Cloud console](https://console.cloud.google.com):

1. Create a project. Under **APIs & Services > Library**, enable the **Gmail API**.
2. Open **Google Auth Platform** and choose **Get started**. Give an app name and your email address. For **Audience** choose **External**.
3. Under **Audience > Test users**, add every Gmail address that will connect, your own included.
4. Under **Data access**, add the scope `https://www.googleapis.com/auth/gmail.readonly`.
5. Under **Clients**, create a client of type **Web application** with this authorized redirect URI, exactly:
   `http://localhost:8000/api/v1/gmail/callback`
6. Put the client ID and secret in `backend/.env`, then restart the backend:

```
PRIORIX_GOOGLE_CLIENT_ID=...
PRIORIX_GOOGLE_CLIENT_SECRET=...
PRIORIX_ALLOW_SIGNUP=true
```

The last line lets more than one person create an account. In the app, open **Settings > Gmail > Connect Gmail**. Google warns that the app is not verified, which is expected for your own test app.

- While the Google app is in testing, at most 100 listed people can connect, and Google ends each connection after 7 days. Settings then shows **Connect again**.
- The first import takes the inbox of the last 30 days, up to 500 emails. New mail is then imported every 5 minutes while the backend runs, or with **Sync now**.
- Attachments are not downloaded. Long messages are cut at 50,000 characters.
- Access tokens and authenticator keys are encrypted with `gmail-token.key`, created beside this file. Do not share or commit it, and keep it with your database backups. Without it everyone has to connect Gmail again, and use a recovery code to sign in.
- **Disconnect** ends the permission at Google, and deletes the imported emails here if you ask it to.
- Connecting works at `localhost`. For a tunnel, set `PRIORIX_GOOGLE_REDIRECT_URI` and `PRIORIX_FRONTEND_URL` to its address and add that redirect URI at Google.

## Test

```bash
python -m pytest
python -m pytest --cov=app --cov=training
PRIORIX_TEST_POSTGRES=postgresql://... python -m pytest   # the same tests on Postgres
python -m scripts.smoke_test --email you@example.com   # needs a running server and the administrator's password
```

Tests train small models on the synthetic fixture in a temporary directory and use a temporary database.

## Priority score

| Factor | Max | Source |
|---|---|---|
| ML urgency | 25 | `P(high) + 0.5 x P(medium)` from the source-priority model |
| Business impact | 25 | Strongest signal from phrase rules or the meaning-based incident check, +0.1 per further signal; inherited from earlier open messages at 0.8 |
| Deadline | 20 | Full when overdue or within 2 h, falling to 5% beyond a week |
| Follow-ups | 15 | Full at 3 unresolved follow-ups |
| Unresolved time | 10 | Hours open divided by the category SLA |
| Escalation | 5 | Escalation language; supported urgency words count half |

Rules then guarantee a level (the raw score still orders emails inside it) or set a maximum: severe risk 75, major impact 50, deadline within 24 h (48 h with a stated consequence) 50, three
follow-ups (or two past the SLA) 50, any requested action or open follow-up 25; promotional, resolved and automatic emails at most 24. Levels: LOW below 25, MEDIUM below 50, HIGH below 75, then CRITICAL.
Weights, bands and floors are engineering assumptions. Change the weights in `.env`.

## Troubleshooting

| Problem | Fix |
|---|---|
| `/ready` says `degraded` | The response names the component. Models: run the training commands. NLP: reinstall requirements |
| "does not match its recorded checksum" | The model file changed; retrain it |
| 503 from `/analytics` | Run `python -m training.evaluate` |
| 403 `local_only` | Use `localhost` or `127.0.0.1`, or set `PRIORIX_LOCAL_ONLY=false` on a trusted network |
| Browser CORS error | Add the origin to `PRIORIX_CORS_ORIGINS` and restart |
| Embedding download fails | Connect once, or set `PRIORIX_ENABLE_EMBEDDINGS=false`; similarity and custom categories are then unavailable |
| "manifest is immutable" | The data or grouping changed. Use `split_dataset --force`, then retrain and re-evaluate |

## Measured results

Full tables: [MODEL_CARD.md](MODEL_CARD.md). Leakage audit: **PASS** ([report](DATA_LEAKAGE_REPORT.md)). Tests: [TEST_REPORT.md](TEST_REPORT.md).

| Held-out result | System | Keyword baseline |
|---|---|---|
| Category accuracy, public test (1777 records, 10 classes) | 35.1% | 24.6% |
| Department routing, public test | 46.6% | 37.5% |
| Operational priority, synthetic holdout (66 emails, provisional labels) | 77.3% | 28.8% |
| Critical emails found, synthetic holdout | 40.0% | 0.0% |

Speed on an Apple Silicon laptop with 16 GB: 300 emails uploaded and analysed in 3.5 s; a priority recalculation of 216 open cases took 20 ms.

## Known limitations

- Severe incidents in unusual wording are often missed (9 of 15 on the holdout). This is not an emergency detector.
- Category accuracy is modest, and about four in five demo emails are flagged for review.
- The training data is synthetic IT support mail; organisational email differs from it.
- Demo labels are provisional and need independent human annotation.
- English only. No emails are sent, so there is no password reset by email. SQLite allows one writer at a time.
- The optional external LLM integration was not built.

## Dependency versions

Pinned in [requirements.txt](requirements.txt). Main ones: FastAPI 0.168.4, Pydantic 2.14.4, SQLAlchemy 2.0.59, scikit-learn 1.7.2, spaCy 3.8.21,
ONNX Runtime 1.32.0.

