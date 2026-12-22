import { useQueryClient } from "@tanstack/react-query";
import { Columns3, List, ListChecks, Mail, X } from "lucide-react";
import { useRef, useState, type RefObject } from "react";
import { Link, useSearchParams } from "react-router";
import { toast } from "sonner";
import { DeadlineCountdown, PriorityScore, STATE_STYLE, StatusSelect } from "@/components/common/badges";
import { EmptyState, errorMessage, ErrorState, PageHeader, Pagination, RowsSkeleton } from "@/components/common/states";
import { Button, Card, Select } from "@/components/ui/core";
import { Segmented } from "@/components/ui/overlays";
import { useDashboard, useDepartments, useUpdateWorkflow, useWorkflows } from "@/hooks/queries";
import { isPriority } from "@/lib/adapters";
import { PRIORITIES, TRANSITIONS, WORKFLOW_STATES } from "@/lib/domain";
import { formatNumber, humanize, plural } from "@/lib/formatters";
import { keys } from "@/lib/query-keys";
import { cn } from "@/lib/utils";
import { SearchInput } from "../inbox/filter-bar";
import type { WorkflowQuery } from "@/services/resources";
import type { Workflow, WorkflowPage, WorkflowState } from "@/types/api";

type Filters = Pick<WorkflowQuery, "department" | "priority" | "search" | "deadline_status">;
type Move = (task: Workflow, state: WorkflowState) => void;

/** Moves a task at once on screen, and puts it back if the backend refuses. */
function useMove(): { move: Move; pending: number | null } {
  const client = useQueryClient(), update = useUpdateWorkflow();
  const move: Move = (task, state) => {
    const saved = client.getQueriesData<WorkflowPage>({ queryKey: keys.workflows.all });
    client.setQueriesData<WorkflowPage>({ queryKey: keys.workflows.all }, (page) => page && { ...page, items: page.items.map((w) => (w.id === task.id ? { ...w, state } : w)) });
    update.mutate({ id: task.id, body: { state, actor: "Dashboard user", note: "" } }, {
      onSuccess: () => toast.success(`Task moved to ${humanize(state).toLowerCase()}`),
      onError: (error) => { saved.forEach(([key, value]) => client.setQueryData(key, value)); toast.error(errorMessage(error)); },
    });
  };
  return { move, pending: update.isPending ? update.variables.id : null };
}
function TableView({ state, filters, page, onPage }: { state?: WorkflowState; filters: Filters; page: number; onPage: (page: number) => void }) {
  const query = useWorkflows({ state, ...filters, page, page_size: 20 }), { move, pending } = useMove();
  if (query.isPending) return <RowsSkeleton rows={10} />;
  if (query.isError && !query.data) return <ErrorState error={query.error} onRetry={() => void query.refetch()} />;
  if (!query.data.items.length) return <EmptyState icon={ListChecks} title="No tasks match">Change the filters, or analyze an email that asks for something.</EmptyState>;
  return (
    <>
      <div className={cn("overflow-x-auto", query.isPlaceholderData && "opacity-60")}><table className="w-full text-left text-[13px]">
        <thead className="text-xs text-muted"><tr className="border-b [&>th]:px-3 [&>th]:py-2.5 [&>th]:font-medium [&>th]:whitespace-nowrap [&>th:first-child]:pl-5 [&>th:last-child]:pr-5"><th>Recommended task</th><th className="hidden md:table-cell">Source email</th><th className="hidden sm:table-cell">Priority</th><th className="hidden lg:table-cell">Department</th><th className="hidden lg:table-cell">Due</th><th>Status</th></tr></thead>
        <tbody>{query.data.items.map((w) => (
          <tr key={w.id} className="border-b last:border-0 hover:bg-surface-2/50 [&>td]:px-3 [&>td]:py-1.5 [&>td:first-child]:pl-5 [&>td:last-child]:pr-5">
            <td className="md:w-2/5"><p className="font-medium">{w.recommended_action}</p>{w.assignee && <p className="text-xs text-muted">{w.assignee}</p>}<PriorityScore level={w.priority_level} score={w.priority_score} className="mt-1.5 sm:hidden" /></td>
            <td className="hidden max-w-64 md:table-cell"><Link to={`/inbox/${w.email_id}`} className="block truncate hover:underline">{w.email_subject || "(no subject)"}</Link><span className="block truncate text-xs text-muted">{w.email_sender}</span></td>
            <td className="hidden sm:table-cell"><PriorityScore level={w.priority_level} score={w.priority_score} /></td><td className="hidden whitespace-nowrap text-muted lg:table-cell">{w.department}</td>
            <td className="hidden lg:table-cell"><DeadlineCountdown value={w.due_at} muted={w.state === "RESOLVED"} blank /></td><td><StatusSelect state={w.state} label={w.recommended_action} disabled={pending === w.id} onChange={(next) => move(w, next)} /></td>
          </tr>))}</tbody></table></div>
      <Pagination page={page} pages={query.data.pages} total={query.data.total} pageSize={20} noun="tasks" onPage={onPage} />
    </>
  );
}

