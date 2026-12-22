import { Search, SlidersHorizontal, X } from "lucide-react";
import { useEffect, useState } from "react";
import { PRIORITY_STYLE } from "@/components/common/badges";
import { Button, Input, Select } from "@/components/ui/core";
import { Popover } from "@/components/ui/overlays";
import { useCategories, useDashboard } from "@/hooks/queries";
import { useDebounced } from "@/hooks/use-debounced";
import { PRIORITIES } from "@/lib/domain";
import { cn } from "@/lib/utils";
import { activeFilters, FILTER_KEYS } from "./inbox-params";

type Change = (changes: Record<string, string | null>, replace?: boolean) => void;
export function SearchInput({ value, onChange, placeholder, label }: { value: string; onChange: (value: string) => void; placeholder: string; label: string }) {
  const [text, setText] = useState(value), [seen, setSeen] = useState(value), settled = useDebounced(text);
  if (value !== seen) { setSeen(value); setText(value); } // the URL changed elsewhere, for example "clear all"
  useEffect(() => { if (settled === text && settled.trim() !== value) onChange(settled.trim()); }, [settled]); // eslint-disable-line react-hooks/exhaustive-deps -- only a settled value triggers a search
  return (
    <div className="relative min-w-48 flex-1 md:max-w-sm">
      <Search className="absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted" aria-hidden />
      <Input type="search" aria-label={label} value={text} onChange={(e) => setText(e.target.value)} placeholder={placeholder} className="h-9 pl-9 text-[13px]" />
    </div>
  );
}

export function FilterBar({ params, onChange }: { params: URLSearchParams; onChange: Change }) {
  const categories = useCategories().data, departments = useDashboard().data?.by_department;
  const priority = params.get("priority"), review = params.get("review") === "1", overdue = params.get("due") === "overdue", advanced = ["category", "department", "case", "due", "from", "to"].filter((k) => params.get(k)).length;
  const chip = "h-9 rounded-lg px-2.5 text-[13px] font-medium transition-colors";
  return (
    <div className="flex flex-wrap items-center gap-2">
      <SearchInput label="Search emails" placeholder="Search subject, body or sender" value={params.get("q") ?? ""} onChange={(q) => onChange({ q: q || null }, true)} />
      <div className="thin-scroll flex max-w-full gap-1 overflow-x-auto" role="group" aria-label="Priority filter">
        <button type="button" aria-pressed={!priority && !review && !overdue} onClick={() => onChange({ priority: null, review: null, due: null })} className={cn(chip, !priority && !review && !overdue ? "bg-primary-subtle text-primary-ink" : "text-muted hover:bg-surface-2")}>All</button>
        {PRIORITIES.map((p) => <button key={p} type="button" aria-pressed={priority === p} onClick={() => onChange({ priority: priority === p ? null : p })} className={cn(chip, "flex items-center gap-1.5", priority === p ? "bg-primary-subtle text-primary-ink" : "text-muted hover:bg-surface-2")}><span className={cn("size-2 rounded-full", PRIORITY_STYLE[p].mark)} aria-hidden />{PRIORITY_STYLE[p].label}</button>)}
        <button type="button" aria-pressed={overdue} onClick={() => onChange({ due: overdue ? null : "overdue" })} className={cn(chip, overdue ? "bg-primary-subtle text-primary-ink" : "text-muted hover:bg-surface-2")}>Overdue</button>
        <button type="button" aria-pressed={review} onClick={() => onChange({ review: review ? null : "1" })} className={cn(chip, "whitespace-nowrap", review ? "bg-primary-subtle text-primary-ink" : "text-muted hover:bg-surface-2")}>Needs review</button>
      </div>
      <Popover trigger={<Button className="ml-auto"><SlidersHorizontal />Filters{advanced > 0 && <span className="tnum rounded bg-primary px-1.5 text-[11px] text-on-primary">{advanced}</span>}</Button>} className="w-72 space-y-3">
        {([["category", "Category", categories?.map((c) => c.name)], ["department", "Department", departments?.flatMap((d) => (d.name ? [d.name] : []))]] as const).map(([key, label, options]) => (
          <label key={key} className="block space-y-1 text-xs font-medium text-muted">{label}
            <Select className="block h-9" value={params.get(key) ?? ""} onChange={(e) => onChange({ [key]: e.target.value || null })}><option value="">Any</option>{options?.map((o) => <option key={o}>{o}</option>)}</Select></label>))}
        {([["case", "Case", [["open", "Unresolved"], ["resolved", "Resolved"]]], ["due", "Deadline of open cases", [["approaching", "Within 48 hours"], ["overdue", "Overdue"]]]] as const).map(([key, label, options]) => (
          <label key={key} className="block space-y-1 text-xs font-medium text-muted">{label}
            <Select className="block h-9" value={params.get(key) ?? ""} onChange={(e) => onChange({ [key]: e.target.value || null })}><option value="">Any</option>{options.map(([value, text]) => <option key={value} value={value}>{text}</option>)}</Select></label>))}
        <div className="grid grid-cols-2 gap-2">{([["from", "Received from"], ["to", "Received to"]] as const).map(([key, label]) => <label key={key} className="space-y-1 text-xs font-medium text-muted">{label}<Input type="date" className="h-9 px-2 text-xs text-foreground" value={params.get(key) ?? ""} onChange={(e) => onChange({ [key]: e.target.value || null })} /></label>)}</div>
      </Popover>
      <Select aria-label="Sort emails" className="h-9 w-36" value={`${params.get("sort") ?? "received_at"}:${params.get("order") ?? (params.get("sort") === "sender" ? "asc" : "desc")}`} onChange={(e) => { const [sort = "", order = ""] = e.target.value.split(":"); onChange({ sort, order }); }}>
        <option value="received_at:desc">Newest first</option><option value="received_at:asc">Oldest first</option><option value="priority:desc">Highest priority</option><option value="priority:asc">Lowest priority</option><option value="sender:asc">Sender A to Z</option><option value="sender:desc">Sender Z to A</option>
      </Select>
      {activeFilters(params).length > 0 && <Button variant="ghost" onClick={() => onChange(Object.fromEntries(FILTER_KEYS.map((k) => [k, null])))}><X />Clear all</Button>}
    </div>
  );
}
