import { DEMO } from "@/demo/config";
import { useQueries } from "@tanstack/react-query";
import { CircleCheck, Clock, ListChecks, Mail, MessageSquarePlus, MessagesSquare, RotateCcw, UserPen, type LucideIcon } from "lucide-react";
import { useMemo, useState, type ReactNode } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router";
import { Badge, CaseBadge, PRIORITY_STYLE, PriorityScore } from "@/components/common/badges";
import { Avatar, EmptyState, ErrorState, PageHeader, Pagination, RowsSkeleton, Timestamp } from "@/components/common/states";
import { Button, Card, Select } from "@/components/ui/core";
import { useConversation, useConversations, useEmailDetails } from "@/hooks/queries";
import { useDatePreferences } from "@/hooks/use-preferences";
import { formatDate, formatDateTime } from "@/lib/date-utils";
import { formatHours, formatScore, humanize, plural } from "@/lib/formatters";
import { keys } from "@/lib/query-keys";
import { cn } from "@/lib/utils";
import { feedback, workflows } from "@/services/resources";
import type { CaseStatus, ConversationDetail, ConversationMessage, EmailReview } from "@/types/api";
import type { FollowUpState } from "../analyze/analyze-page";
import { EmailReader } from "../email-review/email-reader";

const PAGE_SIZE = 15;
interface TimelineItem { key: string; at: string; rank: number; node: ReactNode }

function EventRow({ icon: Icon, tone, title, detail, at }: { icon: LucideIcon; tone: string; title: string; detail?: string; at: string }) {
  const prefs = useDatePreferences();
  return (
    <li className="relative flex gap-4 pb-5 pl-1"><span className={cn("z-1 flex size-6 shrink-0 items-center justify-center rounded-full ring-4 ring-surface", tone)}><Icon className="size-3.5" aria-hidden /></span>
      <div className="min-w-0 pt-0.5 text-[13px]"><p><span className="font-medium">{title}</span><span className="tnum ml-2 text-xs text-muted">{formatDateTime(at, prefs)}</span></p>{detail && <p className="text-xs text-muted">{detail}</p>}</div></li>
  );
}
function MessageRow({ message, review, customer }: { message: ConversationMessage; review?: EmailReview; customer: boolean }) {
  const [open, setOpen] = useState(false), prefs = useDatePreferences();
  return (
    <li className="relative flex gap-3 pb-5"><Avatar address={message.sender} className={cn("z-1 ring-4 ring-surface", customer && "bg-primary-subtle text-primary-ink dark:bg-primary-subtle")} />
      <div className={cn("min-w-0 flex-1 rounded-lg px-4 py-2.5", customer ? "bg-surface-2" : "border border-dashed border-border-strong")}>
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[13px]"><span className="font-medium break-all">{message.sender}</span><span className="tnum text-xs text-muted">{formatDateTime(message.received_at, prefs)}</span>
          <PriorityScore level={message.priority_level} score={message.priority_score} compact className="ml-auto" /></div>
        {open && review ? <div className="mt-3 border-t pt-3"><EmailReader review={review} highlight /></div> : <p className="mt-1.5 text-[13px] wrap-break-word">{message.preview || <span className="text-muted">No text</span>}</p>}
        <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1.5 text-xs text-muted">
          {message.is_duplicate && <Badge>Duplicate</Badge>}{message.is_auto_reply && <Badge>Automatic reply</Badge>}
          {review?.requested_actions.map((a) => <span key={a.action_type} className="rounded-md bg-cyan-bg px-1.5 py-0.5 font-medium text-cyan-ink">{humanize(a.action_type)}</span>)}
          {message.match_type === "PROBABLE" && message.match_evidence[0] && <span>Probably related: {message.match_evidence[0].detail}</span>}
          <span className="ml-auto flex gap-3"><button type="button" aria-expanded={open} disabled={!review} onClick={() => setOpen(!open)} className="font-medium text-primary-ink hover:underline disabled:opacity-50">{open ? "Show less" : "Show full email"}</button><Link to={`/inbox/${message.id}`} className="font-medium text-primary-ink hover:underline">Open review</Link></span>
        </div>
      </div></li>
  );
}

