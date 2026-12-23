import { DEMO } from "@/demo/config";
import { Columns2, Download, Inbox, List, MailOpen, SearchX, Upload } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router";
import { toast } from "sonner";
import { PriorityScore } from "@/components/common/badges";
import { EmptyState, errorMessage, ErrorState, PageHeader, Pagination, RowsSkeleton } from "@/components/common/states";
import { Button, Card, Kbd } from "@/components/ui/core";
import { Segmented } from "@/components/ui/overlays";
import { useEmail, useEmailList } from "@/hooks/queries";
import { isTyping } from "@/hooks/use-debounced";
import { useDatePreferences } from "@/hooks/use-preferences";
import { toInboxRow } from "@/lib/adapters";
import { formatNumber, plural } from "@/lib/formatters";
import { cn } from "@/lib/utils";
import { exportEmails } from "@/services/emails";
import { EmailReader } from "../email-review/email-reader";
import { mainReason } from "../email-review/decision-strip";
import { earning, FactorRows, ScoreTrack } from "../email-review/score-build";
import { ConnectGmailOffer } from "../gmail/gmail-card";
import { CsvUploadDialog } from "./csv-upload-dialog";
import { EmailCards, EmailTable } from "./email-table";
import { FilterBar } from "./filter-bar";
import { activeFilters, PAGE_SIZE, reviewLink, toListQuery, withParams } from "./inbox-params";

function Preview({ id, link }: { id: number; link: string }) {
  const { data, error, isPending, refetch } = useEmail(id);
  if (isPending) return <RowsSkeleton rows={5} />;
  if (error) return <ErrorState error={error} onRetry={() => void refetch()} />;
  const p = data.prediction.priority;
  return (
    <div className="space-y-4 p-5">
      <div className="flex items-center justify-between gap-3"><span className="min-w-0"><PriorityScore level={data.effective.priority.value as typeof data.current_priority.level} score={data.current_priority.score} /><span className="mt-0.5 block truncate text-xs text-muted">{mainReason(data).text}</span></span><Button asChild size="sm" variant="primary"><Link to={link}><MailOpen />Open full review</Link></Button></div>
      <EmailReader review={data} highlight />
      <div className="border-t pt-4"><h3 className="mb-3 text-sm font-semibold tracking-tight">Why this priority?</h3><ScoreTrack calculation={{ ...p, rules: p.applied_rules }} order={earning(p.factors)} /><div className="mt-2"><FactorRows factors={p.factors} order={earning(p.factors)} /></div></div>
    </div>
  );
}

