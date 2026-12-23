import { useQueryClient } from "@tanstack/react-query";
import { ArrowRight, CircleHelp, Inbox, RefreshCw, Upload } from "lucide-react";
import { useMemo, useState } from "react";
import { Link, useNavigate } from "react-router";
import { ActivityChart } from "@/components/charts/activity-chart";
import { PrioritySplit } from "@/components/charts/priority-split";
import { DeadlineCountdown, PriorityScore } from "@/components/common/badges";
import { EmptyState, ErrorState, PageHeader, RowsSkeleton } from "@/components/common/states";
import { Button, Card, CardHeader, Meter, Skeleton } from "@/components/ui/core";
import { CsvUploadDialog } from "@/features/inbox/csv-upload-dialog";
import { useDashboard, useEmailDetails, useEmailTimestamps } from "@/hooks/queries";
import { useDatePreferences } from "@/hooks/use-preferences";
import { dailyVolume, firstDeadline, pendingWorkflows, prioritySlices } from "@/lib/adapters";
import { formatNumber, formatPercent, plural } from "@/lib/formatters";
import { cn } from "@/lib/utils";
import type { Dashboard } from "@/types/api";
import { ConnectGmailOffer } from "../gmail/gmail-card";
import { HowItWorks, Summary } from "./start-here";

const HIDDEN = "priorix.steps-hidden";
const stepsHidden = () => { try { return localStorage.getItem(HIDDEN) === "1"; } catch { return false; } };

function Metric({ label, value, note, to, alert }: { label: string; value: number; note: string; to: string; alert?: boolean }) {
  return (
    <Link to={to} className="group min-w-0 bg-surface px-5 py-3 transition-colors hover:bg-surface-2/60 focus-visible:-outline-offset-2">
      <span className="flex items-center justify-between text-[13px] text-muted">{label}<ArrowRight className="size-3.5 opacity-0 transition-opacity group-hover:opacity-100 group-focus-visible:opacity-100" aria-hidden /></span>
      <span className="flex flex-wrap items-baseline gap-x-2.5"><span className={cn("text-[26px] leading-8 font-semibold tracking-tight", alert && value > 0 && "text-critical-ink")}>{formatNumber(value)}</span><span className="text-xs text-muted">{note}</span></span>
    </Link>
  );
}

function AttentionTable({ emails }: { emails: Dashboard["top_priority_emails"] }) {
  const navigate = useNavigate();
  const rows = emails.slice(0, 7) as { id: number; subject: string; sender: string; level: "LOW" | "MEDIUM" | "HIGH" | "CRITICAL"; score: number }[];
  const details = useEmailDetails(rows.map((r) => r.id));
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-[13px]">
        <thead className="text-xs text-muted"><tr className="border-b [&>th]:px-3 [&>th]:pb-2 [&>th]:font-medium [&>th:first-child]:pl-5 [&>th:last-child]:pr-5"><th>Priority</th><th>Email</th><th className="hidden sm:table-cell">Deadline</th><th className="hidden md:table-cell">Department</th><th className="hidden sm:table-cell">What to do</th></tr></thead>
        <tbody>
          {rows.map((e) => {
            const review = details.get(e.id), loading = <Skeleton className="h-3.5 w-20" />;
            return (
              <tr key={e.id} onClick={() => void navigate(`/inbox/${e.id}`)} className="cursor-pointer border-b last:border-0 hover:bg-surface-2/60 [&>td]:px-3 [&>td]:py-1.5 [&>td:first-child]:pl-5 [&>td:last-child]:pr-5">
                <td><span className="flex items-center gap-2"><PriorityScore level={e.level} score={e.score} /></span></td>
                <td className="max-w-60"><Link to={`/inbox/${e.id}`} onClick={(ev) => ev.stopPropagation()} className="block truncate font-medium hover:underline">{e.subject || "(no subject)"}</Link><span className="block truncate text-xs text-muted">{e.sender}</span></td>
                <td className="hidden sm:table-cell">{review ? <DeadlineCountdown value={firstDeadline(review)} blank /> : loading}</td>
                <td className="hidden whitespace-nowrap text-muted md:table-cell">{review ? (review.workflows[0]?.department ?? review.effective.department.value ?? "–") : loading}</td>
                <td className="hidden w-2/5 max-w-0 truncate text-muted sm:table-cell">{review ? (review.workflows[0]?.recommended_action ?? "No task") : loading}</td>
              </tr>);
          })}
        </tbody>
      </table>
    </div>
  );
}