/** Priority of each customer message, as scored on arrival or last recalculated by the backend. */
function PriorityTrend({ messages }: { messages: ConversationMessage[] }) {
  const prefs = useDatePreferences();
  return (
    <figure className="mb-5"><figcaption className="mb-2 text-sm font-semibold tracking-tight">Priority over time</figcaption>
      <ol className="flex h-22 items-end gap-1.5">{messages.map((m) => { const style = PRIORITY_STYLE[m.priority_level ?? "NONE"]; return <li key={m.id} className="flex h-full min-w-0 flex-1 flex-col justify-end text-center"><span className="tnum text-xs font-medium">{formatScore(m.priority_score)}<span className="sr-only"> {style.label}</span></span><span className="mx-auto mt-0.5 w-full max-w-9 rounded-t-sm" style={{ height: `${Math.max(m.priority_score ?? 0, 2) * 0.5}px`, background: style.color }} aria-hidden /><span className="tnum mt-1 truncate border-t pt-1 text-[11px] text-muted">{formatDate(m.received_at, prefs)}</span></li>; })}</ol></figure>
  );
}

function Detail({ data }: { data: ConversationDetail }) {
  const navigate = useNavigate(), ids = data.messages.map((m) => m.id), reviews = useEmailDetails(ids);
  const tasks = useQueries({ queries: ids.map((id) => ({ queryKey: keys.workflows.list({ email_id: id, page: 1, page_size: 100 }), queryFn: ({ signal }: { signal: AbortSignal }) => workflows.list({ email_id: id, page: 1, page_size: 100 }, signal) })) }).flatMap((q) => q.data?.items ?? []);
  const corrections = useQueries({ queries: ids.filter((id) => reviews.get(id)?.feedback_count).map((id) => ({ queryKey: keys.feedback(id), queryFn: ({ signal }: { signal: AbortSignal }) => feedback.list(id, signal) })) }).flatMap((q) => q.data ?? []);
  const customer = data.messages[0]?.sender ?? "", fromCustomer = data.messages.filter((m) => m.sender === customer), latest = fromCustomer.at(-1), first = data.messages[0], last = data.messages.at(-1);
  const latestReview = latest && reviews.get(latest.id), prefs = useDatePreferences();
  const commitments = [...reviews.values()].flatMap((r) => r.entities.dates.filter((d) => d.attributes.role === "COMMITMENT_DATE").map((d) => ({ ...d, sender: r.email.sender })));
  const next = tasks.find((t) => t.state !== "RESOLVED");

  const items: TimelineItem[] = [
    ...data.messages.map((m) => ({ key: `m${m.id}`, at: m.received_at, rank: 0, node: <MessageRow key={`m${m.id}`} message={m} review={reviews.get(m.id)} customer={m.sender === customer} /> })),
    ...data.events.map((e, i) => ({ key: `e${i}`, at: e.occurred_at, rank: 1, node: <EventRow key={`e${i}`} icon={e.event_type === "RESOLVED" ? CircleCheck : RotateCcw} tone={e.event_type === "RESOLVED" ? "bg-low-bg text-low-ink" : "bg-high-bg text-high-ink"} title={e.event_type === "RESOLVED" ? "Case resolved" : "Case reopened"} detail={e.evidence} at={e.occurred_at} /> })),
    ...[...reviews.values()].flatMap((r) => r.entities.deadlines.filter((d) => d.normalized_value).map((d, i) => ({ key: `d${r.id}-${i}`, at: d.normalized_value!, rank: 2, node: <EventRow key={`d${r.id}-${i}`} icon={Clock} tone="bg-medium-bg text-medium-ink" title="Requested deadline" detail={`“${d.original_value}”, asked by ${r.email.sender}`} at={d.normalized_value!} /> }))),
    ...tasks.flatMap((t) => t.events.filter((e) => e.actor !== "system").map((e, i) => ({ key: `w${t.id}-${i}`, at: e.occurred_at, rank: 3, node: <EventRow key={`w${t.id}-${i}`} icon={ListChecks} tone="bg-blue-bg text-blue-ink" title={`Task moved to ${humanize(e.to_state).toLowerCase()}`} detail={`${t.recommended_action} (${e.actor})`} at={e.occurred_at} /> }))),
    ...corrections.map((f) => ({ key: `f${f.id}`, at: f.created_at, rank: 4, node: <EventRow key={`f${f.id}`} icon={UserPen} tone="bg-primary-subtle text-primary-ink" title={f.is_prediction_correct ? "Prediction confirmed" : "Prediction corrected"} detail={[f.corrected_category, f.corrected_priority && humanize(f.corrected_priority), f.comment].filter(Boolean).join(", ")} at={f.created_at} /> })),
  ].sort((a, b) => Date.parse(a.at) - Date.parse(b.at) || a.rank - b.rank);

  const reply = () => {
    const source = last && reviews.get(last.id);
    const state: FollowUpState = { sender: customer, recipients: first ? (reviews.get(first.id)?.email.recipients.join(", ") ?? "") : "", subject: `Re: ${data.subject.replace(/^re:\s*/i, "")}`, inReplyTo: source?.email.message_id ?? "" };
    void navigate("/analyze", { state });
  };
  const summary: [string, ReactNode][] = [
    ["Priority", latest ? <PriorityScore level={latest.priority_level} score={latest.priority_score} /> : "–"],
    ["Unresolved for", data.status === "RESOLVED" ? "Resolved" : formatHours(data.unresolved_hours)], ["Follow-ups", String(data.customer_follow_ups)], ["Department", latestReview?.effective.department.value ?? "–"],
    ["References", data.related_reference_ids.length ? <span className="font-mono text-xs">{data.related_reference_ids.join(", ")}</span> : "None"],
    ["Next step", next ? next.recommended_action : tasks.length ? "All tasks are resolved" : "No task recommended"],
    ["Commitments", commitments.length ? commitments.map((c, i) => <span key={i} className="block">“{c.original_value}” by {c.sender}, {formatDateTime(c.normalized_value, prefs)}</span>) : "None found"],
  ];
  return (
    <div className="min-w-0">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b px-5 py-3"><div className="min-w-0"><h2 className="text-base font-semibold tracking-tight wrap-break-word">{data.subject || "(no subject)"}</h2><p className="mt-0.5 text-xs text-muted">{plural(data.message_count, "message")} {data.participants.length > 1 ? "between" : "from"} {data.participants.join(" and ")}</p></div>
        <span className="flex items-center gap-2"><CaseBadge status={data.status} />{!DEMO && <Button size="sm" onClick={reply} disabled={!last || !reviews.has(last.id)}><MessageSquarePlus />Analyze a follow-up</Button>}</span></div>
      <div className="grid xl:grid-cols-[1fr_17rem]">
        <ol aria-label="Case timeline" className="relative min-w-0 self-start px-5 pt-5 before:absolute before:top-6 before:bottom-8 before:left-9 before:w-px before:bg-border">{items.map((i) => i.node)}</ol>
        <aside aria-label="Case summary" className="order-first border-b px-5 py-5 xl:order-none xl:border-b-0 xl:border-l">{fromCustomer.length > 1 && <PriorityTrend messages={fromCustomer} />}<h3 className="mb-2.5 text-sm font-semibold tracking-tight">Case summary</h3>
          <dl className="grid grid-cols-2 gap-x-4 gap-y-3 text-[13px] md:grid-cols-4 xl:grid-cols-1">{summary.map(([k, v]) => <div key={k}><dt className="text-xs text-muted">{k}</dt><dd className="mt-0.5">{v}</dd></div>)}
            {first && <div className="col-span-full"><dt className="text-xs text-muted">Original request</dt><dd className="mt-0.5">“{first.preview}”</dd></div>}
            {latest && latest.id !== first?.id && <div className="col-span-full"><dt className="text-xs text-muted">Latest customer message</dt><dd className="mt-0.5">“{latest.preview}”</dd></div>}</dl></aside>
      </div>
    </div>
  );
}

