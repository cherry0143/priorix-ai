import type { Dashboard, EmailListItem, EmailReview, PriorityLevel, WorkflowState } from "@/types/api";
import type { InboxRow, PrioritySlice } from "@/types/view-models";
import { PRIORITIES, WORKFLOW_STATES } from "./domain";
import { dayKey } from "./date-utils";

export const isPriority = (value: string | null | undefined): value is PriorityLevel => PRIORITIES.includes(value as PriorityLevel);

/** The deadline the backend used for the score. Dates it set aside, as in "offer ends tonight", are not deadlines. */
export const firstDeadline = (review: EmailReview): string | null => review.prediction.priority.factors.deadline.evidence.find((e) => e.deadline)?.deadline ?? null;

/** One status for an email with several tasks: the least finished one. */
export function overallState(states: WorkflowState[]): WorkflowState | null {
  const order: WorkflowState[] = ["REOPENED", "RECEIVED", "CLASSIFIED", "ASSIGNED", "IN_PROGRESS", "RESOLVED"];
  return order.find((s) => states.includes(s)) ?? null;
}

export const toInboxRow = (item: EmailListItem): InboxRow => ({
  id: item.id, sender: item.sender, subject: item.subject || "(no subject)", receivedAt: item.received_at, category: item.category, department: item.department,
  priority: item.priority_level, score: item.priority_score, needsReview: item.needs_review, isDuplicate: item.is_duplicate, corrected: item.human_corrected,
  preview: item.preview, deadline: item.deadline, state: WORKFLOW_STATES.find((s) => s === item.task_state) ?? null, messages: item.message_count, followUps: item.customer_follow_ups,
});

export function prioritySlices(dashboard: Dashboard): PrioritySlice[] {
  const counts = new Map(dashboard.by_priority.map((p) => [p.name, p.count]));
  const total = dashboard.by_priority.reduce((sum, p) => sum + p.count, 0);
  return PRIORITIES.map((level) => ({ level, count: counts.get(level) ?? 0, share: total ? (counts.get(level) ?? 0) / total : 0 }));
}
export const pendingWorkflows = (dashboard: Dashboard) => dashboard.workflow_states.filter((s) => s.name !== "RESOLVED").reduce((sum, s) => sum + s.count, 0);

/** Emails per calendar day, including days without email between the first and last. */
export function dailyVolume(timestamps: string[], timeZone: string): { day: string; count: number }[] {
  if (!timestamps.length) return [];
  const counts = new Map<string, number>();
  for (const value of timestamps) {
    const key = dayKey(value, timeZone);
    counts.set(key, (counts.get(key) ?? 0) + 1);
  }
  const keys = [...counts.keys()].sort();
  const days: { day: string; count: number }[] = [];
  for (let day = Date.parse(`${keys[0]}T00:00Z`); day <= Date.parse(`${keys.at(-1)}T00:00Z`); day += 86_400_000) {
    const key = new Date(day).toISOString().slice(0, 10);
    days.push({ day: key, count: counts.get(key) ?? 0 });
  }
  return days;
}
