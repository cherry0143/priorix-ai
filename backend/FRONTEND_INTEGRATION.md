# Frontend integration (React)

1. Start the backend: `python -m app` in `backend/`. Load demo data into your account with `python -m scripts.seed_database --owner you@example.com`.
2. The defaults allow `http://localhost:3000` and `http://localhost:5173`. For another origin set `PRIORIX_CORS_ORIGINS` in `.env` and restart.
3. Open the frontend and API through the same name, `localhost`; the sign-in cookie is not sent between `localhost` and `127.0.0.1`. With `PRIORIX_LOCAL_ONLY=true` other hosts receive 403.
4. Generate types: `npx openapi-typescript http://127.0.0.1:8000/openapi.json -o src/api/schema.d.ts`.
   The large review responses are plain objects in the schema, so use the field tables in [API_DOCUMENTATION.md](API_DOCUMENTATION.md).

## Client

```ts
const BASE = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const json = init.body && !(init.body instanceof FormData);
  const response = await fetch(BASE + path, { ...init, credentials: "include", headers: json ? { "Content-Type": "application/json" } : {} });
  const body = await response.json();
  if (!response.ok) throw Object.assign(new Error(body.error.message), body.error, { status: response.status });
  return body;
}

export const listEmails = (q: Record<string, string>) => api(`/api/v1/emails?${new URLSearchParams(q)}`);
export const getEmail = (id: number) => api(`/api/v1/emails/${id}`);
export const upload = (file: File) => {
  const form = new FormData();
  form.append("file", file);
  return api<{ id: string }>("/api/v1/emails/upload?background=true", { method: "POST", body: form });
};
```

## Screens

| Screen | Calls |
|---|---|
| Sign in | `GET /auth/session` first; `POST /auth/login`, `/auth/signup`, `/auth/logout`. Any 401 `not_signed_in` means the sign-in ended |
| Dashboard | `GET /dashboard`, `GET /ready` for a status badge |
| Inbox | `GET /emails` with filters; `sort=priority&order=desc` |
| Email review | `GET /emails/{id}`, `/explain`, `/similar` |
| What-if panel | `POST /emails/{id}/counterfactual` for each toggle |
| Upload | `POST /emails/upload?background=true`, then poll `/emails/upload/{job_id}` every second until `status` is not `RUNNING` |
| Conversations | `GET /conversations?min_messages=2`, `GET /conversations/{id}` |
| Tasks | `GET /workflows`, `PATCH /workflows/{id}` |
| Settings | `/categories`, `/workflow-rules` |
| Model quality | `GET /analytics`, `/analytics/confusion-matrix`, `/analytics/misclassifications` |
| Time travel | `POST /simulation/advance`, `POST /simulation/reset` |

## Display rules

- Show `effective.*.value`. When `source` is `human_override`, show `predicted_value` beside it.
- `prediction.priority` is the score at arrival; `current_priority` is the latest stored one. Simulated scores exist only in the
  response of `/simulation/advance`; show a banner while `/simulation/status` has `active: true`.
- Render subjects, bodies and evidence as text. Never use `dangerouslySetInnerHTML`: email content is untrusted.
- To highlight evidence, slice `email.subject` or `email.body` with the entity's `field`, `start` and `end`. Offsets count Unicode
  code points, so use `Array.from(text)` before slicing; emoji would otherwise shift JavaScript indexes.
- Show `review_reasons` whenever `needs_review` is true.
- Label scenario results from `/analytics` as synthetic with provisional labels.
- Handle 503 on `/similar` and `/analytics`: a model or report is missing.
- Convert UTC timestamps for display, for example `new Date(value).toLocaleString("en-IN", { timeZone: "Asia/Kolkata" })`.
