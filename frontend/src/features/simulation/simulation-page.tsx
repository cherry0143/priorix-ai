import { DEMO } from "@/demo/config";
import { ArrowRight, FastForward, RotateCcw, TriangleAlert } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";
import { toast } from "sonner";
import { PRIORITY_STYLE, PriorityBadge } from "@/components/common/badges";
import { EmptyState, errorMessage, ErrorState, PageHeader } from "@/components/common/states";
import { Button, Card, Input, Skeleton } from "@/components/ui/core";
import { Segmented } from "@/components/ui/overlays";
import { useAdvance, useDashboard, useEmailList, useResetSimulation, useSimulationHistory, useSimulationStatus } from "@/hooks/queries";
import { useDatePreferences } from "@/hooks/use-preferences";
import { formatDateTime, isoToWallTime, wallTimeToIso } from "@/lib/date-utils";
import { RULE_LABEL } from "@/lib/domain";
import { formatHours, formatPoints, humanize, plural } from "@/lib/formatters";
import { cn } from "@/lib/utils";
import type { FactorName, SimulationResult } from "@/types/api";
import { AnimatedScore } from "../email-review/priority-panel";
import { CaseField, RollingClock, StepRail } from "./time-stage";

const STEPS = [[1, "+1 hour"], [6, "+6 hours"], [12, "+12 hours"], [24, "+24 hours"], [72, "+3 days"]] as const;
const WEEK = 7 * 86_400_000;
const LEAD = { weeks: 3 * WEEK, week: WEEK };
type Start = "weeks" | "week" | "latest" | "custom";
export const newlyCritical = (r: SimulationResult) => r.items.filter((i) => i.after.level === "CRITICAL" && i.before.level !== "CRITICAL");

/** Old and new score on one short 0 to 100 line. */
const Shift = ({ before, after, color }: { before: number; after: number; color: string }) => (
  <span className="relative block h-3 min-w-28" aria-hidden><span className="absolute top-1/2 h-px w-full bg-border" /><span className="absolute top-1/2 h-1 -translate-y-1/2 rounded-full opacity-40" style={{ left: `${Math.min(before, after)}%`, width: `${Math.abs(after - before)}%`, background: color }} />
    <span className="absolute top-1/2 size-1.5 -translate-1/2 rounded-full bg-muted" style={{ left: `${before}%` }} /><span className="absolute top-1/2 size-2.5 -translate-1/2 rounded-full" style={{ left: `${after}%`, background: color }} /></span>
);
function Changes({ result }: { result: SimulationResult }) {
  if (!result.items.length) return <EmptyState icon={FastForward} title="No priority changed in this step" className="py-8">{plural(result.open_cases_recalculated, "open case")} were recalculated. Try a longer step or an earlier starting point.</EmptyState>;
  return (
    <div className="overflow-x-auto"><table className="w-full text-left text-[13px]"><thead className="text-xs text-muted"><tr className="border-b [&>th]:px-3 [&>th]:py-2 [&>th]:font-medium [&>th:first-child]:pl-5 [&>th:last-child]:pr-5"><th>Email</th><th className="text-right">Before</th><th className="hidden w-1/6 md:table-cell"><span className="sr-only">Change</span></th><th>After</th><th>Priority</th><th className="hidden lg:table-cell">Why it changed</th></tr></thead>
      <tbody>{result.items.map((i) => { const crossed = i.before.level !== i.after.level, color = PRIORITY_STYLE[i.after.level].color; return (
        <tr key={`${result.current_time}-${i.email_id}`} className={cn("border-b last:border-0 hover:bg-surface-2/50 [&>td]:px-3 [&>td]:py-1.5 [&>td:first-child]:pl-5 [&>td:last-child]:pr-5", crossed && "anim-flash bg-surface-2/40")} style={crossed ? { boxShadow: `inset 3px 0 0 ${color}` } : undefined}>
          <td className="max-w-64"><Link to={`/inbox/${i.email_id}`} className={cn("block truncate hover:underline", crossed && "font-semibold")}>{i.subject || "(no subject)"}</Link></td><td className="tnum text-right text-muted">{formatPoints(i.before.score)}</td><td className="hidden md:table-cell"><Shift before={i.before.score} after={i.after.score} color={color} /></td><td className="tnum font-semibold">{formatPoints(i.after.score)}</td>
          <td className="whitespace-nowrap">{crossed ? <span className="flex items-center gap-1.5"><span className="text-muted">{PRIORITY_STYLE[i.before.level].label}</span><ArrowRight className="size-3 text-muted" aria-label="to" /><PriorityBadge level={i.after.level} /></span> : <span className="text-muted">{PRIORITY_STYLE[i.after.level].label}, same level</span>}</td>
          <td className="hidden text-xs text-muted lg:table-cell">{Object.entries(i.changed_factors).map(([name, f]) => `${humanize(name as FactorName)} ${formatPoints(f.before)} to ${formatPoints(f.after)}`).join("; ")}{i.rules_after.includes("imminent_or_overdue_deadline") && <span className="font-medium text-foreground">. {RULE_LABEL.imminent_or_overdue_deadline}</span>}</td>
        </tr>); })}</tbody></table></div>
  );
}

