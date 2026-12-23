/**
 * Answers the app's requests from files saved by backend/scripts/export_saved_demo.py.
 * Scores, reasons and simulations are the engine's own answers; only filtering, sorting and paging happen here,
 * and src/tests/demo.test.ts compares those with the real backend. Changes live in memory until the page is reloaded.
 */
import { TRANSITIONS } from "@/lib/domain";
import type { ConversationPage, CounterfactualResponse, Dashboard, EmailListItem, EmailReview, SimulationResult, SimulationStatus, Workflow, WorkflowState } from "@/types/api";
import { ApiError, V1, type Query } from "@/services/api-client";
import { DEMO_NOW, DEMO_USER } from "./config";

type Conversation = ConversationPage["items"][number];
interface Moment { dashboard: Dashboard; unresolved: number[]; overdue: number[]; approaching: number[]; conversations: Conversation[] }
interface Core extends Moment { emails: (EmailListItem & { text: string })[]; workflows: Workflow[]; categories: unknown; rules: unknown; ready: unknown; security: unknown; gmail: unknown; csv: string }
interface SavedEmail { review: EmailReview; similar: unknown; original: CounterfactualResponse["original"]; what_if: Record<string, Omit<CounterfactualResponse, "original">> }
export interface Call { method: string; path: string; query: Query; body: unknown }

export type Loader = (file: string) => Promise<unknown>;
const fromSite: Loader = async (file) => {
  const response = await fetch(`${import.meta.env.BASE_URL}data/${file}`).catch(() => null);
  if (!response?.ok) throw new ApiError("network", "The saved results could not be loaded. Check the internet connection.");
  return response.json();
};

const OPEN = "priorix-demo-open", DAYS = 14, STATE_ORDER: WorkflowState[] = ["REOPENED", "RECEIVED", "CLASSIFIED", "ASSIGNED", "IN_PROGRESS", "RESOLVED"];
const unavailable = (what: string) => new ApiError("http", `This saved version has no server, so ${what}.`, 501, "saved_demo");
const missing = () => new ApiError("http", "This item is not part of the saved version.", 404, "not_found");
const like = (needle: unknown, ...texts: string[]) => texts.some((t) => t.toLowerCase().includes(String(needle).toLowerCase()));
const given = (value: unknown) => value !== undefined && value !== null && value !== "";
const compare = (a: string | number, b: string | number) => (a < b ? -1 : a > b ? 1 : 0);
function paged<T>(all: T[], query: Query) {
  const page = Number(query.page ?? 1), size = Number(query.page_size ?? 20);
  return { items: all.slice((page - 1) * size, page * size), total: all.length, page, page_size: size, pages: Math.ceil(all.length / size) };
}

