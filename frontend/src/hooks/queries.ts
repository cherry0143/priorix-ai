import { keepPreviousData, useMutation, useQueries, useQuery, useQueryClient, type QueryClient } from "@tanstack/react-query";
import { useMemo, useSyncExternalStore } from "react";
import { presentTime } from "@/demo/config";
import { keys } from "@/lib/query-keys";
import { analyzeEmail, exportEmails, getEmail, getSimilar, getUpload, listEmails, runCounterfactual, uploadCsv, type EmailListQuery } from "@/services/emails";
import { analytics, categories, conversations, feedback, health, simulation, workflows, type ConversationQuery, type EvaluationTask, type WorkflowQuery } from "@/services/resources";
import type { CategoryUpdate, EmailReview, FactorName, SimulationResult, WorkflowUpdate } from "@/types/api";

// ------------------------------------------------------------------ reads
export const useDashboard = () => useQuery({ queryKey: keys.dashboard, queryFn: ({ signal }) => analytics.dashboard(signal) });
export const useEmailList = (q: EmailListQuery, enabled = true) => useQuery({ queryKey: keys.emails.list(q), queryFn: ({ signal }) => listEmails(q, signal), placeholderData: keepPreviousData, enabled });
export const emailOptions = (id: number) => ({ queryKey: keys.emails.detail(id), queryFn: ({ signal }: { signal: AbortSignal }) => getEmail(id, signal), staleTime: 60_000 });
export const useEmail = (id: number | null) => useQuery({ ...emailOptions(id ?? 0), enabled: id !== null });
export const useSimilar = (id: number) => useQuery({ queryKey: keys.emails.similar(id), queryFn: ({ signal }) => getSimilar(id, signal) });

// Module-level, so TanStack Query can reuse the combined map until some data changes.
const byId = (results: { data?: EmailReview }[]) => new Map(results.flatMap(({ data }) => (data?.id != null ? [[data.id, data] as const] : [])));
/** Full reviews of a few emails, for the messages of a case and the attention table. */
export function useEmailDetails(ids: number[]): Map<number, EmailReview> {
  return useQueries({ queries: [...new Set(ids)].map(emailOptions), combine: byId });
}

/** Timestamps of all emails from the light CSV export (no bodies): the API has no activity endpoint. */
export const useEmailTimestamps = () => useQuery({
  queryKey: keys.emails.activity({}), staleTime: 5 * 60_000,
  queryFn: async ({ signal }) => {
    const { parseCsv } = await import("@/lib/csv");
    const [header = [], ...rows] = parseCsv(await exportEmails({}, signal));
    const column = header.indexOf("received_at");
    return rows.flatMap((r) => (r[column] ? [r[column]] : []));
  },
});
export const useConversations = (q: ConversationQuery) => useQuery({ queryKey: keys.conversations.list(q), queryFn: ({ signal }) => conversations.list(q, signal), placeholderData: keepPreviousData });
export const useConversation = (id: number | null) => useQuery({ queryKey: keys.conversations.detail(id ?? 0), queryFn: ({ signal }) => conversations.get(id ?? 0, signal), enabled: id !== null });
export const useWorkflows = (q: WorkflowQuery, enabled = true) => useQuery({ queryKey: keys.workflows.list(q), queryFn: ({ signal }) => workflows.list(q, signal), placeholderData: keepPreviousData, enabled });
/** Every department a task can be routed to: action rules plus category defaults. */
export function useDepartments(): string[] {
  const rules = useQuery({ queryKey: keys.workflowRules, queryFn: ({ signal }) => workflows.rules(signal), staleTime: 5 * 60_000 }).data, list = useCategories().data;
  return useMemo(() => [...new Set([...(rules?.map((r) => r.department) ?? []), ...(list?.map((c) => c.default_department) ?? [])])].sort(), [rules, list]);
}
export const useCategories = () => useQuery({ queryKey: keys.categories, queryFn: ({ signal }) => categories.list(signal), staleTime: 60_000 });
export const useFeedback = (emailId: number, enabled: boolean) => useQuery({ queryKey: keys.feedback(emailId), queryFn: ({ signal }) => feedback.list(emailId, signal), enabled });
const evaluation = { staleTime: 5 * 60_000 };
export const useAnalytics = () => useQuery({ queryKey: keys.analytics.report, queryFn: ({ signal }) => analytics.report(signal), ...evaluation });
export const useConfusion = (task: EvaluationTask) => useQuery({ queryKey: keys.analytics.confusion(task), queryFn: ({ signal }) => analytics.confusion(task, signal), ...evaluation });
export const useMisclassifications = (task: EvaluationTask) => useQuery({ queryKey: keys.analytics.errors(task), queryFn: ({ signal }) => analytics.errors(task, signal), ...evaluation });
export const useReadiness = () => useQuery({ queryKey: keys.ready, queryFn: ({ signal }) => health.ready(signal), refetchInterval: 30_000, retry: false, staleTime: 10_000 });
export const useSimulationStatus = () => useQuery({ queryKey: keys.simulation.status, queryFn: ({ signal }) => simulation.status(signal), staleTime: 60_000 });
/** Every advance of the running simulation. Kept in memory only: the backend does not store change records. */
export const useSimulationHistory = () => useQuery<SimulationResult[]>({ queryKey: keys.simulation.history, queryFn: () => [], staleTime: Infinity, gcTime: Infinity, initialData: [] });

