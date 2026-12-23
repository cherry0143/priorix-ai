import type { EmailFilters, EmailListQuery } from "@/services/emails";
import type { ConversationQuery, EvaluationTask, WorkflowQuery } from "@/services/resources";

export const keys = {
  session: ["session"] as const,
  gmail: ["gmail"] as const,
  security: ["security"] as const,
  emails: { all: ["emails"] as const, list: (q: EmailListQuery) => ["emails", "list", q] as const, detail: (id: number) => ["emails", "detail", id] as const,
    similar: (id: number) => ["emails", "similar", id] as const, activity: (f: EmailFilters) => ["emails", "activity", f] as const, search: (t: string) => ["emails", "search", t] as const },
  conversations: { all: ["conversations"] as const, list: (q: ConversationQuery) => ["conversations", "list", q] as const, detail: (id: number) => ["conversations", "detail", id] as const },
  workflows: { all: ["workflows"] as const, list: (q: WorkflowQuery) => ["workflows", "list", q] as const },
  workflowRules: ["workflow-rules"] as const,
  categories: ["categories"] as const,
  feedback: (emailId: number) => ["feedback", emailId] as const,
  dashboard: ["dashboard"] as const,
  analytics: { report: ["analytics", "report"] as const, confusion: (t: EvaluationTask) => ["analytics", "confusion", t] as const, errors: (t: EvaluationTask) => ["analytics", "errors", t] as const },
  simulation: { status: ["simulation", "status"] as const, history: ["simulation", "history"] as const },
  ready: ["ready"] as const,
};
