# API documentation

Base URL: `http://127.0.0.1:8000`. Interactive reference: `/docs` (Swagger), `/redoc`, `/openapi.json`.
Runnable requests are in [postman_collection.json](postman_collection.json).

## Conventions

- JSON in and out. Timestamps in requests need a timezone. Responses use UTC.
- Unknown request fields are rejected, so labels such as `priority` cannot be sent to inference.
- Lists return `{"items", "total", "page", "page_size", "pages"}`; `page_size` is at most 100.
- Every error has the same shape. Submitted values are never echoed.

```json
{"error": {"code": "validation_error", "message": "Request validation failed",
           "details": [{"field": "body.sender", "message": "Field required"}]}}
```

| Status | Codes |
|---|---|
| 401 | `not_signed_in`, `invalid_credentials` |
| 403 | `confirm_identity` (current password needed), `local_only`, `forbidden` (administrator only, or sign-up closed), `cross_site` |
| 404 | `not_found` |
| 409 | `conflict` (invalid state change, duplicate category, recalculation during a simulation) |
| 413 | `payload_too_large` |
| 422 | `validation_error`, `invalid_input` |
| 429 | `too_many_attempts` (5 wrong passwords or codes per account in 15 minutes) |
| 500 | `internal_error`, `database_error` |
| 503 | `service_unavailable` (a model or report is missing) |

## Accounts

Everything except `/health`, `/ready` and `/api/v1/auth/*` needs the `priorix_session` cookie, and returns only that user's data. Another user's id answers 404.

| Method and path | Purpose |
|---|---|
| `GET /api/v1/auth/session` | The signed-in user or `null`, and whether sign-up is open |
| `POST /api/v1/auth/signup` | `{"email", "password"}`; 10 to 128 characters. The first account is the administrator |
| `POST /api/v1/auth/login`, `POST /api/v1/auth/logout` | Sign in, sign out |
| `POST /api/v1/auth/second-step` | `{"code"}`, when signing in answered `second_step: true` |
| `POST /api/v1/auth/google/start` | `{"link": false}`; returns `{"url"}`, Google's page. Google answers at the Gmail callback |
| `GET /api/v1/auth/security` | Sign-in methods and signed-in browsers |
| `POST /api/v1/auth/password`, `/google/unlink` | Change the password, unlink Google |
| `POST /api/v1/auth/two-step/setup`, `/enable`, `/recovery-codes`, `/disable` | Two-step verification |
| `POST /api/v1/auth/sessions/revoke` | `{"id"}` signs out one browser; `{}` all others |

Categories and workflow rules are shared; only the administrator can change them. With curl, use `-c cookies.txt` when signing in and `-b cookies.txt` afterwards.

## Gmail

| Method and path | Purpose |
|---|---|
| `GET /api/v1/gmail` | Connection, progress and last problem |
| `POST /api/v1/gmail/connect` | Returns `{"url"}`, Google's permission page |
| `GET /api/v1/gmail/callback` | Google sends the browser here; redirects to the app with `gmail=connected` or `gmail_error=<code>` |
| `POST /api/v1/gmail/sync` | 202; imports new mail in the background |
| `POST /api/v1/gmail/disconnect` | `{"delete_emails": false}` |

## Endpoints

| Method and path | Purpose |
|---|---|
| `GET /health` | Is the process running? |
| `GET /ready` | Readiness of the database and each model. `ready`, `degraded` (200) or `not_ready` (503) |
| `POST /api/v1/emails/analyze` | Analyse one email. 201 stored, 200 if it existed or `persist` is false |
| `POST /api/v1/emails/upload` | CSV upload (`file`). `?background=true` returns 202 |
| `GET /api/v1/emails/upload/{job_id}` | Upload progress |
| `GET /api/v1/emails` | List, search, filter, sort |
| `GET /api/v1/emails/export.csv` | Same filters, formula-safe CSV without bodies |
| `GET /api/v1/emails/{id}` | Complete single-email review |
| `GET /api/v1/emails/{id}/similar` | Earlier emails only. `limit`, `minimum` (cosine) |
| `GET /api/v1/emails/{id}/explain` | Model, rule and conversation evidence |
| `POST /api/v1/emails/{id}/counterfactual` | Recalculate with factors disabled; stores nothing |
| `GET /api/v1/conversations` | `status`, `min_messages`, paging |
| `GET /api/v1/conversations/{id}` | Messages, events, status |
| `GET /api/v1/categories` | `active_only` |
| `POST /api/v1/categories` | Create; used by the next analysis |
| `PATCH /api/v1/categories/{id}` | Update or disable. The name cannot change |
| `GET /api/v1/workflows` | `state`, `department`, `email_id`, `priority`, `search`, `deadline_status`, paging |
| `PATCH /api/v1/workflows/{id}` | `state`, `assignee`, `department`, `actor`, `note` |
| `GET /api/v1/workflow-rules`, `PATCH /api/v1/workflow-rules/{id}` | Action-to-department routing |
| `POST /api/v1/feedback`, `GET /api/v1/feedback/{email_id}` | Human corrections |
| `GET /api/v1/dashboard` | Operational counts |
| `GET /api/v1/analytics` | Saved evaluation reports |
| `GET /api/v1/analytics/confusion-matrix` | `task=category` or `priority` |
| `GET /api/v1/analytics/misclassifications` | `task`, `limit` |
| `GET /api/v1/simulation/status` | Real or simulated time |
| `POST /api/v1/simulation/advance` | `hours`, optional `start` (`latest_email`, `now`) or `start_at` |
| `POST /api/v1/simulation/reset` | Return to real time |
| `POST /api/v1/simulation/recalculate` | Update stored priorities at the real current time |

