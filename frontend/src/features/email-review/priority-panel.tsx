import { animate, motion, useReducedMotion } from "motion/react";
import { useEffect, useRef } from "react";
import { PRIORITY_STYLE } from "@/components/common/badges";
import { formatScore } from "@/lib/formatters";
import { cn } from "@/lib/utils";
import type { PriorityLevel } from "@/types/api";

export function AnimatedScore({ value, className }: { value: number | null; className?: string }) {
  const node = useRef<HTMLSpanElement>(null), previous = useRef(value), reduced = useReducedMotion();
  useEffect(() => {
    const from = previous.current;
    previous.current = value;
    if (from === null || value === null || from === value || reduced) return;
    const run = animate(from, value, { duration: 0.45, ease: "easeOut", onUpdate: (v) => { if (node.current) node.current.textContent = formatScore(v); } });
    return () => { run.stop(); };
  }, [value, reduced]);
  return <span ref={node} className={className}>{formatScore(value)}</span>;
}

const RADIUS = 52, ARC = 0.75, LENGTH = 2 * Math.PI * RADIUS;
export function PriorityGauge({ score, level, size = 132 }: { score: number | null; level: PriorityLevel | null; size?: number }) {
  const style = PRIORITY_STYLE[level ?? "NONE"], text = score === null ? "Priority score not available" : `Priority score ${formatScore(score)} of 100, ${style.label}`;
  return (
    <div className="relative shrink-0" style={{ width: size, height: size }} role="img" aria-label={text}>
      <svg viewBox="0 0 120 120" className="size-full rotate-135" aria-hidden>
        <circle cx="60" cy="60" r={RADIUS} fill="none" strokeWidth="9" strokeLinecap="round" className="stroke-surface-2 dark:stroke-border" strokeDasharray={`${LENGTH * ARC} ${LENGTH}`} />
        {score !== null && <motion.circle cx="60" cy="60" r={RADIUS} fill="none" strokeWidth="9" strokeLinecap="round" stroke={style.color} initial={false} animate={{ strokeDasharray: `${(LENGTH * ARC * Math.min(score, 100)) / 100} ${LENGTH}` }} transition={{ duration: 0.45, ease: "easeOut" }} />}
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center" aria-hidden><AnimatedScore value={score} className={cn("leading-none font-semibold tracking-tight", size < 90 ? "text-2xl" : "text-4xl")} />{size >= 90 && <span className="mt-1 text-xs text-muted">of 100</span>}</div>
    </div>
  );
}

