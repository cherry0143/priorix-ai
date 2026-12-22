import { animate, motion, useReducedMotion } from "motion/react";
import { useEffect, useRef } from "react";
import { useNavigate } from "react-router";
import { PRIORITY_STYLE } from "@/components/common/badges";
import { Tooltip } from "@/components/ui/overlays";
import { useDatePreferences } from "@/hooks/use-preferences";
import { formatHours, formatPoints, plural } from "@/lib/formatters";
import { cn } from "@/lib/utils";
import type { SimulationResult } from "@/types/api";

const TRAVEL = 1.1; // seconds: the clock and the cases move together

/** Runs through the hours between two instants instead of jumping. */
export function RollingClock({ from, to }: { from: string | undefined; to: string }) {
  const { timeZone, hour12 } = useDatePreferences(), day = useRef<HTMLSpanElement>(null), clock = useRef<HTMLSpanElement>(null), reduced = useReducedMotion();
  const write = (ms: number) => ({
    day: new Intl.DateTimeFormat("en-IN", { weekday: "short", day: "numeric", month: "short", year: "numeric", timeZone }).format(ms), clock: new Intl.DateTimeFormat("en-IN", { hour: "2-digit", minute: "2-digit", hour12, timeZone }).format(ms),
  });
  const final = write(Date.parse(to));
  useEffect(() => {
    if (!from || reduced) return;
    const show = (ms: number) => { const text = write(ms); if (day.current) day.current.textContent = text.day; if (clock.current) clock.current.textContent = text.clock; };
    const run = animate(Date.parse(from), Date.parse(to), { duration: TRAVEL, ease: "easeInOut", onUpdate: show });
    return () => { run.stop(); show(Date.parse(to)); };
  }, [from, to, reduced]); // eslint-disable-line react-hooks/exhaustive-deps -- display preferences must not replay the animation
  return <p className="tnum"><span ref={clock} className="block text-5xl leading-none font-semibold tracking-tight">{final.clock}</span><span ref={day} className="mt-2 block text-sm text-muted">{final.day}</span></p>;
}

const HEIGHT = 232;
const y = (score: number) => HEIGHT * (1 - Math.min(score, 100) / 100);
/**
 * Every case whose score changed, moving from its old score to its new one. Positions come only from
 * the before and after values in the backend's change records. `origin` holds the score each email
 * had when it first moved in this simulation, so trails grow as time advances.
 */