`GET /api/v1/emails` parameters: `search`, `category`, `priority`, `department`, `needs_review`, `conversation_id`,
`received_from`, `received_to`, `unresolved`, `deadline_status`, `sort` (`received_at`, `priority`, `sender`, `id`), `order`, `page`, `page_size`.

Each row also has `preview`, `deadline`, `task_state` (the least finished task), `message_count` and `customer_follow_ups`.

### Deadlines and open cases

- `deadline` and a task's `due_at` are the deadline the priority engine used. Dates in advertisements and resolved cases are not deadlines.
- `deadline_status=overdue` or `approaching` (within 48 hours). For emails it covers open cases; for tasks, unfinished tasks.
- `unresolved=true` or `false` filters by case status.
- All of these, and the dashboard's `critical_unresolved`, `deadlines` and `open_conversations`, use the simulated time while a simulation is active.
  Cases whose first message is still in the future are not counted as open.

`GET /api/v1/analytics` includes `leakage_audit`: every recorded check as `PASS`, `FAIL` or `NOT_VERIFIABLE` with its reason, split sizes and duplicate counts.

## CSV format

UTF-8 with a header. Required: `sender`, `subject`, `body`, `received_at`. Optional: `recipients` (separated by `;`), `message_id`,
`in_reply_to`, `references`. Other columns are ignored and listed in `ignored_columns`. Timestamps without a timezone are read as
Asia/Kolkata. Invalid rows appear in `errors`; valid rows are still stored. Uploading the same file again creates nothing.

## Example: analyse

```bash
curl -s http://127.0.0.1:8000/api/v1/emails/analyze -H 'Content-Type: application/json' -d '{
  "sender": "ananya.iyer@example.com", "recipients": ["support@example.com"],
  "subject": "Payment deducted twice",
  "body": "Please refund my payment of ₹24,500 for invoice INV-20481 before 5 PM tomorrow.",
  "received_at": "2026-12-14T10:30:00+05:30"}'
```

Main parts of the response:

| Field | Meaning |
|---|---|
| `prediction.category`, `.department`, `.category_engine` | `trained_classifier`, `semantic_category`, `keyword_baseline` (declared fallback) or `none` |
| `prediction.priority` | `level`, `score`, `raw_score`, `factors`, `applied_rules`, `fake_urgency`, `hidden_critical` |
| `prediction.needs_review`, `.review_reasons` | Why a person should look |
| `current_priority` | Latest real-time score; differs from `prediction` after recalculation |
| `effective` | Value to act on: human correction if present, otherwise the prediction |
| `entities` | `names`, `organizations`, `locations`, `dates`, `deadlines`, `reference_numbers`, `monetary_amounts`, `email_addresses` |
| `requested_actions`, `workflows` | What was asked and the recommended tasks |
| `conversation` | Thread, match type (`CONFIRMED`, `PROBABLE`, `SIMILAR`, `UNRELATED`) and evidence |

Entity offsets refer to `email.subject` or `email.body` as returned (HTML already converted to text).
Each date has a role: `REQUESTED_DEADLINE`, `MEETING_DATE`, `HISTORICAL_DATE`, `COMMITMENT_DATE` or `MENTIONED_DATE`.

## Example: counterfactual

`POST /api/v1/emails/12/counterfactual` with `{"disabled_factors": ["business_impact"]}`. Factors: `ml_urgency`, `business_impact`,
`deadline`, `follow_ups`, `unresolved_duration`, `escalation`. The response has `original`, `counterfactual`, `score_change` and
`skipped_rules`.

## Workflow states

```
RECEIVED -> CLASSIFIED -> ASSIGNED <-> IN_PROGRESS -> RESOLVED -> REOPENED -> ASSIGNED | IN_PROGRESS | RESOLVED
```

`CLASSIFIED` and `ASSIGNED` may also go directly to `RESOLVED`. When every task of a conversation is resolved, the conversation becomes resolved.
Tasks are recommendations: the backend never sends email, refunds money or resets passwords.
