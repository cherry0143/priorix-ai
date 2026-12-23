/** The demo website filters, sorts and pages by itself. Its answers must equal those recorded from the real backend. */
// @vitest-environment jsdom
import { createDemoBackend } from "@/demo/backend";
import { DEMO_NOW } from "@/demo/config";
import { EXAMPLES } from "@/features/analyze/examples";
import type { AnalyzeResponse, CounterfactualResponse, EmailReview, SimulationResult, SimulationStatus, WorkflowPage } from "@/types/api";
import checks from "./fixtures/demo-parity.json";

const saved = import.meta.glob<unknown>("../../demo-data/**/*.json", { import: "default" });
const load = (file: string) => saved[`../../demo-data/${file}`]?.() ?? Promise.reject(new Error(`${file} is missing`));
const start = () => {
  const answer = createDemoBackend(load);
  return { get: <T,>(path: string, query = {}) => answer({ method: "GET", path: `/api/v1${path}`, query, body: undefined }) as Promise<T>, send: <T,>(path: string, body?: unknown, method = "POST") => answer({ method, path: `/api/v1${path}`, query: {}, body }) as Promise<T> };
};

describe("saved demo", () => {
  it.each(checks.map((c) => [`${c.path} ${JSON.stringify(c.query)}`, c] as const))("%s", async (_, check) => {
    const page = await createDemoBackend(load)({ method: "GET", path: check.path, query: check.query, body: undefined }) as { total: number; pages: number; items: { id: number }[] };
    expect({ total: page.total, pages: page.pages, ids: page.items.map((i) => i.id) }).toEqual({ total: check.total, pages: check.pages, ids: check.ids });
  });
  it("uses the same moment as the saved results", async () => { expect(((await load("core.json")) as { now: string }).now).toBe(DEMO_NOW); });
  it("answers the six examples and refuses to invent a score for another email", async () => {
    const { send } = start();
    for (const { subject, body } of EXAMPLES) expect((await send<AnalyzeResponse>("/emails/analyze", { subject, body })).prediction.priority.score).toBeGreaterThan(0);
    await expect(send("/emails/analyze", { subject: "Hello", body: "Something new" })).rejects.toThrow(/cannot score a new email/);
  });
  it("has a what-if answer for every combination of scoring factors", async () => {
    const { get, send } = start(), { prediction } = await get<EmailReview>("/emails/220"), on = Object.entries(prediction.priority.factors).filter(([, f]) => f.points).map(([name]) => name);
    for (let mask = 1; mask < 2 ** on.length; mask += 1) { const off = on.filter((_, i) => mask & (1 << i)), result = await send<CounterfactualResponse>("/emails/220/counterfactual", { disabled_factors: off }); expect(result.counterfactual.score).toBeLessThanOrEqual(result.original.score); }
  });
  it("moves tasks by the real rules, in memory only", async () => {
    const { get, send } = start(), task = (await get<WorkflowPage>("/workflows", { state: "CLASSIFIED" })).items[0]!;
    await expect(send(`/workflows/${task.id}`, { state: "REOPENED" }, "PATCH")).rejects.toThrow(/Cannot move/); await send(`/workflows/${task.id}`, { state: "ASSIGNED" }, "PATCH");
    expect((await get<WorkflowPage>("/workflows", { state: "ASSIGNED" })).items.map((t) => t.id)).toEqual([task.id]); expect((await get<EmailReview>(`/emails/${task.email_id}`)).workflows.find((w) => w.id === task.id)?.state).toBe("ASSIGNED");
    expect((await start().get<WorkflowPage>("/workflows", { state: "ASSIGNED" })).total).toBe(0);
  });
  it("moves time for 14 days, then asks to start again", async () => {
    const { get, send } = start(); let last: SimulationResult | undefined;
    for (const hours of [24, 72, 72, 72, 72, 24]) last = await send<SimulationResult>("/simulation/advance", { hours });
    expect((await get<SimulationStatus>("/simulation/status"))).toMatchObject({ active: true, current_time: last!.current_time, advanced_hours: 336 });
    await expect(send("/simulation/advance", { hours: 24 })).rejects.toThrow(/14 days at most/); await send("/simulation/reset"); expect((await get<SimulationStatus>("/simulation/status")).active).toBe(false);
  });
});
