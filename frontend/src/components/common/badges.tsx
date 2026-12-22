import { ArrowDown, ArrowUp, ChevronDown, CircleCheck, CircleDashed, CircleDot, CircleUser, Clock, Inbox, Minus, RotateCcw, TriangleAlert, Loader, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { deadlineState, formatDateTime } from "@/lib/date-utils";
import { CASE_LABEL, TRANSITIONS } from "@/lib/domain";
import { formatScore, humanize, MISSING } from "@/lib/formatters";
import { cn } from "@/lib/utils";
import { useNow } from "@/hooks/queries";
import { useDatePreferences } from "@/hooks/use-preferences";
import type { CaseStatus, PriorityLevel, WorkflowState } from "@/types/api";
import { Tooltip } from "../ui/overlays";

const base = "inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-xs font-medium whitespace-nowrap [&_svg]:size-3 [&_svg]:shrink-0";
export const PRIORITY_STYLE: Record<PriorityLevel | "NONE", { label: string; icon: LucideIcon; badge: string; mark: string; color: string }> = {
  CRITICAL: { label: "Critical", icon: TriangleAlert, badge: "bg-critical-solid text-white", mark: "bg-critical", color: "var(--critical)" },
  HIGH: { label: "High", icon: ArrowUp, badge: "bg-high-bg text-high-ink", mark: "bg-high", color: "var(--high)" },
  MEDIUM: { label: "Medium", icon: Minus, badge: "bg-medium-bg text-medium-ink", mark: "bg-medium", color: "var(--medium)" },
  LOW: { label: "Low", icon: ArrowDown, badge: "bg-none-bg text-none-ink", mark: "bg-low", color: "var(--low)" },
  NONE: { label: "Unclassified", icon: CircleDashed, badge: "bg-none-bg text-none-ink", mark: "bg-none", color: "var(--none)" },
};
export function PriorityBadge({ level, className }: { level: PriorityLevel | null | undefined; className?: string }) {
  const { label, icon: Icon, badge } = PRIORITY_STYLE[level ?? "NONE"];
  return <span className={cn(base, badge, className)}><Icon aria-hidden strokeWidth={2.5} />{label}</span>;
}

/** Score and level as one mark. Emphasis falls with priority: solid, tinted, then plain. */
export function PriorityScore({ level, score, compact, className }: { level: PriorityLevel | null | undefined; score: number | null | undefined; compact?: boolean; className?: string }) {
  const { label, badge } = PRIORITY_STYLE[level ?? "NONE"];
  return (
    <span title={compact ? label : undefined} className={cn("inline-flex items-center gap-2 whitespace-nowrap", className)}>
      <span className={cn("tnum flex h-6 w-8 items-center justify-center rounded-md text-xs font-semibold", badge)}>{formatScore(score)}</span>
      <span className={cn(compact ? "sr-only" : "text-[13px]", level === "CRITICAL" ? "font-semibold text-critical-ink" : level === "HIGH" ? "font-medium" : "text-muted")}>{label}</span>
    </span>
  );
}

export const STATE_STYLE: Record<WorkflowState, { icon: LucideIcon; badge: string }> = {
  RECEIVED: { icon: Inbox, badge: "bg-none-bg text-none-ink" }, CLASSIFIED: { icon: CircleDot, badge: "bg-primary-subtle text-primary-ink" },
  ASSIGNED: { icon: CircleUser, badge: "bg-blue-bg text-blue-ink" }, IN_PROGRESS: { icon: Loader, badge: "bg-medium-bg text-medium-ink" },
  RESOLVED: { icon: CircleCheck, badge: "bg-low-bg text-low-ink" }, REOPENED: { icon: RotateCcw, badge: "bg-high-bg text-high-ink" },
};
/** Quiet until someone has acted: a new recommendation needs no colour. */
export function StatusBadge({ state }: { state: WorkflowState | null | undefined }) {
  if (!state) return null;
  const { icon: Icon, badge } = STATE_STYLE[state], fresh = state === "CLASSIFIED" || state === "RECEIVED";
  return <span className={cn(base, fresh ? "bg-transparent px-0 font-normal text-muted" : badge)}><Icon aria-hidden />{humanize(state)}</span>;
}
/** The status itself is the control. A native select sits invisibly on top, so keyboards and phones work as usual. */
export function StatusSelect({ state, label, disabled, onChange }: { state: WorkflowState; label: string; disabled?: boolean; onChange: (state: WorkflowState) => void }) {
  return (
    <span className={cn("relative -mx-1.5 inline-flex h-7 items-center gap-1 rounded-md px-1.5 transition-colors focus-within:outline-2 focus-within:outline-primary hover:bg-surface-2", disabled && "opacity-50")}>
      <StatusBadge state={state} /><ChevronDown className="size-3 text-muted" aria-hidden />
      <select aria-label={`Change status of: ${label}`} disabled={disabled} value="" onChange={(e) => onChange(e.target.value as WorkflowState)} className="absolute inset-0 w-full cursor-pointer opacity-0">
        <option value="" disabled>Move to…</option>{TRANSITIONS[state].map((s) => <option key={s} value={s}>{humanize(s)}</option>)}
      </select>
    </span>
  );
}
export function CaseBadge({ status }: { status: CaseStatus }) {
  const { icon: Icon, badge } = status === "OPEN" ? { icon: CircleDot, badge: "bg-transparent px-0 font-normal text-muted" } : STATE_STYLE[status];
  return <span className={cn(base, badge)}><Icon aria-hidden />{CASE_LABEL[status]}</span>;
}
export const Badge = ({ children, className }: { children: ReactNode; className?: string }) => <span className={cn(base, "bg-none-bg text-none-ink", className)}>{children}</span>;

export function DeadlineCountdown({ value, muted, blank }: { value: string | null | undefined; muted?: boolean; blank?: boolean }) {
  const now = useNow(), prefs = useDatePreferences(), state = deadlineState(value, now);
  if (!state) return blank ? null : <span className="text-xs text-muted">{MISSING}</span>;
  return (
    <Tooltip content={`Due ${formatDateTime(value, prefs)}`}>
      <span tabIndex={-1} className={cn("tnum inline-flex items-center gap-1 text-xs font-medium whitespace-nowrap", muted || state.tone === "later" ? "text-muted" : state.tone === "overdue" ? "text-critical-ink" : "text-high-ink")}>
        <Clock className="size-3" aria-hidden />{state.label}
      </span>
    </Tooltip>
  );
}