export const useCounterfactual = (id: number, disabled: FactorName[]) => useQuery({
  queryKey: [...keys.emails.detail(id), "counterfactual", [...disabled].sort()], queryFn: ({ signal }) => runCounterfactual(id, disabled, signal), enabled: disabled.length > 0, placeholderData: keepPreviousData,
});

// ------------------------------------------------------------------ time
const listeners = new Set<() => void>();
let minute = presentTime();
let timer: ReturnType<typeof setInterval> | undefined;
const subscribeMinute = (notify: () => void) => {
  listeners.add(notify);
  timer ??= setInterval(() => { minute = presentTime(); listeners.forEach((l) => l()); }, 30_000);
  return () => { listeners.delete(notify); if (!listeners.size) { clearInterval(timer); timer = undefined; } };
};
/** Simulated time while a simulation is active, otherwise real time. */
export function useNow(): number {
  const real = useSyncExternalStore(subscribeMinute, () => minute);
  const status = useSimulationStatus().data;
  return status?.active ? Date.parse(status.current_time) : real;
}

// ------------------------------------------------------------------ writes
const refresh = (client: QueryClient, ...groups: readonly (readonly unknown[])[]) => Promise.all(groups.map((queryKey) => client.invalidateQueries({ queryKey })));

export function useAnalyze() {
  const client = useQueryClient();
  return useMutation({ mutationFn: analyzeEmail, onSuccess: (data) => { if (data.stored) void refresh(client, keys.emails.all, keys.conversations.all, keys.workflows.all, keys.dashboard); } });
}
export function useUpload() {
  return useMutation({ mutationFn: uploadCsv });
}
export const useUploadJob = (jobId: string | null) => useQuery({
  queryKey: ["upload", jobId], queryFn: ({ signal }) => getUpload(jobId ?? "", signal), enabled: jobId !== null, staleTime: 0,
  refetchInterval: (query) => (query.state.data && query.state.data.status !== "RUNNING" ? false : 500),
});
export const refreshAfterImport = (client: QueryClient) => refresh(client, keys.emails.all, keys.conversations.all, keys.workflows.all, keys.dashboard);

export function useUpdateWorkflow() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ id, body }: { id: number; body: WorkflowUpdate }) => workflows.update(id, body),
    onSettled: () => refresh(client, keys.workflows.all, keys.emails.all, keys.conversations.all, keys.dashboard),
  });
}
export function useCreateFeedback() {
  const client = useQueryClient();
  return useMutation({ mutationFn: feedback.create, onSuccess: (_, body) => refresh(client, keys.emails.all, keys.feedback(body.email_id), keys.dashboard) });
}
export function useSaveCategory() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ id, body }: { id: number; body: CategoryUpdate } | { id: null; body: Parameters<typeof categories.create>[0] }) => (id === null ? categories.create(body as Parameters<typeof categories.create>[0]) : categories.update(id, body)),
    onSuccess: () => refresh(client, keys.categories),
  });
}
// Deadline and open-case filters are evaluated at the simulated time as well.
const timeDependent = [keys.dashboard, keys.conversations.all, keys.emails.all, keys.workflows.all] as const;
export function useAdvance() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: simulation.advance,
    onSuccess: (result) => {
      client.setQueryData<SimulationResult[]>(keys.simulation.history, (past = []) => [...past, result]);
      client.setQueryData(keys.simulation.status, { active: result.active, current_time: result.current_time, real_time: result.real_time, simulation_started_from: result.simulation_started_from, advanced_hours: result.advanced_hours });
      return refresh(client, ...timeDependent);
    },
  });
}
export function useResetSimulation() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: simulation.reset,
    onSuccess: (status) => {
      client.setQueryData(keys.simulation.history, []);
      client.setQueryData(keys.simulation.status, status);
      return refresh(client, ...timeDependent);
    },
  });
}