export default function SimulationPage() {
  const status = useSimulationStatus(), history = useSimulationHistory().data, dashboard = useDashboard().data, advance = useAdvance(), reset = useResetSimulation(), prefs = useDatePreferences();
  const latest = useEmailList({ sort: "received_at", order: "desc", page: 1, page_size: 1 }).data?.items[0]?.received_at;
  const [start, setStart] = useState<Start>("weeks"), [custom, setCustom] = useState(""), [hours, setHours] = useState(""), [picked, setPicked] = useState<number | null>(null);
  const active = status.data?.active ?? false, busy = advance.isPending || reset.isPending, step = Number(hours), valid = step > 0 && step <= 8760;
  const index = picked ?? history.length - 1, result = history[index], due = dashboard?.deadlines;
  const startAt = start === "custom" ? (custom ? wallTimeToIso(custom, prefs.timeZone) : undefined) : (start === "week" || start === "weeks") && latest ? new Date(Date.parse(latest) - LEAD[start]).toISOString() : undefined;
  const begin = startAt ?? (start === "latest" ? latest : undefined), shownTime = result?.current_time ?? (active ? status.data?.current_time : begin);
  const origin = new Map<number, number>();
  for (const past of history.slice(0, index + 1)) for (const item of past.items) if (!origin.has(item.email_id)) origin.set(item.email_id, item.before.score);
  const run = (amount: number) => { if (busy) return; setPicked(null); advance.mutate({ hours: amount, start: "latest_email", ...(!active && startAt ? { start_at: startAt } : {}) }, { onError: (e) => toast.error(errorMessage(e)) }); };
  if (status.isError) return <><PageHeader title="Time Simulator" /><Card><ErrorState error={status.error} onRetry={() => void status.refetch()} /></Card></>;
  const facts: [string, number | undefined][] = [["Open cases", dashboard?.open_conversations], [`Due within ${due?.window_hours ?? 48} h`, due?.approaching], ["Overdue", due?.overdue]];
  return (
    <>
      <PageHeader title="Time Simulator" description="See how waiting changes priorities. Nothing stored is changed." actions={active ? <Button loading={reset.isPending} disabled={busy} onClick={() => reset.mutate(undefined, { onSuccess: () => { setPicked(null); toast.success("Back to real time"); }, onError: (e) => toast.error(errorMessage(e)) })}>{!reset.isPending && <RotateCcw />}Reset to real time</Button> : undefined} />
      <div className="space-y-3">
        {/* A dark stage in both themes: simulated time should never look like the ordinary workspace. */}
        <section aria-label="Simulation" className="dark overflow-clip rounded-card bg-[#10122a] text-foreground">
          <div className="grid lg:grid-cols-[17rem_minmax(0,1fr)]">
            <div className="flex flex-col justify-between gap-5 p-6">
              <div><p className="mb-3 flex items-center gap-2 text-xs font-medium text-muted"><span className={cn("size-2 rounded-full", active ? "bg-medium" : "bg-none")} aria-hidden />{active ? "Simulated time" : "Starts at"}</p>
                {shownTime ? <RollingClock key={result?.current_time ?? "start"} from={result?.previous_time} to={shownTime} /> : <Skeleton className="h-16 w-40" />}
                {active && <p className="tnum mt-1 text-xs text-muted">{formatHours(status.data?.advanced_hours)} ahead of the starting point</p>}</div>
              <dl className="grid grid-cols-3 gap-3 lg:grid-cols-1 lg:gap-1.5">{facts.map(([label, value]) => <div key={label} className="lg:flex lg:items-baseline lg:justify-between"><dt className="text-xs text-muted">{label}</dt><dd className="tnum text-lg leading-6 font-semibold"><AnimatedScore value={active ? (value ?? null) : null} /></dd></div>)}</dl>
            </div>
            <div className="min-w-0 border-t border-border p-6 lg:border-t-0 lg:border-l">
              {result?.items.length ? <CaseField key={result.current_time} result={result} origin={origin} />
                : <div className="flex h-58 flex-col items-center justify-center text-center"><p className="text-base font-semibold">{result ? "Nothing moved in this step" : active ? "Advance again to see cases move" : "Move time forward and watch cases rise"}</p><p className="mt-1 max-w-md text-[13px] text-muted">{result ? `${plural(result.open_cases_recalculated, "open case")} were recalculated and kept their scores.` : active ? "A simulation is running, but its earlier steps are not stored by the backend." : "Each case is recalculated by the backend as deadlines approach and follow-ups go unanswered."}</p></div>}
            </div>
          </div>
          {history.length > 1 && <div className="border-t border-border px-6 py-3"><StepRail history={history} selected={index} onSelect={setPicked} /></div>}
          <div className="flex flex-wrap items-center gap-x-5 gap-y-3 border-t border-border px-6 py-3.5">
            <div role="group" aria-label="Advance time" className="flex flex-wrap gap-2">{STEPS.filter(([amount]) => !DEMO || amount === 24 || amount === 72).map(([amount, label]) => <Button key={amount} variant={amount === 24 ? "primary" : "outline"} loading={advance.isPending && advance.variables.hours === amount} disabled={busy || (!active && !begin)} onClick={() => run(amount)}>{label}</Button>)}</div>
            {!DEMO && <form className="flex items-center gap-2" onSubmit={(e) => { e.preventDefault(); if (valid) run(step); }}><Input aria-label="Custom hours" type="number" min={0.5} max={8760} step={0.5} placeholder="Hours" value={hours} onChange={(e) => setHours(e.target.value)} className="h-9 w-22" />{valid && <Button type="submit" disabled={busy}><FastForward />Advance</Button>}</form>}
            {!active && !DEMO && <div className="ml-auto flex flex-wrap items-center gap-2 text-[13px]"><span className="text-muted">Start from</span><Segmented<Start> label="Starting point" value={start} onChange={setStart} options={[{ value: "weeks", label: "3 weeks before the last email" }, { value: "week", label: "1 week" }, { value: "latest", label: "Last email" }, { value: "custom", label: "Other" }]} />
              {start === "custom" && <Input aria-label="Start from" type="datetime-local" value={custom} max={status.data && isoToWallTime(status.data.real_time, prefs.timeZone)} onChange={(e) => setCustom(e.target.value)} className="h-9 w-52 text-[13px]" />}</div>}
          </div>
        </section>
        {result && newlyCritical(result).length > 0 && <p role="alert" className="flex items-center gap-2 rounded-card bg-critical-solid px-5 py-2.5 text-[13px] font-medium text-white"><TriangleAlert className="size-4" aria-hidden />{plural(newlyCritical(result).length, "case")} became critical in this step.</p>}
        {result && <Card><div className="flex flex-wrap items-baseline gap-x-3 px-5 pt-3.5 pb-1"><h2 className="text-sm font-semibold tracking-tight">What changed</h2><p className="tnum text-xs text-muted">{formatDateTime(result.previous_time, prefs)} compared with {formatDateTime(result.current_time, prefs)}</p><p className="tnum ml-auto text-xs text-muted">{result.changed} of {result.open_cases_recalculated} recalculated cases, {result.level_changes} to another level</p></div><Changes result={result} /></Card>}
      </div>
    </>
  );
}
