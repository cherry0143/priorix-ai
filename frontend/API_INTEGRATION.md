# API integration

Source of truth: the running backend. `openapi.json` is its saved specification, and `src/types/api.generated.ts` is generated from it.
Several endpoints publish their response only as "object"; those types are written by hand in `src/types/api.ts` from real responses.
`e2e/contract.spec.ts` compares both with the live backend.

Base URL: `VITE_API_BASE_URL`, default `http://localhost:8000`. Prefix `/api/v1`, except `/health` and `/ready`.

## Screen to endpoint

| Screen | Endpoints |
|---|---|
| All | `GET /ready` (every 30 s), `GET /simulation/status`, `GET /dashboard` (critical count) |
| Overview | `GET /dashboard`, `GET /emails/export.csv` (timestamps for daily volume), `GET /emails/{id}` for the six rows shown |
| Smart Inbox | `GET /emails`, `GET /emails/{id}` for the split-view preview, `GET /emails/export.csv`, `POST /emails/upload?background=true`, `GET /emails/upload/{job_id}` |
| Email review | `GET /emails/{id}`, `GET /emails/{id}/similar`, `POST /emails/{id}/counterfactual`, `GET` and `POST /feedback`, `PATCH /workflows/{id}` |
| Conversations | `GET /conversations`, `GET /conversations/{id}`, `GET /emails/{id}`, `GET /workflows?email_id=`, `GET /feedback/{id}` |
| Workflows | `GET /workflows`, `PATCH /workflows/{id}`, `GET /workflow-rules` |
| Analyze | `POST /emails/analyze` |
| Analytics | `GET /analytics`, `/analytics/confusion-matrix`, `/analytics/misclassifications` |
| Simulator | `POST /simulation/advance`, `POST /simulation/reset`, `GET /dashboard` for counts at the simulated time |
| Categories | `GET`, `POST` and `PATCH /categories`; the matrix labels show which categories the classifier was trained on |
| Settings | `GET /ready` |

Not used: `/emails/{id}/explain` (the review response already contains its evidence), `/simulation/recalculate`, `PATCH /workflow-rules/{id}`, `/health`.

## Rules the client follows

- One `fetch` client with a 30 s timeout, cancellation and one error type. Validation messages are shown at the matching field.
- Reads retry twice after network errors, timeouts, 429 and 503. Writes never retry by themselves.
- Unknown request fields are rejected by the backend, so labels cannot be sent. The analyze form sends only sender, recipients, subject, body, time, reply reference and `persist`.
- Missing values appear as a dash, never as zero.
- A cosine similarity is labelled "Similarity" and "Not a probability".
- Entity offsets count Unicode code points. Factor evidence has no offsets, so it is highlighted only where the backend's quotation occurs exactly in the email.
- A deadline is shown only if the backend used it for the score. Dates in advertisements are extracted but not treated as due.
- Allowed task transitions are copied from the backend documentation to disable impossible choices. The backend still decides, and a refused change is rolled back.

## Missing backend capabilities

Nothing here is simulated in the frontend.

| Brief asks for | Status |
|---|---|
| Priority in the conversation list | Not in the list response. Shown in the selected case |
| Email volume over time | No endpoint. Built from the timestamps in the CSV export, which contains no email bodies |
| Priority breakdown after a recalculation | Only the arrival breakdown is stored. The review says so when the current score differs |
| History of simulated changes, and which tasks became overdue in a step | Not available. Totals before and after are shown; changes are shown from each response and kept in memory only |
| Trend percentages, read state, assigned users, attachments, sign-in | Not available, so not shown |

## Added to the backend for this frontend

Deadline, task status, preview and thread size in `GET /emails`; the `unresolved` and `deadline_status` filters; priority, search, due date and source email in `GET /workflows`;
deadline and unresolved-critical counts in `GET /dashboard`; and the full audit in `GET /analytics`. No database change was needed.

Fixed at the same time: during a simulation, `open_conversations` counted cases that begin after the simulated time.

A task's due date is the deadline requested in its email. Tasks without one have no due date; the category SLA is not used as a due date.
