import { ArrowRight } from "lucide-react";
import { Link } from "react-router";
import { CaseBadge, PRIORITY_STYLE } from "@/components/common/badges";
import { ErrorState, RowsSkeleton } from "@/components/common/states";
import { useConversation } from "@/hooks/queries";
import { useDatePreferences } from "@/hooks/use-preferences";
import { formatDate } from "@/lib/date-utils";
import { formatScore, plural } from "@/lib/formatters";
import { cn } from "@/lib/utils";
import type { EmailReview } from "@/types/api";

const LINK = { CONFIRMED: "Confirmed part of this thread", PROBABLE: "Probably part of this thread", SIMILAR: "Started a separate case", UNRELATED: "Started this case" };
/** The thread around this email, one line per message, so a short "Hello?" makes sense at a glance. */
export function ThreadContext({ review }: { review: EmailReview }) {
  const c = review.conversation, single = c.message_count < 2, query = useConversation(single ? null : c.id), prefs = useDatePreferences(), evidence = c.match_evidence[0];
  return (
    <div className="text-[13px]">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1"><CaseBadge status={c.status} /><span className="text-muted">{single ? "The only message in this case" : `${plural(c.message_count, "message")}, ${plural(c.customer_follow_ups, "customer follow-up")}`}</span>
        {c.related_reference_ids.length > 0 && <span className="font-mono text-xs text-muted">{c.related_reference_ids.join(", ")}</span>}
        {c.id !== null && <Link to={`/conversations/${c.id}`} className="ml-auto inline-flex items-center gap-1 font-medium text-primary-ink hover:underline">View full conversation<ArrowRight className="size-3.5" aria-hidden /></Link>}</div>
      {!single && (query.isPending ? <RowsSkeleton rows={2} className="h-9 px-0" /> : query.isError ? <ErrorState error={query.error} onRetry={() => void query.refetch()} className="py-4" /> : (
        <ol className="mt-2 border-t">{query.data.messages.map((m) => { const here = m.id === review.id, customer = m.sender === query.data.messages[0]?.sender; return (
          <li key={m.id} className="border-b last:border-0"><Link to={`/inbox/${m.id}`} aria-current={here ? "true" : undefined} className={cn("grid grid-cols-[3.25rem_4.5rem_1fr_auto] items-center gap-3 px-2 py-1.5 hover:bg-surface-2", here && "bg-primary-subtle/70 font-medium")}>
            <span className="tnum text-xs text-muted">{formatDate(m.received_at, prefs)}</span><span className="text-xs text-muted">{customer ? "Customer" : "Staff"}</span><span className="truncate">{m.preview || "No text"}</span>
            <span className="tnum flex items-center gap-1.5 text-xs text-muted"><span className={cn("size-2 rounded-full", PRIORITY_STYLE[m.priority_level ?? "NONE"].mark)} aria-hidden />{formatScore(m.priority_score)}<span className="sr-only">{PRIORITY_STYLE[m.priority_level ?? "NONE"].label}</span></span></Link></li>); })}</ol>))}
      <p className="mt-2 text-xs text-muted">{LINK[c.match_type]}{evidence ? `: ${evidence.detail}` : ""}.</p>
    </div>
  );
}
