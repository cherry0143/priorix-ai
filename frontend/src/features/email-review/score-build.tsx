import { FlaskConical, RotateCcw } from "lucide-react";
import { motion } from "motion/react";
import { Link } from "react-router";
import { PRIORITY_STYLE } from "@/components/common/badges";
import { errorMessage } from "@/components/common/states";
import { Button } from "@/components/ui/core";
import { Switch } from "@/components/ui/overlays";
import { useCounterfactual } from "@/hooks/queries";
import { RULE_LABEL } from "@/lib/domain";
import { formatPoints, formatScore, humanize } from "@/lib/formatters";
import { cn } from "@/lib/utils";
import type { AppliedRule, Factor, FactorName, PriorityLevel } from "@/types/api";
import { AnimatedScore } from "./priority-panel";

export interface Calculation { score: number; raw_score: number; level: PriorityLevel; factors: Record<FactorName, Factor>; rules: AppliedRule[] }
const segment = (index: number) => `var(--seg-${Math.min(index + 1, 6)})`;
export const earning = (factors: Record<FactorName, Factor>) => (Object.keys(factors) as FactorName[]).filter((n) => factors[n].points > 0).sort((a, b) => factors[b].points - factors[a].points);

/**
 * The whole score on one 0 to 100 track: solid blocks are points earned by each factor, the hatched
 * block is what a rule added on top. When a rule caps the score, a line marks where it was cut.
 */
export function ScoreTrack({ calculation, order, selected, was }: { calculation: Calculation; order: FactorName[]; selected?: FactorName | null; was?: number }) {
  const { score, raw_score: raw, level, factors } = calculation, lift = Math.max(score - raw, 0), capped = raw - score > 0.5, style = PRIORITY_STYLE[level];
  const spring = { duration: 0.45, ease: "easeOut" } as const;
  return (
    <div role="img" aria-label={`Score ${formatScore(score)} of 100: ${order.filter((n) => factors[n].points > 0).map((n) => `${humanize(n)} ${formatPoints(factors[n].points)}`).join(", ") || "no factor points"}${lift > 0.5 ? `, plus ${formatPoints(lift)} from rules` : capped ? `, capped by a rule from ${formatScore(raw)}` : ""}`}>
      <div className="relative">
        <div className="flex h-7 gap-0.5 overflow-hidden rounded-md bg-surface-2 dark:bg-background">
          {order.map((n, i) => <motion.span key={n} initial={false} animate={{ width: `${factors[n].points}%`, opacity: selected && selected !== n ? 0.35 : 1 }} transition={spring} style={{ background: segment(i) }} className="block h-full shrink-0 first:rounded-l-md" />)}
          <motion.span initial={false} animate={{ width: `${lift}%`, opacity: selected ? 0.35 : 1 }} transition={spring} style={{ color: style.color }} className="hatch block h-full shrink-0" />
        </div>
        <motion.span initial={false} animate={{ left: `${Math.min(score, 100)}%` }} transition={spring} className="absolute -top-1 -bottom-1 w-0.5 -translate-x-1/2 rounded-full" style={{ background: style.color }} />
        {was !== undefined && Math.abs(was - score) > 0.5 && <span className="absolute -top-1 -bottom-1 w-0 -translate-x-1/2 border-l-2 border-dashed border-muted" style={{ left: `${was}%` }} />}
      </div>
      <div className="tnum relative mt-1.5 h-4 text-[11px] text-muted">{[0, 25, 50, 75, 100].map((t) => <span key={t} className={cn("absolute", t === 0 ? "" : t === 100 ? "right-0" : "-translate-x-1/2")} style={t > 0 && t < 100 ? { left: `${t}%` } : undefined}>{t}</span>)}</div>
    </div>
  );
}

function Evidence({ factor }: { factor: Factor }) {
  if (!factor.evidence.length) return <p className="text-xs text-muted">{factor.explanation}. The backend reported no quotation for this factor.</p>;
  return (
    <div className="space-y-1.5"><p className="text-xs text-muted">{factor.explanation}</p>
      {factor.evidence.filter((e, i, all) => all.findIndex((x) => (x.evidence ?? x.detail) === (e.evidence ?? e.detail)) === i).map((e, i) => (
        <p key={i} className="text-[13px]">{e.probabilities ? <span className="tnum text-xs">Model output: {Object.entries(e.probabilities).map(([k, v]) => `${k} ${Math.round(v * 100)}%`).join(", ")}</span> : <>“{e.evidence ?? e.detail ?? e.phrase}”</>}
          {(e.type === "conversation" || e.method === "semantic") && <span className="block text-xs text-muted">{e.type === "conversation" ? "From earlier in this conversation" : "Recognised by meaning"}{e.email_id && <>, <Link className="text-primary-ink hover:underline" to={`/inbox/${e.email_id}`}>open email {e.email_id}</Link></>}</span>}</p>))}
    </div>
  );
}