function WorkflowCard({ task, move, pending, onDrag }: { task: Workflow; move: Move; pending: boolean; onDrag: (task: Workflow | null) => void }) {
  return (
    <li draggable={!pending} onDragStart={(e) => { e.dataTransfer.effectAllowed = "move"; e.dataTransfer.setData("text/plain", String(task.id)); onDrag(task); }} onDragEnd={() => onDrag(null)} className={cn("cursor-grab rounded-lg border bg-surface p-3 text-[13px] shadow-card active:cursor-grabbing", pending && "opacity-60")}>
      <p className="leading-snug font-medium">{task.recommended_action}</p>
      <Link to={`/inbox/${task.email_id}`} draggable={false} className="mt-1 flex items-center gap-1.5 text-xs text-muted hover:text-foreground hover:underline"><Mail className="size-3 shrink-0" aria-hidden /><span className="truncate">{task.email_subject || "(no subject)"}</span></Link>
      <div className="mt-2 flex flex-wrap items-center gap-2 text-xs text-muted"><PriorityScore level={task.priority_level} score={task.priority_score} />{task.due_at && <DeadlineCountdown value={task.due_at} muted={task.state === "RESOLVED"} />}</div>
      <div className="mt-1.5 flex items-center justify-between text-xs text-muted"><span>{task.department}</span><StatusSelect state={task.state} label={task.recommended_action} disabled={pending} onChange={(next) => move(task, next)} /></div>
    </li>
  );
}
function Column({ state, filters, move, pending, dragged, source, onDrag }: { state: WorkflowState; filters: Filters; move: Move; pending: number | null; dragged: Workflow | null; source: RefObject<Workflow | null>; onDrag: (task: Workflow | null) => void }) {
  const [size, setSize] = useState(10), [over, setOver] = useState(false), query = useWorkflows({ state, ...filters, page: 1, page_size: size });
  const items = query.data?.items.filter((w) => w.state === state) ?? [], { icon: Icon, badge } = STATE_STYLE[state];
  const accepts = (task: Workflow | null) => task !== null && TRANSITIONS[task.state].includes(state), allowed = accepts(dragged);
  return (
    <section aria-label={humanize(state)} onDragOver={(e) => { if (accepts(source.current)) { e.preventDefault(); setOver(true); } }} onDragLeave={() => setOver(false)} onDrop={(e) => { e.preventDefault(); setOver(false); const task = source.current; if (task && accepts(task)) move(task, state); }}
      className={cn("flex min-w-58 flex-1 flex-col rounded-card bg-surface-2/70 p-2 transition-colors", dragged && !allowed && dragged.state !== state && "opacity-50", allowed && "outline outline-dashed outline-primary/50", over && allowed && "bg-primary-subtle")}>
      <h2 className="flex items-center gap-2 px-1.5 pt-1 pb-2.5 text-[13px] font-medium"><span className={cn("flex size-5 items-center justify-center rounded", badge)}><Icon className="size-3" aria-hidden /></span>{humanize(state)}<span className="tnum ml-auto text-xs text-muted">{formatNumber(query.data?.total)}</span></h2>
      {query.isPending ? <RowsSkeleton rows={3} className="h-20" /> : query.isError ? <ErrorState error={query.error} onRetry={() => void query.refetch()} className="py-6" /> : items.length ? <ul className="space-y-2">{items.map((w) => <WorkflowCard key={w.id} task={w} move={move} pending={pending === w.id} onDrag={onDrag} />)}</ul> : <p className="px-1.5 pb-3 text-xs text-muted">No tasks</p>}
      {query.data && query.data.total > size && size < 100 && <Button size="sm" variant="ghost" className="mt-2" onClick={() => setSize((s) => Math.min(s + 20, 100))}>Show more</Button>}
    </section>
  );
}
function Board({ filters }: { filters: Filters }) {
  const { move, pending } = useMove(), [dragged, setDragged] = useState<Workflow | null>(null), source = useRef<Workflow | null>(null);
  // The ref is current at once for drop handling. The visual hints wait a moment, because Chrome
  // cancels a drag when the page changes while it is starting.
  const drag = (task: Workflow | null) => { source.current = task; setTimeout(() => setDragged(source.current)); };
  // RECEIVED is an internal step: the backend moves every task to CLASSIFIED at once.
  return <div className="thin-scroll flex gap-3 overflow-x-auto pb-3">{WORKFLOW_STATES.filter((s) => s !== "RECEIVED").map((s) => <Column key={s} state={s} filters={filters} move={move} pending={pending} dragged={dragged} source={source} onDrag={drag} />)}</div>;
}

