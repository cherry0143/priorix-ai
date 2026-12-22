import { useState } from "react";
import { Segmented, Tooltip } from "@/components/ui/overlays";
import { formatNumber, formatPercent } from "@/lib/formatters";
import type { ConfusionMatrixData } from "@/types/api";

export function ConfusionMatrix({ data }: { data: ConfusionMatrixData }) {
  const [mode, setMode] = useState<"count" | "share">("share");
  const totals = data.matrix.map((row) => row.reduce((a, b) => a + b, 0)), highest = Math.max(...data.matrix.flat(), 1);
  const short = (label: string) => label.replace(" and ", " & ").replace("Service Outages & Maintenance", "Outages & Maint.").replace("Returns & Exchanges", "Returns & Exch.");
  return (
    <div>
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3"><p className="text-xs text-muted">Rows are the actual label, columns the prediction. {mode === "share" ? "Each row adds up to 100%." : "Cells are numbers of emails."}</p>
        <Segmented label="Matrix values" value={mode} onChange={setMode} options={[{ value: "share", label: "Row %" }, { value: "count", label: "Counts" }]} /></div>
      <div className="thin-scroll overflow-x-auto">
        <table className="w-full border-separate border-spacing-0.5 text-xs">
          <caption className="sr-only">Confusion matrix for {formatNumber(data.samples)} test emails, {mode === "share" ? "as a percentage of each actual class" : "as counts"}</caption>
          <thead><tr><th className="sticky left-0 bg-surface pr-2 text-left align-bottom font-medium text-muted">Actual</th>{data.labels.map((l) => <th key={l} scope="col" className="h-24 min-w-9 align-bottom font-normal text-muted"><span className="inline-block max-h-24 rotate-180 overflow-hidden text-left leading-tight [writing-mode:vertical-rl]">{short(l)}</span></th>)}</tr></thead>
          <tbody>{data.matrix.map((row, i) => (
            <tr key={data.labels[i]}><th scope="row" className="sticky left-0 bg-surface pr-2 text-left font-medium whitespace-nowrap">{short(data.labels[i]!)}<span className="tnum ml-1.5 font-normal text-muted">{formatNumber(totals[i])}</span></th>
              {row.map((count, j) => {
                const share = totals[i] ? count / totals[i] : 0, strength = mode === "share" ? share : count / highest, text = mode === "share" ? formatPercent(share, 0) : formatNumber(count);
                return <Tooltip key={j} content={<>{formatNumber(count)} of {formatNumber(totals[i])} “{data.labels[i]}” emails ({formatPercent(share)}) were predicted as “{data.labels[j]}”{i === j ? ", which is correct" : ""}.</>}>
                  <td className={`tnum h-7.5 min-w-9 rounded text-center ${i === j ? "font-semibold ring-1 ring-primary/60 ring-inset" : ""} ${count ? "" : "text-muted"}`} style={{ background: `rgb(var(--heat) / ${(0.04 + strength * 0.64).toFixed(3)})` }}>{text}</td></Tooltip>;
              })}</tr>))}</tbody>
        </table>
      </div>
    </div>
  );
}