interface Props { factors: Record<FactorName, Factor>; order: FactorName[]; selected?: FactorName | null; onSelect?: (name: FactorName | null) => void; off?: FactorName[]; onToggle?: (name: FactorName) => void }
/** Factors that earned points, in the order of the track. The rest are named in one line instead of drawing empty bars. */
export function FactorRows({ factors, order, selected, onSelect, off = [], onToggle }: Props) {
  const none = (Object.keys(factors) as FactorName[]).filter((n) => !order.includes(n));
  return (
    <div>
      <ul className="-mx-2">
        {order.map((n, i) => {
          const f = factors[n], open = selected === n, excluded = off.includes(n);
          const line = (<>
            <span className={cn("size-2.5 rounded-[3px]", excluded && "opacity-25")} style={{ background: segment(i) }} aria-hidden />
            <span className={cn("min-w-0 truncate text-left font-medium", excluded && "text-muted line-through")}>{humanize(n)}</span>
            <span role="meter" aria-label={`${humanize(n)}: ${formatPoints(f.points)} of ${f.max_points} points`} aria-valuemin={0} aria-valuemax={f.max_points} aria-valuenow={f.points} className={cn("tnum text-right", excluded && "text-muted line-through")}><span className="font-semibold">{formatPoints(f.points)}</span><span className="text-muted"> / {f.max_points}</span></span></>);
          return (
            <li key={n} className={cn("rounded-lg transition-colors", open && "bg-surface-2")}>
              <div className="flex items-center gap-3 pr-2">
                {onSelect ? <button type="button" aria-expanded={open} onClick={() => onSelect(open ? null : n)} className="grid h-8.5 min-w-0 flex-1 grid-cols-[auto_1fr_auto] items-center gap-2.5 rounded-lg px-2 text-[13px] hover:bg-surface-2">{line}</button>
                  : <div className="grid h-8 min-w-0 flex-1 grid-cols-[auto_1fr_auto] items-center gap-2.5 px-2 text-[13px]">{line}</div>}
                {onToggle && <Switch aria-label={`Include ${humanize(n)}`} checked={!excluded} onCheckedChange={() => onToggle(n)} className="scale-85" />}
              </div>
              {open && <div className="border-l-2 border-critical/60 pr-3 pb-2.5 pl-3 ml-[11px]"><Evidence factor={f} /></div>}
            </li>);
        })}
      </ul>
      {!!none.length && <p className="mt-1 text-xs text-muted">No points from {none.map((n) => humanize(n).toLowerCase()).join(", ").replace("ml urgency", "ML urgency")}.</p>}
    </div>
  );
}

/** Rules as a chain of score changes, which is how the backend applies them. */
export function RuleSteps({ rules }: { rules: AppliedRule[] }) {
  if (!rules.length) return null;
  return (
    <ol className="space-y-2 text-[13px]">{rules.map((r) => (
      <li key={r.rule} className="grid grid-cols-[4.5rem_1fr] gap-3">
        <span className="tnum font-medium">{r.changed_score ? <>{formatScore(r.from)} → {formatScore(r.to)}</> : <span className="font-normal text-muted">no change</span>}</span>
        <span className="min-w-0"><span className="font-medium">{RULE_LABEL[r.rule] ?? humanize(r.rule)}</span><span className="block text-xs text-muted">{r.reason ?? r.effect}{r.evidence && <> “{r.evidence}”</>}</span></span>
      </li>))}</ol>
  );
}

export function ScoreBuild({ id, original, off, setOff, selected, onSelect }: { id: number; original: Calculation; off: FactorName[]; setOff: (off: FactorName[]) => void; selected: FactorName | null; onSelect: (name: FactorName | null) => void }) {
  const result = useCounterfactual(id, off), what = off.length ? result.data?.counterfactual : undefined, order = earning(original.factors), shown = what ?? original;
  const skipped = off.length ? (result.data?.skipped_rules ?? []) : [];
  return (
    <div>
      <div className="flex items-baseline justify-between gap-3">
        <h2 className="text-sm font-semibold tracking-tight">Why this priority?</h2>
        <p className="tnum text-[13px] text-muted" aria-live="polite">{what ? <><s>{formatScore(original.score)}</s> <AnimatedScore value={what.score} className="font-semibold text-foreground" /> {PRIORITY_STYLE[what.level].label}</> : <>{formatScore(original.raw_score)} earned{Math.abs(original.score - original.raw_score) > 0.5 && <>, {formatScore(original.score)} after rules</>}</>}</p>
      </div>
      <div className="mt-3"><ScoreTrack calculation={shown} order={order} selected={selected} was={what ? original.score : undefined} /></div>
      <div className="mt-2">{order.length ? <FactorRows factors={original.factors} order={order} selected={selected} onSelect={onSelect} off={off} onToggle={(n) => setOff(off.includes(n) ? off.filter((x) => x !== n) : [...off, n])} /> : <p className="text-[13px] text-muted">No factor earned points.</p>}</div>
      {off.length > 0 ? (
        <div className="mt-3 rounded-lg bg-primary-subtle px-3 py-2.5 text-[13px]" role="status">
          <div className="flex items-start gap-2"><FlaskConical className="mt-0.5 size-4 shrink-0 text-primary-ink" aria-hidden />
            <p className="flex-1">{result.isError ? errorMessage(result.error) : what ? <>Without {off.map((n) => humanize(n).toLowerCase()).join(" and ")}, {what.level === original.level ? "the level stays the same" : `the level changes from ${PRIORITY_STYLE[original.level].label} to ${PRIORITY_STYLE[what.level].label}`}.{skipped.length > 0 && ` Rules that no longer apply: ${skipped.map((r) => RULE_LABEL[r] ?? humanize(r)).join(", ")}.`}</> : "Asking the backend to recalculate"}
              <span className="mt-0.5 flex items-center justify-between gap-2 text-xs text-muted">What if only. The saved prediction does not change.<Button size="sm" variant="ghost" className="-mr-2 h-7" onClick={() => setOff([])}><RotateCcw />Restore</Button></span></p></div>
        </div>
      ) : order.length > 0 && <p className="mt-1 text-xs text-muted">Select a factor to see its evidence, or switch it off to see how much it matters.</p>}
      {!!shown.rules.length && <div className="mt-3 border-t pt-3"><h3 className="mb-2 text-xs font-medium text-muted">Then these rules applied</h3><RuleSteps rules={shown.rules} /></div>}
    </div>
  );
}