export default function InboxPage() {
  const [params, setParams] = useSearchParams(), navigate = useNavigate(), { timeZone } = useDatePreferences();
  const [importing, setImporting] = useState(false), [exporting, setExporting] = useState(false), [active, setActive] = useState(0);
  const query = useMemo(() => toListQuery(params, timeZone), [params, timeZone]), list = useEmailList(query);
  const items = useMemo(() => list.data?.items ?? [], [list.data]);
  const rows = useMemo(() => items.map(toInboxRow), [items]);
  const split = params.get("view") === "split", selected = Number(params.get("selected")) || rows[0]?.id;
  const change = useCallback((changes: Record<string, string | null>, replace = false) => { setActive(0); setParams((p) => withParams(p, changes), { replace, preventScrollReset: true }); }, [setParams]);
  const link = useCallback((id: number) => reviewLink(id, params), [params]);
  const open = useCallback((id: number) => void navigate(link(id)), [navigate, link]);
  const select = useCallback((id: number) => { if (matchMedia("(min-width: 1024px)").matches) setParams((p) => withParams(p, { selected: String(id) }), { replace: true, preventScrollReset: true }); else open(id); }, [setParams, open]);

  useEffect(() => {
    const listen = (e: KeyboardEvent) => {
      if (isTyping(e) || !rows.length) return;
      const step = e.key === "j" ? 1 : e.key === "k" ? -1 : 0;
      const current = split ? Math.max(rows.findIndex((r) => r.id === selected), 0) : active;
      if (step) { e.preventDefault(); const next = Math.min(Math.max(current + step, 0), rows.length - 1); setActive(next); if (split) select(rows[next]!.id); }
      else if (e.key === "Enter" && !(e.target as HTMLElement).closest("a, button")) { const row = rows[current]; if (row) open(row.id); }
    };
    window.addEventListener("keydown", listen);
    return () => window.removeEventListener("keydown", listen);
  }, [rows, active, split, selected, open, select]);

  const download = async () => {
    setExporting(true);
    try {
      const { sort: _sort, order: _order, page: _page, page_size: _size, ...filters } = query;
      const url = URL.createObjectURL(new Blob([await exportEmails(filters)], { type: "text/csv" }));
      Object.assign(document.createElement("a"), { href: url, download: "priorix-emails.csv" }).click();
      URL.revokeObjectURL(url);
    } catch (error) { toast.error(errorMessage(error)); } finally { setExporting(false); }
  };
  const sort = (column: "priority" | "sender" | "received_at") => change({ sort: column, order: query.sort === column ? (query.order === "asc" ? "desc" : "asc") : column === "sender" ? "asc" : "desc" });
  const filtered = activeFilters(params).length > 0;
  const table = <EmailTable rows={rows} active={active} onActive={setActive} link={link} onOpen={open} sort={query.sort} order={query.order} onSort={sort} />;
  return (
    <>
      <PageHeader title="Smart Inbox" description={list.data ? <span aria-live="polite">{plural(list.data.total, "email")}{filtered ? " match the current filters" : ""}</span> : "Loading emails"}
        actions={<><Segmented label="Inbox layout" className="hidden lg:block" value={split ? "split" : "table"} onChange={(v) => change({ view: v === "split" ? "split" : null, selected: null }, true)} options={[{ value: "table", name: "Table view", label: <List /> }, { value: "split", name: "Split view", label: <Columns2 /> }]} />
          <Button onClick={() => void download()} loading={exporting}>{!exporting && <Download />}Export</Button>{!DEMO && <Button onClick={() => setImporting(true)}><Upload />Import CSV</Button>}</>} />
      <Card className="overflow-clip">
        <div className="border-b px-4 py-2.5"><FilterBar params={params} onChange={change} /></div>
        {list.isPending ? <RowsSkeleton rows={12} /> : list.isError && !list.data ? <ErrorState error={list.error} onRetry={() => void list.refetch()} />
          : !rows.length ? (filtered ? <EmptyState icon={SearchX} title="No emails match these filters" action={<Button onClick={() => setParams({})}>Clear all filters</Button>}>Try fewer filters or a different search.</EmptyState> : <EmptyState icon={Inbox} title="No emails yet" action={<div className="flex flex-wrap justify-center gap-2"><ConnectGmailOffer /><Button onClick={() => setImporting(true)}><Upload />Import CSV</Button></div>}>Emails appear here as soon as they are imported.</EmptyState>)
            : <div className={cn("transition-opacity", list.isPlaceholderData && "opacity-60")} aria-busy={list.isPlaceholderData}>
              {split ? <div className="grid grid-cols-1 lg:grid-cols-[22rem_1fr]"><div className="thin-scroll min-w-0 lg:sticky lg:top-14 lg:max-h-[calc(100dvh-3.5rem)] lg:overflow-y-auto lg:border-r"><EmailCards rows={rows} active={rows.findIndex((r) => r.id === selected)} link={link} onActive={() => {}} onOpen={select} /></div><div className="hidden min-w-0 lg:block">{selected && <Preview key={selected} id={selected} link={link(selected)} />}</div></div>
                : <><div className="hidden md:block">{table}</div><div className="md:hidden"><EmailCards rows={rows} active={-1} link={link} onActive={() => {}} onOpen={open} /></div></>}
            </div>}
        {list.data && <Pagination page={query.page} pages={list.data.pages} total={list.data.total} pageSize={PAGE_SIZE} noun="emails" onPage={(p) => { change({ page: String(p), selected: null }); window.scrollTo({ top: 0 }); }} />}
      </Card>
      <p className="mt-3 hidden items-center gap-1.5 text-xs text-muted md:flex"><Kbd>J</Kbd><Kbd>K</Kbd> move, <Kbd>Enter</Kbd> open. {formatNumber(PAGE_SIZE)} emails per page.</p>
      <CsvUploadDialog open={importing} onOpenChange={setImporting} />
    </>
  );
}
