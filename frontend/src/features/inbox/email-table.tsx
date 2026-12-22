import { createColumnHelper, flexRender, getCoreRowModel, useReactTable } from "@tanstack/react-table";
import { ArrowDown, ArrowUp, Copy, MessagesSquare, UserPen } from "lucide-react";
import { useEffect, useMemo, useRef } from "react";
import { Link } from "react-router";
import { DeadlineCountdown, PriorityScore, StatusBadge } from "@/components/common/badges";
import { Timestamp } from "@/components/common/states";
import { Tooltip } from "@/components/ui/overlays";
import { usePreferences } from "@/hooks/use-preferences";
import { plural } from "@/lib/formatters";
import { cn } from "@/lib/utils";
import type { InboxRow } from "@/types/view-models";

export function RowFlags({ row }: { row: InboxRow }) {
  return (
    <span className="flex shrink-0 items-center gap-1.5 text-muted [&_svg]:size-3.5">
      {row.messages > 1 && <Tooltip content={`${plural(row.messages, "message")}, ${plural(row.followUps, "customer follow-up")}`}><span className="tnum flex items-center gap-1 text-xs"><MessagesSquare aria-hidden />{row.messages}<span className="sr-only"> messages in thread</span></span></Tooltip>}
      {row.isDuplicate && <Tooltip content="Duplicate of an earlier email"><span><Copy aria-label="Duplicate" /></span></Tooltip>}
      {row.corrected && <Tooltip content="Corrected by a person"><span className="text-primary-ink"><UserPen aria-label="Human corrected" /></span></Tooltip>}
    </span>
  );
}

const column = createColumnHelper<InboxRow>();
interface Props { rows: InboxRow[]; active: number; onActive: (index: number) => void; link: (id: number) => string; onOpen: (id: number) => void; sort: string; order: string; onSort: (column: "priority" | "sender" | "received_at") => void }

