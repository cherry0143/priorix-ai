import { useNavigate } from "react-router";
import { toast } from "sonner";
import { DeadlineCountdown, PRIORITY_STYLE, StatusSelect } from "@/components/common/badges";
import { errorMessage } from "@/components/common/states";
import { useUpdateWorkflow } from "@/hooks/queries";
import { firstDeadline, isPriority } from "@/lib/adapters";
import { formatHours, formatScore, humanize, plural } from "@/lib/formatters";
import { cn } from "@/lib/utils";
import type { EmailReview } from "@/types/api";
import { earning } from "./score-build";
import { PriorityGauge } from "./priority-panel";

/** The backend's own strongest reason: the last rule that changed the score, otherwise the largest factor. */
export function mainReason(review: EmailReview): { text: string; quote: string | null } {
  const p = review.prediction.priority, rule = p.applied_rules.filter((r) => r.changed_score).at(-1);
  if (rule) return { text: rule.reason ?? rule.effect, quote: rule.evidence };
  const top = earning(p.factors)[0];
  if (!top) return { text: "No factor earned points", quote: null };
  return { text: top === "ml_urgency" ? "The language model's urgency estimate is the largest factor" : `${humanize(top)}: ${p.factors[top].explanation}`, quote: p.factors[top].evidence.find((e) => e.type === "rule")?.evidence ?? null };
}
const Cell = ({ label, children, className }: { label: string; children: React.ReactNode; className?: string }) => <div className={cn("min-w-0 px-5 py-3", className)}><p className="text-xs text-muted">{label}</p><div className="mt-0.5 text-[13px]">{children}</div></div>;

/** What it is, why, and what happens next, before any detail. */
export function DecisionStrip({ review }: { review: EmailReview }) {
  const update = useUpdateWorkflow(), navigate = useNavigate(), p = review.prediction.priority, level = isPriority(review.effective.priority.value) ? review.effective.priority.value : null;
  const reason = mainReason(review), deadline = firstDeadline(review), task = review.workflows.find((w) => w.state !== "RESOLVED") ?? review.workflows[0], more = review.workflows.length - 1, c = review.conversation;
  const overridden = review.effective.priority.source === "human_override", moved = review.current_priority.score !== null && Math.abs(review.current_priority.score - p.score) > 0.01;
  return (
    <section aria-label="Decision summary" className="overflow-clip rounded-card border bg-surface shadow-card">
      <div className="grid divide-y lg:grid-cols-[minmax(0,1.55fr)_minmax(0,0.85fr)_minmax(0,1.1fr)_minmax(0,0.8fr)] lg:divide-x lg:divide-y-0">
        <div className="flex items-center gap-4 px-5 py-3" style={{ boxShadow: `inset 3px 0 0 ${PRIORITY_STYLE[level ?? "NONE"].color}` }}>
          <PriorityGauge score={review.current_priority.score} level={level} size={76} />
          <div className="min-w-0">
            <p className={cn("text-lg leading-6 font-semibold tracking-tight", level === "CRITICAL" && "text-critical-ink")}>{PRIORITY_STYLE[level ?? "NONE"].label}{p.hidden_critical ? <span className="text-[13px] font-medium text-foreground"> without any urgent wording</span> : p.fake_urgency ? <span className="text-[13px] font-medium text-foreground"> despite urgent wording</span> : null}</p>
            <p className="text-[13px] leading-snug">{overridden ? `Set by a person. The model predicted ${PRIORITY_STYLE[p.level].label.toLowerCase()} (${formatScore(p.score)}).` : <>{reason.text}{reason.quote && !p.hidden_critical ? "" : "."}</>}</p>
            {!overridden && reason.quote && <p className="mt-0.5 line-clamp-1 text-xs text-muted" title={reason.quote}>“{reason.quote}”</p>}
            {moved && <p className="tnum mt-0.5 text-xs text-muted">It was {formatScore(p.score)} on arrival; the breakdown explains that score.</p>}
          </div>
        </div>
        <Cell label="Category"><p className="truncate font-semibold">{review.effective.category.value ?? "Unclassified"}</p><p className="text-muted">Goes to {review.effective.department.value ?? "no department"}{review.effective.category.source === "human_override" && ", corrected"}</p></Cell>
        <Cell label={task ? "Recommended next step" : "Next step"}>
          {task ? <><p className="leading-snug font-semibold">{task.recommended_action}</p><div className="mt-0.5 flex flex-wrap items-center gap-x-2 text-muted"><span>{task.department}</span><span aria-hidden>·</span>
            {task.id !== null && <StatusSelect state={task.state} label={task.recommended_action} disabled={update.isPending} onChange={(state) => update.mutate({ id: task.id!, body: { state, actor: "Dashboard user", note: "" } }, { onSuccess: () => toast.success(`Task moved to ${humanize(state).toLowerCase()}`), onError: (e) => toast.error(errorMessage(e)) })} />}{more > 0 && <span className="text-xs">and {plural(more, "more task")}</span>}</div></> : <p className="text-muted">No task is recommended</p>}
        </Cell>
        <Cell label={deadline ? "Deadline" : "Case"}>{deadline ? <DeadlineCountdown value={deadline} /> : <p className="font-semibold">{c.status === "RESOLVED" ? "Resolved" : c.message_count > 1 ? `Open for ${formatHours(c.unresolved_hours)}` : "New case"}</p>}
          <button type="button" onClick={() => c.id !== null && void navigate(`/conversations/${c.id}`)} className="block text-left text-muted hover:text-foreground hover:underline">{plural(c.message_count, "message")}{c.customer_follow_ups > 0 && `, ${plural(c.customer_follow_ups, "follow-up")}`}</button></Cell>
      </div>
    </section>
  );
}