function Content({ data, steps, onHideSteps }: { data: Dashboard; steps: boolean; onHideSteps: () => void }) {
  const prefs = useDatePreferences(), activity = useEmailTimestamps();
  const days = useMemo(() => dailyVolume(activity.data ?? [], prefs.timeZone), [activity.data, prefs.timeZone]);
  const slices = prioritySlices(data), critical = slices[0]!, pending = pendingWorkflows(data);
  const busiest = Math.max(...data.by_department.map((d) => d.count), 1);
  return (
    <div className="space-y-3">
      <Summary data={data} />
      {steps && <HowItWorks onClose={onHideSteps} />}
      <div className="grid grid-cols-2 gap-px overflow-clip rounded-card border bg-border shadow-card xl:grid-cols-4">
        <Metric label="Urgent and not solved" value={data.critical_unresolved} note={`${formatPercent(critical.share, 0)} of all emails are critical`} to="/inbox?priority=CRITICAL&case=open&sort=priority" alert />
        <Metric label="Deadlines coming up" value={data.deadlines.approaching} note={`in the next ${data.deadlines.window_hours} hours, ${formatNumber(data.deadlines.overdue)} already late`} to={data.deadlines.approaching || !data.deadlines.overdue ? "/inbox?due=approaching" : "/inbox?due=overdue"} />
        <Metric label="Tasks to do" value={pending} note={`of ${plural(data.workflow_states.reduce((sum, w) => sum + w.count, 0), "task")}`} to="/workflows" />
        <Metric label="Total emails" value={data.total_emails} note={`in ${plural(data.conversations, "conversation")}`} to="/inbox" />
      </div>
      <div className="grid items-start gap-3 lg:grid-cols-[minmax(0,1fr)_19rem]">
        <div className="min-w-0 space-y-3">
          <Card><CardHeader title="Do these first" description="The most urgent emails, highest score at the top. Click one to see why." action={<Button asChild variant="link" size="sm"><Link to="/inbox?sort=priority">View all</Link></Button>} /><AttentionTable emails={data.top_priority_emails} /></Card>
          <Card><CardHeader title="Emails per day" description="How many emails arrived each day" /><div className="px-4 pb-3">{activity.isError ? <ErrorState error={activity.error} onRetry={() => void activity.refetch()} className="py-6" /> : days.length ? <ActivityChart data={days} prefs={prefs} height={150} /> : <Skeleton className="h-37" />}</div></Card>
        </div>
        <Card className="divide-y">
          <section className="px-5 py-3.5"><h2 className="mb-2.5 text-sm font-semibold tracking-tight">How urgent are the emails?</h2><PrioritySplit slices={slices} /></section>
          <section className="px-5 py-3.5"><h2 className="mb-1.5 text-sm font-semibold tracking-tight">Emails for each department</h2>
            <ul className="-mx-2">{data.by_department.slice(0, 7).map((d) => <li key={d.name}><Link to={`/inbox?department=${encodeURIComponent(d.name ?? "")}`} className="grid h-7 grid-cols-[7rem_1fr_2rem] items-center gap-2 rounded-md px-2 text-[13px] hover:bg-surface-2"><span className="truncate">{d.name ?? "Not routed"}</span><Meter value={d.count / busiest} label={`${d.name}: ${d.count} emails`} /><span className="tnum text-right text-muted">{d.count}</span></Link></li>)}</ul></section>
          <section className="px-5 py-3.5"><h2 className="mb-1.5 text-sm font-semibold tracking-tight">Also check</h2>
            <ul className="-mx-2 text-[13px]">{([["Conversations still open", data.open_conversations, "/inbox?case=open"], ["Need a person to check", data.needs_review, "/inbox?review=1&sort=priority"], ["Corrected by people", data.human_corrections, "/inbox"], ["Duplicate emails", data.duplicates, "/inbox"]] as const).map(([label, count, to]) => <li key={label}><Link to={to} className="flex h-7 items-center rounded-md px-2 hover:bg-surface-2"><span className="flex-1">{label}</span><span className="tnum font-medium">{formatNumber(count)}</span></Link></li>)}</ul></section>
        </Card>
      </div>
    </div>
  );
}

export default function DashboardPage() {
  const dashboard = useDashboard(), client = useQueryClient(), [importing, setImporting] = useState(false), [steps, setSteps] = useState(() => !stepsHidden());
  const show = (on: boolean) => { setSteps(on); try { localStorage.setItem(HIDDEN, on ? "0" : "1"); } catch { /* only remembered where storage is allowed */ } };
  return (
    <>
      <PageHeader title="Overview" description="What needs you first, and why"
        actions={<>{!steps && !!dashboard.data?.total_emails && <Button variant="ghost" onClick={() => show(true)}><CircleHelp />How it works</Button>}<Button loading={dashboard.isFetching} onClick={() => void client.invalidateQueries({ predicate: (q) => ["dashboard", "emails"].includes(String(q.queryKey[0])) })}>{!dashboard.isFetching && <RefreshCw />}Refresh</Button></>} />
      {dashboard.isPending ? <div className="space-y-3" role="status" aria-label="Loading dashboard"><Skeleton className="h-21 rounded-card" /><div className="grid gap-3 lg:grid-cols-[1fr_19rem]"><Card><RowsSkeleton rows={8} /></Card><Skeleton className="h-96 rounded-card" /></div></div>
        :  dashboard.isError ? <Card><ErrorState error={dashboard.error} onRetry={() => void dashboard.refetch()} /></Card>
          : dashboard.data.total_emails === 0 ? <Card><EmptyState icon={Inbox} title="No emails yet" action={<div className="flex flex-wrap justify-center gap-2"><ConnectGmailOffer /><Button onClick={() => setImporting(true)}><Upload />Import CSV</Button><Button asChild variant="primary"><Link to="/analyze">Analyze an email</Link></Button></div>}>Import a CSV file or analyze a single email to fill this overview.</EmptyState></Card>
            : <Content data={dashboard.data} steps={steps} onHideSteps={() => show(false)} />}
      <CsvUploadDialog open={importing} onOpenChange={setImporting} />
    </>
  );
}