export function CaseField({ result, origin }: { result: SimulationResult; origin: Map<number, number> }) {
  const navigate = useNavigate(), items = [...result.items].sort((a, b) => a.after.score - b.after.score), moved = items.filter((i) => i.before.level !== i.after.level);
  // Name the cases that reached a new level once per level, beside the first of them, clear of the dots.
  const callouts = (["CRITICAL", "HIGH", "MEDIUM", "LOW"] as const).flatMap((level) => {
    const group = moved.filter((m) => m.after.level === level), first = items.findIndex((m) => m === group[0]);
    return group.length ? [{ level, left: ((first + 0.5) / items.length) * 100, top: y(group.reduce((sum, m) => sum + m.after.score, 0) / group.length), names: group.slice(-3).reverse().map((m) => m.subject || "(no subject)"), more: group.length - 3 }] : [];
  });
  return (
    <figure role="img" aria-label={`${plural(items.length, "case")} moved on a scale of 0 to 100. ${moved.length ? moved.map((i) => `${i.subject} went from ${PRIORITY_STYLE[i.before.level].label} to ${PRIORITY_STYLE[i.after.level].label}`).join(". ") : "None reached another level"}. The table below lists every change.`} className="relative ml-7" style={{ height: HEIGHT }}>
      {[0, 25, 50, 75, 100].map((t) => <div key={t} className="tnum absolute inset-x-0 border-t border-border" style={{ top: y(t) }}><span className="absolute -top-2 -left-7 w-5 text-right text-[11px] text-muted">{t}</span></div>)}
      {items.map((item, index) => {
        const from = y(item.before.score), to = y(item.after.score), crossed = item.before.level !== item.after.level, color = PRIORITY_STYLE[item.after.level].color, start = y(origin.get(item.email_id) ?? item.before.score), delay = 0.15 + (index / items.length) * 0.25, size = crossed ? 14 : 9;
        return (
          <div key={`${result.current_time}-${item.email_id}`} className="absolute top-0 bottom-0" style={{ left: `${((index + 0.5) / items.length) * 100}%` }}>
            <span className="absolute size-1.5 -translate-1/2 rounded-full border border-muted/70" style={{ top: start }} />
            <span className="absolute w-0.5 -translate-x-1/2 rounded-full opacity-35" style={{ top: Math.min(start, from), height: Math.abs(start - from), background: color }} />
            <motion.span className={cn("absolute w-0.5 -translate-x-1/2 rounded-full", crossed ? "opacity-70" : "opacity-35")} style={{ top: Math.min(from, to), height: Math.abs(from - to), background: color, originY: from > to ? 1 : 0 }} initial={{ scaleY: 0 }} animate={{ scaleY: 1 }} transition={{ duration: TRAVEL, delay, ease: "easeInOut" }} />
            <Tooltip content={<><span className="block font-semibold">{item.subject || "(no subject)"}</span><span className="tnum block">{formatPoints(item.before.score)} to {formatPoints(item.after.score)}, {PRIORITY_STYLE[item.after.level].label}</span></>}>
              <motion.span onClick={() => void navigate(`/inbox/${item.email_id}`)} className="absolute top-0 cursor-pointer rounded-full" style={{ width: size, height: size, marginLeft: -size / 2, marginTop: -size / 2, background: color, boxShadow: crossed ? `0 0 0 4px color-mix(in srgb, ${color} 30%, transparent)` : "0 0 0 2px var(--surface)" }}
                initial={{ y: from }} animate={{ y: to }} transition={{ duration: TRAVEL, delay, ease: "easeInOut" }} />
            </Tooltip>
          </div>);
      })}
      {callouts.map((c) => (
        <motion.div key={`${result.current_time}-${c.level}`} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: TRAVEL + 0.35, duration: 0.3 }} className="pointer-events-none absolute w-52 text-right text-xs leading-4.5" style={{ right: `calc(${100 - c.left}% + 18px)`, top: c.top, translate: "0 -50%" }}>
          <span className="block font-semibold" style={{ color: PRIORITY_STYLE[c.level].color }}>Now {PRIORITY_STYLE[c.level].label.toLowerCase()}</span>{c.names.map((name) => <span key={name} className="block truncate">{name}</span>)}{c.more > 0 && <span className="block text-muted">and {c.more} more</span>}
        </motion.div>))}
    </figure>
  );
}

/** The path so far. Each block is one step, as wide as the time it covered. */
export function StepRail({ history, selected, onSelect }: { history: SimulationResult[]; selected: number; onSelect: (index: number) => void }) {
  const hours = history.map((h) => (Date.parse(h.current_time) - Date.parse(h.previous_time)) / 3_600_000);
  return (
    <ol aria-label="Steps taken" className="thin-scroll flex gap-1 overflow-x-auto">{history.map((h, i) => (
      <motion.li key={h.current_time} initial={{ opacity: 0, x: -8 }} animate={{ opacity: 1, x: 0 }} transition={{ duration: 0.25 }} style={{ flexGrow: Math.max(hours[i]!, 6), flexBasis: 0 }} className="min-w-28">
        <button type="button" aria-pressed={i === selected} onClick={() => onSelect(i)} className={cn("w-full border-t-2 px-1 pt-2 text-left text-xs transition-colors", i === selected ? "border-primary" : "border-border-strong text-muted hover:border-muted hover:text-foreground")}>
          <span className="block font-semibold">+{formatHours(hours[i])}</span><span className="tnum block text-muted">{plural(h.changed, "change")}{h.level_changes ? `, ${h.level_changes} changed level` : ""}</span></button>
      </motion.li>))}</ol>
  );
}
