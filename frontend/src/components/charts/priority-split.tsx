import { Link } from "react-router";
import { PRIORITY_STYLE } from "@/components/common/badges";
import { formatNumber, formatPercent } from "@/lib/formatters";
import type { PrioritySlice } from "@/types/view-models";

export const ChartTip = ({ title, lines }: { title: string; lines: string[] }) => (
  <div className="rounded-lg border bg-surface px-3 py-2 text-xs shadow-pop"><p className="font-medium">{title}</p>{lines.map((l) => <p key={l} className="tnum mt-0.5 text-muted">{l}</p>)}</div>
);
/** One bar for the whole inbox. Lengths compare far better than donut angles, in a quarter of the space. */
export function PrioritySplit({ slices }: { slices: PrioritySlice[] }) {
  return (
    <div>
      <div className="flex h-3 gap-0.5 overflow-hidden rounded-full" aria-hidden>{slices.filter((s) => s.count).map((s) => <span key={s.level} style={{ width: `${s.share * 100}%`, background: PRIORITY_STYLE[s.level].color }} />)}</div>
      <ul className="-mx-2 mt-2">{slices.map((s) => { const { icon: Icon, label, color } = PRIORITY_STYLE[s.level]; return (
        <li key={s.level}><Link to={`/inbox?priority=${s.level}`} aria-label={`${label}: ${s.count} emails, ${formatPercent(s.share)}. Show in inbox`} className="grid h-7.5 grid-cols-[auto_1fr_auto_2.75rem] items-center gap-2 rounded-md px-2 text-[13px] hover:bg-surface-2">
          <span className="size-2.5 rounded-[3px]" style={{ background: color }} aria-hidden /><span className="flex items-center gap-1.5">{label}<Icon className="size-3 text-muted" aria-hidden /></span><span className="tnum font-medium">{formatNumber(s.count)}</span><span className="tnum text-right text-muted">{formatPercent(s.share, 0)}</span></Link></li>); })}</ul>
    </div>
  );
}
