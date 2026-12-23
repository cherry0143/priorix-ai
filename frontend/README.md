# PRIORIX AI: frontend

React workspace for the PRIORIX email intelligence backend. Everything on screen comes from the backend's API; the app calculates no predictions and contains no sample data.

React 19, TypeScript (strict), Vite, Tailwind CSS 4, Radix UI, TanStack Query and Table, React Hook Form, Zod, Recharts, Motion.

## Run the complete project

Needs Node.js 20.19 or newer, and the backend installed as described in [../backend/README.md](../backend/README.md).

Terminal 1, backend:

```bash
cd backend
.venv/bin/python -m scripts.seed_database   # optional: loads 300 demo emails into the demo account
.venv/bin/python -m app                     # http://localhost:8000
```

Terminal 2, frontend:

```bash
cd frontend
npm install
npm run dev                                 # http://localhost:5173
```

The first visit asks you to create an account, which starts empty. To see the demo emails, set a password for the demo account with
`.venv/bin/python -m scripts.set_password demo@priorix.local` in `backend`, then sign in as `demo@priorix.local`.

On Windows use `.venv\Scripts\python` for the backend. Open the app through `localhost`, not `127.0.0.1`: the backend's CORS list names `localhost:5173` and `localhost:3000`.

To use another backend address, copy `.env.example` to `.env` and change `VITE_API_BASE_URL`. If the frontend runs on another port, add it to
`PRIORIX_CORS_ORIGINS` in the backend's `.env`. Restart both after a change.

## Share it for a demo

One temporary public link, free, with everything still running on this computer. Needs `cloudflared` (`brew install cloudflared`).

1. Start the backend as above.
2. In `frontend`, run `npm run share`. It builds the app and serves it with the API on http://127.0.0.1:4173.
3. In a third terminal, run `cloudflared tunnel --url http://127.0.0.1:4173` and share the `https://….trycloudflare.com` address it prints.

Create your account before sharing: the first person to sign up becomes the administrator, and sign-up then closes. Visitors need an account; set `PRIORIX_ALLOW_SIGNUP=true` in the backend's `.env` to let them create one. Press Ctrl+C in the third terminal to close the link.

### Demo website without a server

`npm run build:demo` builds `dist-demo`: the same app, answering from the engine's saved results for the 300 fictional emails. Any static host can serve it, day and night.
It is marked as a saved demo on every screen, does not score new emails, and contacts no server. `npm run demo` shows it on http://localhost:4180/priorix-ai/.

- Save the results again after a change to the engine: `.venv/bin/python -m scripts.export_saved_demo` in `backend`. It uses a temporary database, never your own.
- It is built for the address `/priorix-ai/` of GitHub Pages. For Vercel or another address: `DEMO_BASE=/ npm run build:demo`.
- `src/tests/demo.test.ts` compares its filtering and paging with 138 answers of the real backend.

### Live demo

`npm run build:live` builds the app for the live backend at the same address, with the saved demo beside it under `/saved/`. If the backend does not answer, visitors are offered the saved demo.

### Fixed address on Vercel

Vercel hosts the screens only; the backend stays on this computer behind the open tunnel (not one limited with `--allowed-mail`).
With the three steps above running: `npm run vercel:config -- https://your-words.trycloudflare.com`, then `npx vercel --prod`.
A quick tunnel gets a new address each time it starts, so repeat both commands after a restart.

## Commands

| Command | Purpose |
|---|---|
| `npm run dev` | Development server on port 5173 |
| `npm run build`, `npm run preview` | Type-check and build into `dist/`, then serve it on port 5173 |
| `npm run share` | Build and serve the app and the API at one address, for a tunnel |
| `npm run typecheck`, `npm run lint` | Static checks |
| `npm test` | Unit and component tests |
| `npm run e2e` | Browser tests against the real backend on a temporary database. Needs Google Chrome and free ports 3000 and 8099 |
| `npm run generate:api` | Regenerate types from `openapi.json` |

After a backend API change: `curl -s localhost:8000/openapi.json -o openapi.json && npm run generate:api`.

## Screens

| Path | Screen |
|---|---|
| `/login`, `/signup` | Sign in, or create an account while sign-up is open |
| `/` | Overview: counts, priority mix, daily volume, most urgent emails, department load |
| `/inbox` | Smart Inbox: search, filters, sorting, table or split view, CSV import and export |
| `/inbox/:id` | Email review: score, factors with evidence, entities, what-if, tasks, corrections |
| `/conversations/:id?` | Case timeline and summary |
| `/workflows` | Tasks as a table or board |
| `/analyze` | Analyze one email live, with or without saving |
| `/analytics` | Measured model results |
| `/simulator` | Move time forward and compare priorities |
| `/categories` | Create, edit and disable categories |
| `/account` | Password, Google sign-in, two-step verification, signed-in browsers |
| `/settings` | Gmail connection, display choices and system health |

Shortcuts: Ctrl/Cmd+K searches; J and K move through the inbox; Enter opens; Escape closes dialogs.

## Structure

```
src/app         router, providers, query client
src/components  ui (primitives), common (badges, states), layout (shell), charts
src/features    one folder per screen
src/hooks       queries and mutations, preferences
src/services    API client and typed endpoint modules
src/lib         adapters, evidence highlighting, dates, formatting, CSV, validation
src/types       generated and hand-checked API types, view models
src/tests       unit and component tests with captured API fixtures
e2e             browser tests, isolated backend launcher, screenshot helper
```

See [API_INTEGRATION.md](API_INTEGRATION.md), [DESIGN_SYSTEM.md](DESIGN_SYSTEM.md) and [TEST_REPORT.md](TEST_REPORT.md).

## Privacy

Only display choices are kept in `localStorage`. Email content stays in memory, is rendered as plain text and is never logged. Links inside emails are not clickable. The sign-in is an HttpOnly cookie that page scripts cannot read. Signing out drops everything loaded from memory.

## Troubleshooting

| Problem | Fix |
|---|---|
| "Backend unavailable" | Start the backend. Check the address under Settings |
| Backend runs but every request fails | Open the app at `localhost`; for another port add the origin to `PRIORIX_CORS_ORIGINS` |
| "Port 5173 is already in use" | Stop the other server, or run `npx vite --port 3000 --bypass-lock`; the backend also allows port 3000 |
| "Restart the backend" | The backend process is older than the frontend. Stop it with Ctrl+C and start it again |
| Analytics says reports are unavailable | Run `python -m training.evaluate` in `backend/` |
| Amber "Simulated time" bar | A simulation is still active on the backend. Choose "Return to real time" |

## Known limitations

- Some details in the original brief are not offered by the backend; see "Missing backend capabilities" in [API_INTEGRATION.md](API_INTEGRATION.md).
- Frontend and backend must be from the same version. After updating, restart the backend.
- The list of simulated changes is lost when the page reloads, because the backend does not store it.
- The interface is in English.
- Tested in Chrome only.