export function createDemoBackend(load: Loader = fromSite) {
  const files = new Map<string, Promise<unknown>>();
  const file = <T>(name: string) => {
    let found = files.get(name);
    if (!found) { found = load(name); files.set(name, found); found.catch(() => files.delete(name)); }
    return found as Promise<T>;
  };
  const core = () => file<Core>("core.json"), moved = new Map<number, Workflow>();
  let day: number | null = null, clock: SimulationStatus | null = null;

  const moment = async (): Promise<Moment> => (day ? file<Moment>(`simulation/day-${day}.json`) : core());
  const tasks = async () => (await core()).workflows.map((w) => moved.get(w.id) ?? w);
  const present = () => Date.parse(clock?.current_time ?? DEMO_NOW);
  const status = (): SimulationStatus => clock ?? { active: false, current_time: DEMO_NOW, real_time: DEMO_NOW, simulation_started_from: null, advanced_hours: 0 };

  async function emails(q: Query) {
    const [all, now, list] = [(await core()).emails, await moment(), await tasks()];
    const open = new Set(now.unresolved), due = given(q.deadline_status) ? new Set(q.deadline_status === "overdue" ? now.overdue : now.approaching) : null;
    const states = new Map<number, WorkflowState>();
    for (const t of list) { const seen = states.get(t.email_id); if (!seen || STATE_ORDER.indexOf(t.state) < STATE_ORDER.indexOf(seen)) states.set(t.email_id, t.state); }
    const found = all.filter((e) => (!given(q.search) || like(q.search, e.subject, e.text, e.sender)) && (!given(q.category) || e.category === q.category) && (!given(q.priority) || e.priority_level === q.priority)
      && (!given(q.department) || e.department === q.department) && (!given(q.needs_review) || e.needs_review === q.needs_review) && (!given(q.unresolved) || open.has(e.id) === q.unresolved) && (!due || due.has(e.id))
      && (!given(q.received_from) || Date.parse(e.received_at) >= Date.parse(String(q.received_from))) && (!given(q.received_to) || Date.parse(e.received_at) <= Date.parse(String(q.received_to))));
    const key = (e: EmailListItem) => (q.sort === "priority" ? (e.priority_score ?? -1) : q.sort === "sender" ? e.sender : q.sort === "id" ? e.id : Date.parse(e.received_at)), way = q.order === "asc" ? 1 : -1;
    return found.sort((a, b) => way * (compare(key(a), key(b)) || a.id - b.id)).map(({ text: _text, ...e }) => ({ ...e, task_state: states.get(e.id) ?? null }));
  }

  async function review(id: number): Promise<EmailReview> {
    if (!(await core()).emails.some((e) => e.id === id)) throw missing();
    const { review: saved } = await file<SavedEmail>(`emails/${id}.json`);
    return { ...saved, workflows: saved.workflows.map((w) => { const now = w.id === null ? undefined : moved.get(w.id); return now ? { ...w, state: now.state, assignee: now.assignee, department: now.department } : w; }) };
  }

  async function workflows(q: Query) {
    const from = present(), soon = from + 48 * 3_600_000;
    return (await tasks()).filter((t) => {
      const due = t.due_at ? Date.parse(t.due_at) : null;
      return (!given(q.state) || t.state === q.state) && (!given(q.department) || t.department === q.department) && (!given(q.email_id) || t.email_id === Number(q.email_id)) && (!given(q.priority) || t.priority_level === q.priority)
        && (!given(q.search) || like(q.search, t.recommended_action, t.email_subject, t.email_sender))
        && (!given(q.deadline_status) || (t.state !== "RESOLVED" && due !== null && (q.deadline_status === "overdue" ? due < from : due >= from && due <= soon)));
    }).sort((a, b) => b.id - a.id);
  }

  async function changeTask(id: number, change: { state?: WorkflowState | null; assignee?: string | null; department?: string | null; actor?: string; note?: string }) {
    const task = (await tasks()).find((t) => t.id === id);
    if (!task) throw missing();
    if (change.state && !TRANSITIONS[task.state].includes(change.state)) throw new ApiError("http", `Cannot move from ${task.state} to ${change.state}`, 409, "conflict");
    const next: Workflow = { ...task, state: change.state ?? task.state, assignee: change.assignee ?? task.assignee, department: change.department ?? task.department, updated_at: DEMO_NOW,
      events: change.state ? [...task.events, { from_state: task.state, to_state: change.state, actor: change.actor ?? "visitor", note: change.note ?? "", occurred_at: DEMO_NOW }] : task.events };
    moved.set(id, next);
    return next;
  }

  async function advance({ hours }: { hours: number }) {
    const from = day ?? 0, to = from + hours / 24;
    if (to > DAYS) throw unavailable(`time can move ${DAYS} days at most. Return to real time to start again`);
    const saved = await file<SimulationResult>(`simulation/${from}-${to}.json`).catch(() => { throw unavailable("only steps of 1 and 3 days are included"); });
    day = to;
    clock = { active: true, current_time: saved.current_time, real_time: saved.real_time, simulation_started_from: saved.simulation_started_from, advanced_hours: saved.advanced_hours };
    return saved;
  }

  const session = () => ({ user: sessionStorage.getItem(OPEN) ? { id: 1, email: DEMO_USER, is_admin: false } : null, second_step: false, signup_open: false, google: false, demo: false });
  function reset() { day = null; clock = null; return status(); }

  return async function answer({ method, path, query: q, body }: Call): Promise<unknown> {
    const route = path.replace(V1, ""), id = Number(/\/(\d+)(?:\/|$)/.exec(route)?.[1]);
    if (method === "GET") {
      switch (route) {
        case "/auth/session": return session();
        case "/auth/security": return (await core()).security;
        case "/gmail": return (await core()).gmail;
        case "/ready": return (await core()).ready;
        case "/dashboard": return (await moment()).dashboard;
        case "/emails": return paged(await emails(q), q);
        case "/emails/export.csv": { const [header = "", ...rows] = (await core()).csv.trimEnd().split(/\r?\n/), ids = new Set((await emails(q)).map((e) => String(e.id))); return `${[header, ...rows.filter((r) => ids.has(r.slice(0, r.indexOf(","))))].join("\r\n")}\r\n`; }
        case "/workflows": return paged(await workflows(q), q);
        case "/workflow-rules": return (await core()).rules;
        case "/categories": return (await core()).categories;
        case "/conversations": {
          const messages = new Map((await core()).conversations.map((c) => [c.id, c.message_count])), least = Number(q.min_messages ?? 1);
          return paged((await moment()).conversations.filter((c) => (messages.get(c.id) ?? 0) >= least && (!given(q.status) || c.status === q.status)), q);
        }
        case "/simulation/status": return status();
        case "/analytics": return (await file<{ report: unknown }>("analytics.json")).report;
        case "/analytics/confusion-matrix": case "/analytics/misclassifications": return (await file<Record<string, Record<string, unknown>>>("analytics.json"))[route.slice(11)]?.[String(q.task ?? "category")];
      }
      if (/^\/emails\/\d+$/.test(route)) return review(id);
      if (/^\/emails\/\d+\/similar$/.test(route)) return (await file<SavedEmail>(`emails/${id}.json`)).similar;
      if (/^\/conversations\/\d+$/.test(route)) { const found = (await file<Record<string, unknown>>("conversations.json"))[id]; if (found) return found; }
      if (/^\/feedback\/\d+$/.test(route)) return [];
      throw missing();
    }
    if (route === "/auth/login") throw new ApiError("http", "The email address or password is not correct", 401, "invalid_credentials");
    if (route === "/demo/enter") { sessionStorage.setItem(OPEN, "1"); return session(); }
    if (route === "/auth/logout") { sessionStorage.removeItem(OPEN); moved.clear(); reset(); return session(); }
    if (method === "PATCH" && /^\/workflows\/\d+$/.test(route)) return changeTask(id, body as Parameters<typeof changeTask>[1]);
    if (/^\/emails\/\d+\/counterfactual$/.test(route)) {
      const saved = await file<SavedEmail>(`emails/${id}.json`), scoring = saved.review.prediction.priority.factors, off = (body as { disabled_factors: string[] }).disabled_factors;
      const found = saved.what_if[off.filter((f) => scoring[f as keyof typeof scoring].points).sort().join("+")];
      if (!found) throw missing();
      return { ...found, original: saved.original };
    }
    if (route === "/emails/analyze") {
      const { subject, body: text } = body as { subject: string; body: string }, plain = (s: string) => s.replace(/\r\n/g, "\n").trim();
      const found = (await file<{ subject: string; body: string; answer: unknown }[]>("examples.json")).find((x) => plain(x.subject) === plain(subject) && plain(x.body) === plain(text));
      if (!found) throw unavailable("it cannot score a new email. Choose one of the six examples, or use the live version");
      return found.answer;
    }
    if (route === "/simulation/advance") return advance(body as { hours: number });
    if (route === "/simulation/reset") return reset();
    if (route === "/feedback") throw unavailable("corrections cannot be stored");
    throw unavailable("this is only available in the live version");
  };
}
export const answer = createDemoBackend();
