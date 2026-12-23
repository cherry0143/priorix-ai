/** Test-only backend: answers with fixtures captured from the real API. Never imported by the app. */
import { render } from "@testing-library/react";
import { createMemoryRouter, RouterProvider } from "react-router";
import { vi } from "vitest";
import { Providers } from "@/app/providers";
import { createQueryClient } from "@/app/query-client";
import { routes } from "@/app/router";
import analytics from "./fixtures/analytics.json";
import categories from "./fixtures/categories.json";
import confusion from "./fixtures/confusion.json";
import critical from "./fixtures/critical.json";
import dashboard from "./fixtures/dashboard.json";
import emails from "./fixtures/emails.json";
import misclassifications from "./fixtures/misclassifications.json";
import ready from "./fixtures/ready.json";
import review from "./fixtures/review.json";
import workflows from "./fixtures/workflows.json";
import simulation from "./fixtures/simulation.json";

export interface Call { method: string; path: string; query: URLSearchParams; body: unknown }
type Handler = (call: Call) => { status?: number; body: unknown } | "offline" | "pending" | undefined;
export const failure = (status: number, code: string, message: string, details: unknown = null) => ({ status, body: { error: { code, message, details } } });

export const security = { editable: true, has_password: true, google_available: true, google_linked: false, email_verified: false, two_step: false, recovery_codes_left: 0, sessions: [
  { id: "a1", browser: "Chrome on macOS", method: "password", created_at: "2026-12-20T06:00:00Z", last_seen_at: "2026-12-20T06:00:00Z", current: true },
  { id: "b2", browser: "Safari on iPhone", method: "google", created_at: "2026-12-19T06:00:00Z", last_seen_at: "2026-12-19T08:00:00Z", current: false }] };
export const gmailOff = { available: true, configured: true, address: null, needs_reconnect: false, last_synced_at: null, last_error: null, syncing: false, on_demand: false, done: 0, total: 0 };
const defaults: Handler = ({ path, method }) => {
  const id = Number(/\/emails\/(\d+)$/.exec(path)?.[1]);
  if (id && method === "GET") return { body: id === 220 ? critical : { ...review, id } };
  if (path.endsWith("/similar")) return { body: { email_id: 1, minimum_cosine: 0.6, items: [] } };
  if (path.endsWith("/export.csv")) return { body: "id,received_at\n1,2026-12-14T04:30:00+00:00\n" };
  const table: Record<string, unknown> = { "/api/v1/emails": emails, "/api/v1/dashboard": dashboard, "/api/v1/categories": categories, "/api/v1/analytics": analytics, "/api/v1/analytics/confusion-matrix": confusion,
    "/api/v1/analytics/misclassifications": misclassifications, "/api/v1/simulation/status": simulation, "/ready": ready, "/api/v1/auth/session": { user: { id: 1, email: "asha@example.com", is_admin: true }, second_step: false, signup_open: false, google: true, demo: false },
    "/api/v1/auth/security": security, "/api/v1/gmail": gmailOff, "/api/v1/workflow-rules": [], "/api/v1/workflows": workflows };
  return path in table ? { body: table[path] } : undefined;
};

export function stubBackend(handler: Handler = () => undefined): Call[] {
  const calls: Call[] = [];
  vi.stubGlobal("fetch", vi.fn(async (input: URL | string, init?: RequestInit) => {
    const url = new URL(String(input)), body = typeof init?.body === "string" ? JSON.parse(init.body) : init?.body;
    const call = { method: init?.method ?? "GET", path: url.pathname, query: url.searchParams, body };
    calls.push(call);
    const answer = handler(call) ?? defaults(call) ?? failure(404, "not_found", `No fixture for ${url.pathname}`);
    if (answer === "offline") throw new TypeError("Failed to fetch");
    if (answer === "pending") return new Promise<Response>(() => {});
    return new Response(typeof answer.body === "string" ? answer.body : JSON.stringify(answer.body), { status: answer.status ?? 200 });
  }));
  return calls;
}
export function openApp(path: string) {
  const router = createMemoryRouter(routes, { initialEntries: [path] }), client = createQueryClient();
  client.setDefaultOptions({ ...client.getDefaultOptions(), queries: { ...client.getDefaultOptions().queries, retry: false } });
  render(<Providers client={client}><RouterProvider router={router} /></Providers>);
  return router;
}
export { analytics, categories, critical, dashboard, emails, review, workflows };
