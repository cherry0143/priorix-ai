/** Small typed modules for every other backend resource. */
import type {
  Analytics, Category, CategoryCreate, CategoryUpdate, CaseStatus, ConfusionMatrixData, ConversationDetail, ConversationPage, Dashboard, Feedback, FeedbackCreate, Misclassifications, PriorityLevel,
  Readiness, SimulationAdvanceRequest, SimulationResult, SimulationStatus, Workflow, WorkflowPage, WorkflowRule, WorkflowState, WorkflowUpdate,
} from "@/types/api";
import { request, requireFields, V1 } from "./api-client";
import type { DeadlineStatus } from "./emails";

export interface ConversationQuery { status?: CaseStatus; min_messages?: number; page: number; page_size: number }
export const conversations = {
  list: (query: ConversationQuery, signal?: AbortSignal) => request<ConversationPage>(`${V1}/conversations`, { query: { ...query }, signal }),
  get: (id: number, signal?: AbortSignal) => request<ConversationDetail>(`${V1}/conversations/${id}`, { signal }),
};
export interface WorkflowQuery { state?: WorkflowState; department?: string; email_id?: number; priority?: PriorityLevel; search?: string; deadline_status?: DeadlineStatus; page: number; page_size: number }
export const workflows = {
  list: (query: WorkflowQuery, signal?: AbortSignal) => request<WorkflowPage>(`${V1}/workflows`, { query: { ...query }, signal }).then((page) => requireFields(page, page.items[0], ["due_at"])),
  update: (id: number, body: WorkflowUpdate) => request<Workflow>(`${V1}/workflows/${id}`, { method: "PATCH", body }),
  rules: (signal?: AbortSignal) => request<WorkflowRule[]>(`${V1}/workflow-rules`, { signal }),
};
export const categories = {
  list: (signal?: AbortSignal) => request<Category[]>(`${V1}/categories`, { signal }),
  create: (body: CategoryCreate) => request<Category>(`${V1}/categories`, { body }),
  update: (id: number, body: CategoryUpdate) => request<Category>(`${V1}/categories/${id}`, { method: "PATCH", body }),
};
export const feedback = {
  list: (emailId: number, signal?: AbortSignal) => request<Feedback[]>(`${V1}/feedback/${emailId}`, { signal }),
  create: (body: FeedbackCreate) => request<Feedback>(`${V1}/feedback`, { body }),
};
export type EvaluationTask = "category" | "priority";
export const analytics = {
  dashboard: (signal?: AbortSignal) => request<Dashboard>(`${V1}/dashboard`, { signal }).then((d) => requireFields(d, d, ["deadlines", "critical_unresolved"])),
  report: (signal?: AbortSignal) => request<Analytics>(`${V1}/analytics`, { signal }).then((d) => requireFields(d, d, ["leakage_audit"])),
  confusion: (task: EvaluationTask, signal?: AbortSignal) => request<ConfusionMatrixData>(`${V1}/analytics/confusion-matrix`, { query: { task }, signal }),
  errors: (task: EvaluationTask, signal?: AbortSignal) => request<Misclassifications>(`${V1}/analytics/misclassifications`, { query: { task, limit: 10 }, signal }),
};
export const simulation = {
  status: (signal?: AbortSignal) => request<SimulationStatus>(`${V1}/simulation/status`, { signal }),
  advance: (body: SimulationAdvanceRequest) => request<SimulationResult>(`${V1}/simulation/advance`, { body }),
  reset: () => request<SimulationStatus>(`${V1}/simulation/reset`, { method: "POST" }),
};
export const health = { ready: (signal?: AbortSignal) => request<Readiness>("/ready", { signal }) };
