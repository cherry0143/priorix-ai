import { CircleAlert, RefreshCw, Unplug, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { createPortal } from "react-dom";
import { ApiError } from "@/services/api-client";
import { cn } from "@/lib/utils";
import { relativeTime, formatDateTime } from "@/lib/date-utils";
import { initials } from "@/lib/formatters";
import { useNow } from "@/hooks/queries";
import { useDatePreferences } from "@/hooks/use-preferences";
import { useMedia } from "@/hooks/use-media";
import { usePageSlots } from "../layout/page-slots";
import { Button, Skeleton } from "../ui/core";
import { Tooltip } from "../ui/overlays";

export function EmptyState({ icon: Icon, title, children, action, className }: { icon: LucideIcon; title: string; children?: ReactNode; action?: ReactNode; className?: string }) {
  return (
    <div className={cn("flex flex-col items-center justify-center px-6 py-12 text-center", className)}>
      <Icon className="size-6 text-muted" aria-hidden strokeWidth={1.5} />
      <p className="mt-3 text-sm font-medium">{title}</p>
      {children && <div className="mt-1 max-w-sm text-[13px] text-muted">{children}</div>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}
export const errorMessage = (error: unknown) => (error instanceof ApiError ? error.message : "Something went wrong while loading this.");
export function ErrorState({ error, onRetry, title, className }: { error: unknown; onRetry?: () => void; title?: string; className?: string }) {
  const offline = error instanceof ApiError && error.kind !== "http", outdated = error instanceof ApiError && error.kind === "outdated";
  return (
    <div role="alert" className={cn("flex flex-col items-center justify-center px-6 py-12 text-center", className)}>
      {offline ? <Unplug className="size-6 text-critical-ink" aria-hidden strokeWidth={1.5} /> : <CircleAlert className="size-6 text-critical-ink" aria-hidden strokeWidth={1.5} />}
      <p className="mt-3 text-sm font-medium">{outdated ? "Restart the backend" : title ?? (offline ? "Backend unavailable" : "This could not be loaded")}</p>
      <p className="mt-1 max-w-sm text-[13px] text-muted">{errorMessage(error)}</p>
      {onRetry && <Button size="sm" className="mt-4" onClick={onRetry}><RefreshCw />Try again</Button>}
    </div>
  );
}
export const RowsSkeleton = ({ rows = 6, className = "h-12" }: { rows?: number; className?: string }) => (
  // Shaped like the rows that replace it: a mark, a line of varying length, and a trailing value.
  <div role="status" aria-label="Loading" className="divide-y">{Array.from({ length: rows }, (_, i) => <div key={i} className={cn("flex items-center gap-4 px-5", className)}><Skeleton className="h-5 w-8 rounded-md" /><Skeleton className={cn("h-3", ["w-2/5", "w-3/5", "w-1/2", "w-1/3"][i % 4])} /><Skeleton className="ml-auto h-3 w-14" /></div>)}</div>
);

export function Timestamp({ value, className }: { value: string | null | undefined; className?: string }) {
  const now = useNow(), prefs = useDatePreferences();
  return <Tooltip content={formatDateTime(value, prefs)}><time dateTime={value ?? undefined} className={cn("tnum whitespace-nowrap", className)}>{relativeTime(value, now)}</time></Tooltip>;
}
export const Avatar = ({ address, className }: { address: string; className?: string }) => (
  <span aria-hidden className={cn("flex size-8 shrink-0 items-center justify-center rounded-full bg-surface-2 text-[11px] font-semibold text-muted dark:bg-border", className)}>{initials(address)}</span>
);

/** Fills the top bar with the page's title and actions. On small screens actions stay on the page. */
export function PageHeader({ title, description, actions, leading }: { title: ReactNode; description?: ReactNode; actions?: ReactNode; leading?: ReactNode }) {
  const slots = usePageSlots(), wide = useMedia("(min-width: 1024px)");
  return (
    <>
      {slots.title && createPortal(<div className="flex min-w-0 items-center gap-3">{leading}<h1 className="truncate text-base font-semibold tracking-tight">{title}</h1>{description && <p className="hidden truncate border-l pl-3 text-[13px] text-muted xl:block">{description}</p>}</div>, slots.title)}
      {actions && (wide && slots.actions ? createPortal(actions, slots.actions) : <div className="mb-3 flex flex-wrap items-center gap-2">{actions}</div>)}
    </>
  );
}
export function Pagination({ page, pages, total, pageSize, onPage, noun }: { page: number; pages: number; total: number; pageSize: number; onPage: (page: number) => void; noun: string }) {
  if (!total) return null;
  return (
    <nav aria-label="Pagination" className="flex flex-wrap items-center justify-between gap-3 border-t px-5 py-2 text-[13px] text-muted">
      <p className="tnum" aria-live="polite">{(page - 1) * pageSize + 1}–{Math.min(page * pageSize, total)} of {total} {noun}</p>
      <div className="flex items-center gap-2">
        <Button size="sm" disabled={page <= 1} onClick={() => onPage(page - 1)}>Previous</Button>
        <span className="tnum">Page {page} of {pages}</span>
        <Button size="sm" disabled={page >= pages} onClick={() => onPage(page + 1)}>Next</Button>
      </div>
    </nav>
  );
}