export default function ConversationsPage() {
  const [params, setParams] = useSearchParams(), id = Number(useParams().id) || null, navigate = useNavigate();
  const status = (["OPEN", "RESOLVED", "REOPENED"] as const).find((s) => s === params.get("status")), minimum = params.get("size") === "all" ? 1 : 2, page = Math.max(1, Number(params.get("page")) || 1);
  const list = useConversations({ status, min_messages: minimum, page, page_size: PAGE_SIZE });
  const selected = id ?? list.data?.items[0]?.id ?? null, detail = useConversation(selected), search = params.toString();
  const change = (changes: Record<string, string | null>) => { const next = new URLSearchParams(params); if (!("page" in changes)) next.delete("page"); for (const [k, v] of Object.entries(changes)) if (v) next.set(k, v); else next.delete(k); void navigate({ pathname: "/conversations", search: next.toString() }); };
  const description = useMemo(() => (list.data ? `${plural(list.data.total, "conversation")} ${minimum === 2 ? "with more than one message" : "in total"}` : "Loading conversations"), [list.data, minimum]);
  return (
    <>
      <PageHeader title="Conversations" description={description} actions={<>
        <Select aria-label="Case status" className="h-9 w-36" value={status ?? ""} onChange={(e) => change({ status: (e.target.value as CaseStatus) || null })}><option value="">Any status</option><option value="OPEN">Open</option><option value="REOPENED">Reopened</option><option value="RESOLVED">Resolved</option></Select>
        <Select aria-label="Conversation length" className="h-9 w-48" value={minimum === 2 ? "threads" : "all"} onChange={(e) => change({ size: e.target.value === "all" ? "all" : null })}><option value="threads">Two or more messages</option><option value="all">Include single emails</option></Select></>} />
      <Card className="overflow-clip lg:grid lg:grid-cols-[19rem_minmax(0,1fr)]">
        <div className={cn("lg:border-r", id !== null && "hidden lg:block")}>
          <div className="lg:sticky lg:top-14">
            {list.isPending ? <RowsSkeleton rows={8} className="h-14" /> : list.isError && !list.data ? <ErrorState error={list.error} onRetry={() => void list.refetch()} /> : !list.data.items.length ? <EmptyState icon={MessagesSquare} title="No conversations found" action={params.size ? <Button onClick={() => setParams({})}>Clear filters</Button> : undefined}>Conversations appear when related emails arrive.</EmptyState>
              : <ul className={cn("thin-scroll lg:max-h-[calc(100dvh-7rem)] lg:overflow-y-auto", list.isPlaceholderData && "opacity-60")}>{list.data.items.map((c) => (
                <li key={c.id} className="border-b last:border-0"><Link to={{ pathname: `/conversations/${c.id}`, search }} preventScrollReset aria-current={c.id === selected ? "true" : undefined} className={cn("block px-4 py-2.5 -outline-offset-2 transition-colors hover:bg-surface-2/60", c.id === selected && "lg:bg-primary-subtle/60")}>
                  <span className="flex items-center justify-between gap-2"><span className="truncate text-[13px] font-medium">{c.subject || "(no subject)"}</span>{c.status === "OPEN" ? <span className="tnum shrink-0 text-xs text-muted">{formatHours(c.unresolved_hours)}</span> : <CaseBadge status={c.status} />}</span>
                  <span className="mt-0.5 block truncate text-xs text-muted">{c.participants.join(", ")}</span>
                  <span className="mt-1 flex items-center gap-3 text-xs text-muted"><span className="flex items-center gap-1"><Mail className="size-3" aria-hidden />{c.message_count}<span className="sr-only"> messages</span></span><span>{plural(c.customer_follow_ups, "follow-up")}</span><Timestamp value={c.last_message_at} className="ml-auto" /></span>
                </Link></li>))}</ul>}
            {list.data && list.data.pages > 1 && <Pagination page={page} pages={list.data.pages} total={list.data.total} pageSize={PAGE_SIZE} noun="cases" onPage={(p) => change({ page: String(p) })} />}
          </div>
        </div>
        <div className={cn("min-w-0", id === null && "hidden lg:block")}>
          {id !== null && <Button asChild variant="ghost" size="sm" className="m-2 lg:hidden"><Link to={{ pathname: "/conversations", search }}>All conversations</Link></Button>}
          {selected === null ? null : detail.isPending ? <RowsSkeleton rows={5} className="h-20" /> : detail.isError ? <ErrorState error={detail.error} onRetry={() => void detail.refetch()} /> : <Detail key={selected} data={detail.data} />}
        </div>
      </Card>
    </>
  );
}