export default function WorkflowsPage() {
  const [params, setParams] = useSearchParams(), dashboard = useDashboard().data, departments = useDepartments();
  const state = WORKFLOW_STATES.find((s) => s === params.get("state")), board = params.get("view") === "board", page = Math.max(1, Number(params.get("page")) || 1);
  const due = params.get("due"), priority = params.get("priority"), filters: Filters = { department: params.get("department") ?? undefined, search: params.get("q") ?? undefined, priority: isPriority(priority) ? priority : undefined, deadline_status: due === "overdue" || due === "approaching" ? due : undefined };
  const change = (changes: Record<string, string | null>) => setParams((p) => { const next = new URLSearchParams(p); if (!("page" in changes)) next.delete("page"); for (const [k, v] of Object.entries(changes)) if (v) next.set(k, v); else next.delete(k); return next; }, { preventScrollReset: true });
  const total = dashboard?.workflow_states.reduce((sum, s) => sum + s.count, 0);
  return (
    <>
      <PageHeader title="Workflow Center" description={<>{total === undefined ? "Recommended tasks" : plural(total, "recommended task")}. Nothing is sent, refunded or reset by this app.</>}
        actions={<Segmented label="Workflow layout" value={board ? "board" : "table"} onChange={(v) => change({ view: v === "board" ? "board" : null })} options={[{ value: "table", name: "Table view", label: <List /> }, { value: "board", name: "Board view", label: <Columns3 /> }]} />} />
      <Card className={cn("overflow-clip", board && "border-0 bg-transparent shadow-none")}>
        <div className={cn("flex flex-wrap items-center gap-2 py-2.5", board ? "pt-0" : "border-b px-4")}>
          <SearchInput label="Search tasks" placeholder="Search task, subject or sender" value={filters.search ?? ""} onChange={(q) => change({ q: q || null })} />
          {!board && <Select aria-label="Status" className="h-9 w-32" value={state ?? ""} onChange={(e) => change({ state: e.target.value || null })}><option value="">Any status</option>{WORKFLOW_STATES.map((x) => <option key={x} value={x}>{humanize(x)}</option>)}</Select>}
          <Select aria-label="Priority" className="h-9 w-32" value={filters.priority ?? ""} onChange={(e) => change({ priority: e.target.value || null })}><option value="">Any priority</option>{PRIORITIES.map((x) => <option key={x} value={x}>{humanize(x)}</option>)}</Select>
          <Select aria-label="Due" className="h-9 w-36" value={filters.deadline_status ?? ""} onChange={(e) => change({ due: e.target.value || null })}><option value="">Any due date</option><option value="overdue">Overdue</option><option value="approaching">Within 48 hours</option></Select>
          <Select aria-label="Department" className="h-9 w-40" value={filters.department ?? ""} onChange={(e) => change({ department: e.target.value || null })}><option value="">All departments</option>{departments.map((d) => <option key={d}>{d}</option>)}</Select>
          {["q", "priority", "due", "department", "state"].some((k) => params.get(k)) && <Button variant="ghost" onClick={() => change({ q: null, priority: null, due: null, department: null, state: null })}><X />Clear all</Button>}
        </div>
        {board ? <Board filters={filters} /> : <TableView state={state} filters={filters} page={page} onPage={(p) => change({ page: String(p) })} />}
      </Card>
    </>
  );
}
