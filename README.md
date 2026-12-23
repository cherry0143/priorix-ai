# PRIORIX AI

Every email understood. Every commitment tracked.

PRIORIX AI reads incoming emails, scores their urgency from 0 to 100, suggests a department and a next step, and shows the evidence for each decision.
It recognises fake urgency, finds serious problems in calm wording, and remembers the conversation. A person always makes the final decision.

![Email review](docs/email-review.jpg)

## Contents

| Folder or file | What it is |
|---|---|
| [backend](backend/README.md) | Python, FastAPI, SQLite, scikit-learn, spaCy and MiniLM |
| [frontend](frontend/README.md) | React, TypeScript, Vite and Tailwind CSS |
| [Feature guide](PRIORIX_AI_Feature_Guide.pdf) | Every screen and option explained |

## Run it

The trained models and the dataset are not in this repository, because the dataset's licence restricts redistribution. A fresh clone therefore needs
the setup, dataset download and training steps in [backend/README.md](backend/README.md) once. Then:

```bash
cd backend && .venv/bin/python -m app        # http://localhost:8000
cd frontend && npm install && npm run dev    # http://localhost:5173
```

## Measured results

| Test | PRIORIX | Keyword baseline |
|---|---|---|
| Priority, 66 unseen fictional emails with provisional labels | 77.3% | 28.8% |
| Category, 1,777 public test tickets, 10 classes | 35.1% | 24.6% |

It found 6 of 15 hidden critical emails, so it must not be used as an emergency detector. See the [model card](backend/MODEL_CARD.md) and the
[leakage report](backend/DATA_LEAKAGE_REPORT.md).

## Limits

Each person signs in with a password or Google, optionally with two-step verification, and sees only their own emails and tasks. Open the app and create the first account before you share a link: that account becomes the administrator, and sign-up then closes.
Your own Gmail inbox can be connected, read-only: see [Connect Gmail](backend/README.md#connect-gmail).
Served over plain HTTP on one computer, so it is still a demonstration and not a hardened deployment. All demo emails are fictional.

## Data

Trained on [Tobi-Bueck/customer-support-tickets](https://huggingface.co/datasets/Tobi-Bueck/customer-support-tickets), CC-BY-NC-4.0, non-commercial use only.
