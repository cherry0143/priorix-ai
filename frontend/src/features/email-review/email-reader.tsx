import { useMemo, type ReactNode } from "react";
import { Avatar } from "@/components/common/states";
import { Tooltip } from "@/components/ui/overlays";
import { useDatePreferences } from "@/hooks/use-preferences";
import { formatDate, formatDateTime, type DatePreferences } from "@/lib/date-utils";
import { entityMarks, segmentText, type EvidenceKind, type Mark } from "@/lib/evidence";
import { humanize, MISSING } from "@/lib/formatters";
import { cn } from "@/lib/utils";
import type { EmailReview } from "@/types/api";

export const KIND_STYLE: Record<EvidenceKind, { label: string; mark: string }> = {
  person: { label: "Person", mark: "bg-primary-subtle text-primary-ink" }, organization: { label: "Organization", mark: "bg-blue-bg text-blue-ink" }, location: { label: "Location", mark: "bg-none-bg text-none-ink" },
  date: { label: "Date", mark: "bg-medium-bg text-medium-ink" }, money: { label: "Amount", mark: "bg-low-bg text-low-ink" }, reference: { label: "Reference", mark: "bg-violet-bg text-violet-ink" },
  action: { label: "Action", mark: "bg-cyan-bg text-cyan-ink" }, urgency: { label: "Urgency evidence", mark: "bg-critical-bg text-critical-ink" }, focus: { label: "Selected evidence", mark: "bg-critical-bg text-critical-ink" },
};
/** Normalized values as people read them. Dates from the API are UTC instants. */
export function displayValue(type: string, normalized: string | null | undefined, prefs: DatePreferences, hasTime = true): string {
  if (!normalized) return MISSING;
  if (type === "DATE" || type === "DEADLINE") return hasTime ? formatDateTime(normalized, prefs) : `${formatDate(normalized, prefs)} ${new Date(normalized).getUTCFullYear()}`;
  if (type === "MONETARY_AMOUNT") {
    const [currency = "", amount] = normalized.split(" ");
    try { return new Intl.NumberFormat("en-IN", { style: "currency", currency, maximumFractionDigits: 2 }).format(Number(amount)); } catch { return normalized; }
  }
  return type === "Requested action" ? humanize(normalized) : normalized;
}

export function EvidenceHighlighter({ text, marks }: { text: string; marks: Mark[] }): ReactNode {
  const prefs = useDatePreferences(), segments = useMemo(() => segmentText(text, marks), [text, marks]);
  return segments.map((s, i) => {
    const top = s.marks.find((m) => m.kind === "focus") ?? s.marks[0];
    if (!top) return <span key={i}>{s.text}</span>;
    return (
      <Tooltip key={i} content={<span className="block space-y-1">{s.marks.map((m) => <span key={m.id} className="block"><span className="font-semibold">{KIND_STYLE[m.kind].label}</span>{m.detail && ` (${humanize(m.detail)})`}: {m.value}{m.normalized && displayValue(m.title, m.normalized, prefs) !== m.value && <span className="block opacity-80">Read as {displayValue(m.title, m.normalized, prefs)}</span>}{m.method && <span className="block opacity-80">Found by {humanize(m.method).toLowerCase()}</span>}</span>)}</span>}>
        <mark data-kind={top.kind} data-focus={top.kind === "focus" || undefined} className={cn("rounded-[3px] box-decoration-clone px-0.5", KIND_STYLE[top.kind].mark, top.kind === "focus" && "underline decoration-critical decoration-2 underline-offset-4")}>{s.text}</mark>
      </Tooltip>);
  });
}

export function EmailReader({ review, highlight, focus = [], subjectFocus = [], showSubject = true }: { review: EmailReview; highlight: boolean; focus?: Mark[]; subjectFocus?: Mark[]; showSubject?: boolean }) {
  const prefs = useDatePreferences(), { email } = review;
  const body = useMemo(() => [...(highlight ? entityMarks(review, "body") : []), ...focus], [review, highlight, focus]);
  const subject = useMemo(() => [...(highlight ? entityMarks(review, "subject") : []), ...subjectFocus], [review, highlight, subjectFocus]);
  return (
    <article aria-label="Original email">
      {showSubject && <h2 className="mb-2.5 text-[17px] font-semibold tracking-tight wrap-break-word"><EvidenceHighlighter text={email.subject || "(no subject)"} marks={email.subject ? subject : []} /></h2>}
      <div className="flex items-start gap-3">
        <Avatar address={email.sender} />
        <div className="min-w-0 flex-1 text-[13px]"><p className="truncate font-medium">{email.sender}</p><p className="truncate text-muted">To {email.recipients.join(", ") || "no recipient given"}</p></div>
        <time dateTime={email.received_at} className="tnum shrink-0 text-right text-xs text-muted">{formatDateTime(email.received_at, prefs)}</time>
      </div>
      {/* Plain text only: the backend has already converted HTML, and React escapes the rest. */}
      <div className="mt-3.5 max-w-[68ch] text-[15px] leading-[1.6] wrap-break-word whitespace-pre-wrap">{email.body ? <EvidenceHighlighter text={email.body} marks={body} /> : <span className="text-muted">This email has no body.</span>}</div>
    </article>
  );
}
