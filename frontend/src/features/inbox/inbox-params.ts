import { dayBoundary } from "@/lib/date-utils";
import { isPriority } from "@/lib/adapters";
import type { EmailListQuery } from "@/services/emails";

export const PAGE_SIZE = 20;
const DUE = ["overdue", "approaching"] as const;
const SORTS = ["received_at", "priority", "sender"] as const;

/** URL search parameters are the single source of inbox state, so views can be shared and restored. */
export function toListQuery(params: URLSearchParams, timeZone: string): EmailListQuery {
  const priority = params.get("priority"), sort = params.get("sort"), from = params.get("from"), to = params.get("to");
  const day = /^\d{4}-\d{2}-\d{2}$/;
  const sortBy = SORTS.find((s) => s === sort) ?? "received_at";
  return {
    search: params.get("q")?.trim() || undefined, priority: isPriority(priority) ? priority : undefined, category: params.get("category") || undefined, department: params.get("department") || undefined,
    needs_review: params.get("review") === "1" ? true : undefined,
    unresolved: params.get("case") === "open" ? true : params.get("case") === "resolved" ? false : undefined, deadline_status: DUE.find((d) => d === params.get("due")),
    received_from: from && day.test(from) ? dayBoundary(from, "start", timeZone) : undefined, received_to: to && day.test(to) ? dayBoundary(to, "end", timeZone) : undefined,
    sort: sortBy, order: params.get("order") === "asc" ? "asc" : params.get("order") === "desc" ? "desc" : sortBy === "sender" ? "asc" : "desc",
    page: Math.max(1, Math.trunc(Number(params.get("page"))) || 1), page_size: PAGE_SIZE,
  };
}
export const FILTER_KEYS = ["q", "priority", "category", "department", "review", "case", "due", "from", "to"] as const;
export const activeFilters = (params: URLSearchParams) => FILTER_KEYS.filter((k) => params.get(k));

/** New parameters after a change. Changing anything except the page returns to page 1. */
export function withParams(params: URLSearchParams, changes: Record<string, string | null>): URLSearchParams {
  const next = new URLSearchParams(params);
  for (const [key, value] of Object.entries(changes)) if (value) next.set(key, value); else next.delete(key);
  if (!("page" in changes) && !("view" in changes) && !("selected" in changes)) next.delete("page");
  return next;
}
/** Link to an email that remembers the list it was opened from. */
export function reviewLink(id: number, params?: URLSearchParams): string {
  const context = new URLSearchParams(params);
  context.delete("selected");
  const text = context.toString();
  return `/inbox/${id}${text ? `?list=${encodeURIComponent(text)}` : ""}`;
}