export function EmailTable({ rows, active, onActive, link, onOpen, sort, order, onSort }: Props) {
  const compact = usePreferences((s) => s.density) === "compact", body = useRef<HTMLTableSectionElement>(null);
  const columns = useMemo(() => [
    column.accessor("priority", { header: "Priority", meta: { sort: "priority" }, cell: ({ row }) => <PriorityScore level={row.original.priority} score={row.original.score} /> }),
    column.accessor("sender", { header: "Sender", meta: { sort: "sender", className: "max-w-48" }, cell: (c) => <span className="block truncate" title={c.getValue()}>{c.getValue()}</span> }),
    column.accessor("subject", { header: "Email", meta: { className: "w-full max-w-0 min-w-52" }, cell: ({ row }) => (
      <span className="flex items-center gap-2"><span className="min-w-0 flex-1 truncate"><Link to={link(row.original.id)} onClick={(e) => e.stopPropagation()} className="font-medium hover:underline">{row.original.subject}</Link><span className="ml-2 text-muted">{row.original.preview}</span></span><RowFlags row={row.original} /></span>) }),
    column.accessor("category", { header: "Category", meta: { className: "hidden 2xl:table-cell" }, cell: (c) => <span className="whitespace-nowrap text-muted">{c.getValue() ?? "Unclassified"}</span> }),
    column.accessor("department", { header: "Department", meta: { className: "hidden xl:table-cell" }, cell: (c) => <span className="whitespace-nowrap text-muted">{c.getValue() ?? "Not routed"}</span> }),
    column.display({ id: "deadline", header: "Deadline", meta: { className: "hidden xl:table-cell" }, cell: ({ row }) => <DeadlineCountdown value={row.original.deadline} muted={row.original.state === "RESOLVED"} blank /> }),
    column.display({ id: "state", header: "Task status", meta: { className: "hidden lg:table-cell" }, cell: ({ row }) => <StatusBadge state={row.original.state} /> }),
    column.accessor("receivedAt", { header: "Received", meta: { sort: "received_at", className: "text-right" }, cell: (c) => <Timestamp value={c.getValue()} className="text-xs text-muted" /> }),
  ], [link]);
  // eslint-disable-next-line react-hooks/incompatible-library -- TanStack Table manages its own memoisation
  const table = useReactTable({ data: rows, columns, getCoreRowModel: getCoreRowModel(), getRowId: (r) => String(r.id), manualPagination: true, manualSorting: true });
  useEffect(() => { body.current?.querySelector('[data-active="true"]')?.scrollIntoView({ block: "nearest" }); }, [active]);
  type Meta = { sort?: "priority" | "sender" | "received_at"; className?: string } | undefined;
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-[13px]">
        <thead className="text-xs text-muted">{table.getHeaderGroups().map((g) => <tr key={g.id} className="border-b">{g.headers.map((h) => {
          const meta = h.column.columnDef.meta as Meta, sorted = meta?.sort === sort;
          return <th key={h.id} aria-sort={sorted ? (order === "asc" ? "ascending" : "descending") : undefined} className={cn("px-3 py-2 font-medium whitespace-nowrap first:pl-5 last:pr-5", meta?.className)}>
            {meta?.sort ? <button type="button" onClick={() => onSort(meta.sort!)} className={cn("inline-flex items-center gap-1 hover:text-foreground", sorted && "text-foreground")}>{flexRender(h.column.columnDef.header, h.getContext())}{sorted && (order === "asc" ? <ArrowUp className="size-3" aria-hidden /> : <ArrowDown className="size-3" aria-hidden />)}</button> : flexRender(h.column.columnDef.header, h.getContext())}</th>;
        })}</tr>)}</thead>
        <tbody ref={body}>{table.getRowModel().rows.map((row) => (
          <tr key={row.id} data-active={row.index === active} onClick={() => onOpen(row.original.id)} onMouseMove={() => { if (row.index !== active) onActive(row.index); }}
            className={cn("cursor-pointer border-b transition-colors last:border-0 data-[active=true]:bg-surface-2/70", row.original.priority === "CRITICAL" && "shadow-[inset_3px_0_0_var(--critical)]")}>
            {row.getVisibleCells().map((cell) => <td key={cell.id} className={cn("px-3 first:pl-5 last:pr-5", compact ? "h-8.5" : "h-10.5", (cell.column.columnDef.meta as Meta)?.className)}>{flexRender(cell.column.columnDef.cell, cell.getContext())}</td>)}
          </tr>))}</tbody>
      </table>
    </div>
  );
}

/** Compact list for split view and small screens. */
export function EmailCards({ rows, active, link, onOpen, onActive }: Pick<Props, "rows" | "active" | "link" | "onOpen" | "onActive">) {
  return (
    <ul>{rows.map((r, i) => (
      <li key={r.id} className={cn("border-b last:border-0", r.priority === "CRITICAL" && "shadow-[inset_3px_0_0_var(--critical)]")}>
        <Link to={link(r.id)} data-active={i === active} onFocus={() => onActive(i)} onClick={(e) => { if (!e.metaKey && !e.ctrlKey) { e.preventDefault(); onOpen(r.id); } }} className="block px-4 py-2.5 -outline-offset-2 transition-colors hover:bg-surface-2/60 data-[active=true]:bg-primary-subtle/60">
          <span className="flex items-center justify-between gap-2 text-xs text-muted"><span className="truncate">{r.sender}</span><Timestamp value={r.receivedAt} /></span>
          <span className="mt-0.5 block truncate text-[13px] font-medium">{r.subject}</span>
          <span className="mt-0.5 block h-4.5 truncate text-xs text-muted">{r.preview}</span>
          <span className="mt-1.5 flex items-center gap-2"><PriorityScore level={r.priority} score={r.score} />{r.deadline && <DeadlineCountdown value={r.deadline} />}<span className="ml-auto"><RowFlags row={r} /></span></span>
        </Link>
      </li>))}</ul>
  );
}
