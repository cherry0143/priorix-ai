import { CircleCheck, CircleHelp, CircleX, Info, type LucideIcon } from "lucide-react";
import { useState, type ReactNode } from "react";
import { errorMessage, ErrorState, PageHeader, RowsSkeleton } from "@/components/common/states";
import { Card, CardHeader, Meter, Skeleton } from "@/components/ui/core";
import { Segmented, Tooltip } from "@/components/ui/overlays";
import { useAnalytics, useConfusion, useMisclassifications } from "@/hooks/queries";
import { useDatePreferences } from "@/hooks/use-preferences";
import { formatDateTime } from "@/lib/date-utils";
import { formatNumber, formatPercent, humanize } from "@/lib/formatters";
import { cn } from "@/lib/utils";
import type { EvaluationTask } from "@/services/resources";
import type { Analytics, EvaluationReport, MetricSummary, ScenarioReport } from "@/types/api";
import { ConfusionMatrix } from "./confusion-matrix";

const Stat = ({ label, value, note, help }: { label: string; value: string; note?: string; help?: string }) => (
  <div className="bg-surface px-5 py-3"><dt className="flex items-center gap-1 text-xs text-muted">{label}{help && <Tooltip content={help}><button type="button" aria-label={`About ${label}`}><Info className="size-3" /></button></Tooltip>}</dt><dd className="mt-0.5 text-xl leading-7 font-semibold tracking-tight">{value}</dd>{note && <dd className="text-xs text-muted">{note}</dd>}</div>
);
const StatRow = ({ children }: { children: ReactNode }) => <dl className="grid grid-cols-2 gap-px bg-border md:grid-cols-3 xl:grid-cols-6 [&>*]:min-w-0">{children}</dl>;

const COMPARED = [["accuracy", "Accuracy"], ["macro_precision", "Precision"], ["macro_recall", "Recall"], ["macro_f1", "F1"]] as const;
/** Paired bars per metric. The difference is written out, because that is the question being asked. */
export function ModelComparison({ baseline, model, name, records }: { baseline: MetricSummary; model: MetricSummary; name: string; records: string }) {
  return (
    <figure>
      <div className="mb-3 flex flex-wrap gap-x-5 gap-y-1 text-xs text-muted"><span className="flex items-center gap-1.5"><span className="size-2.5 rounded-[3px] bg-primary" aria-hidden />{name}</span><span className="flex items-center gap-1.5"><span className="size-2.5 rounded-[3px] bg-none" aria-hidden />Keyword baseline</span></div>
      <table className="w-full text-[13px]"><caption className="sr-only">{name} compared with the keyword baseline</caption><thead className="sr-only"><tr><th>Metric</th><th>{name} and keyword baseline</th><th>Difference in points</th></tr></thead>
        <tbody>{COMPARED.map(([key, label]) => { const delta = (model[key] - baseline[key]) * 100; return (
          <tr key={key} className="align-middle"><th scope="row" className="w-20 py-2 pr-3 text-left font-medium">{label}</th>
            <td className="py-2">{([[model[key], "bg-primary", "font-semibold"], [baseline[key], "bg-none", "text-muted"]] as const).map(([value, tone, text], i) => <span key={i} className="flex h-4.5 items-center gap-2"><span className={cn("h-2.5 rounded-r-[3px] transition-[width] duration-400", tone)} style={{ width: `${value * 82}%` }} aria-hidden /><span className={cn("tnum text-xs", text)}>{formatPercent(value)}</span></span>)}</td>
            <td className={cn("tnum w-16 py-2 text-right font-medium", delta < 0 && "text-critical-ink")}>{delta >= 0 ? "+" : "−"}{Math.abs(delta).toFixed(1)}</td></tr>); })}</tbody></table>
      <figcaption className="mt-2 text-xs text-muted">Same records for both: {records}. Precision, recall and F1 are macro averages; differences are in percentage points.</figcaption>
    </figure>
  );
}

function PerClass({ report }: { report: EvaluationReport }) {
  return (
    <div className="overflow-x-auto"><table className="w-full text-left text-[13px]"><thead className="text-xs text-muted"><tr className="border-b [&>th]:px-2 [&>th]:pb-2 [&>th]:font-medium [&>th:first-child]:pl-5 [&>th:last-child]:pr-5"><th>Class</th><th className="w-1/4">F1-score</th><th className="text-right">Precision</th><th className="text-right">Recall</th><th className="text-right">Support</th></tr></thead>
      <tbody>{Object.entries(report.per_class).sort(([, a], [, b]) => b.f1 - a.f1).map(([name, m]) => <tr key={name} className="border-b last:border-0 [&>td]:px-2 [&>td]:py-2 [&>td:first-child]:pl-5 [&>td:last-child]:pr-5"><td className="first-letter:uppercase">{name}</td><td><span className="flex items-center gap-3"><Meter value={m.f1} label={`${name} F1 ${formatPercent(m.f1)}`} className="hidden min-w-10 flex-1 sm:block" /><span className="tnum w-11 text-right font-medium">{formatPercent(m.f1, 0)}</span></span></td><td className="tnum text-right">{formatPercent(m.precision, 0)}</td><td className="tnum text-right">{formatPercent(m.recall, 0)}</td><td className="tnum text-right text-muted">{formatNumber(m.support)}</td></tr>)}</tbody></table></div>
  );
}

type AuditState = "passed" | "failed" | "not_evaluated" | "unavailable";
const AUDIT: Record<AuditState, { label: string; icon: LucideIcon; tone: string }> = {
  passed: { label: "Passed", icon: CircleCheck, tone: "text-low-ink" }, failed: { label: "Failed", icon: CircleX, tone: "text-critical-ink" }, not_evaluated: { label: "Not evaluated", icon: CircleHelp, tone: "text-muted" }, unavailable: { label: "Unavailable", icon: CircleHelp, tone: "text-muted" },
};
const toAuditState = (status: string | undefined): AuditState => (status === "PASS" ? "passed" : status === "FAIL" ? "failed" : status ? "not_evaluated" : "unavailable");
/** Every recorded check with its own result. A check that could not be run is never shown as passed. */
export function DataLeakageAuditPanel({ audit }: { audit: Analytics["leakage_audit"] | undefined }) {
  const row = (label: string, status: string | undefined, note?: string | null, strong = false) => { const { icon: Icon, label: text, tone } = AUDIT[toAuditState(status)]; return (
    <li key={label} className="flex items-start justify-between gap-3 py-1.5"><span className={strong ? "font-medium" : ""}>{label}{note && <span className="block text-xs text-muted">{note}</span>}</span><span className={cn("flex shrink-0 items-center gap-1.5 font-medium", tone)}><Icon className="size-4" aria-hidden />{text}</span></li>); };
  return (
    <div className="px-5 pb-4 text-[13px]">
      <ul className="mb-1 border-b">{row("Overall audit result", audit?.status, null, true)}</ul><ul className="gap-x-10 md:columns-2 xl:columns-3 [&>li]:break-inside-avoid">{audit?.checks.map((c) => row(humanize(c.check).replace(/\bidf\b/, "IDF"), c.status, c.reason))}</ul>
      {audit && <dl className="mt-3 grid grid-cols-3 gap-px overflow-hidden rounded-lg border bg-border">{(["train", "validation", "test"] as const).map((k) => <div key={k} className="bg-surface px-3 py-2"><dt className="text-xs text-muted">{humanize(k)} records</dt><dd className="text-base font-semibold">{formatNumber(audit.split_counts[k])}</dd></div>)}</dl>}
      <p className="mt-2 text-xs text-muted">{audit ? `${audit.scope} Time-based checks: ${audit.temporal_checks}` : "The backend did not return audit details."}</p>
    </div>
  );
}

function ScenarioSection({ data }: { data: NonNullable<Analytics["priority"]["operational_levels_synthetic_scenarios"]> }) {
  const [set, setSet] = useState<"holdout" | "development">("holdout"), prefs = useDatePreferences();
  const report: ScenarioReport = data[set], hybrid = report.model_c_hybrid, urgency = hybrid.urgency, total = urgency.critical_recall.denominator;
  return (
    <Card className="overflow-clip">
      <CardHeader title="Hybrid priority engine" description={`Four operational levels on ${formatNumber(report.samples)} fictional emails. Evaluated ${formatDateTime(data.generated_at, prefs)}.`} action={<Segmented label="Scenario set" value={set} onChange={setSet} options={[{ value: "holdout", label: "Unseen" }, { value: "development", label: "Development" }]} />} />
      <StatRow>
        <Stat label="Priority accuracy" value={formatPercent(hybrid.accuracy)} note={`${formatPercent(report.model_a_keyword_baseline.accuracy)} keyword baseline`} />
        <Stat label="Macro F1" value={formatPercent(hybrid.macro_f1)} note={`${formatPercent(report.model_a_keyword_baseline.macro_f1)} keyword baseline`} />
        <Stat label="Critical recall" value={formatPercent(urgency.critical_recall.value)} note={`${total - urgency.missed_critical_count} of ${total} found`} help={urgency.critical_recall.definition} />
        <Stat label="Missed critical emails" value={formatNumber(urgency.missed_critical_count)} note={`${urgency.critical_predicted_as_not_urgent} rated low or medium`} />
        <Stat label="False urgency rate" value={formatPercent(urgency.false_urgency_rate.value)} note={`of ${urgency.false_urgency_rate.denominator} low-priority emails`} help={urgency.false_urgency_rate.definition} />
        <Stat label="Full pipeline speed" value={`${formatNumber(data.processing.ms_per_email, 1)} ms`} note={`per email, over ${data.processing.emails}`} help={data.processing.includes} />
      </StatRow>
      <div className="grid gap-6 px-5 py-4 lg:grid-cols-2">
        <ModelComparison baseline={report.model_a_keyword_baseline} model={hybrid} name="Hybrid engine" records={`${report.samples} ${set === "holdout" ? "unseen" : "development"} scenario emails`} />
        <div><h3 className="mb-2 text-[13px] font-semibold">Accuracy by scenario</h3><ul className="space-y-1.5 text-[13px]">{Object.entries(report.priority_accuracy_by_scenario).sort(([, a], [, b]) => b.accuracy - a.accuracy).map(([name, s]) => <li key={name} className="grid grid-cols-[8.5rem_1fr_5.5rem] items-center gap-3"><span className="truncate">{name === "deadline" ? "Deadline" : humanize(name)}</span><Meter value={s.accuracy} label={`${humanize(name)} ${formatPercent(s.accuracy)}`} /><span className="tnum text-right">{formatPercent(s.accuracy, 0)}<span className="text-muted"> of {s.support}</span></span></li>)}</ul></div>
      </div>
      <p className="border-t bg-medium-bg px-5 py-3 text-xs text-medium-ink">{set === "development" ? "The rules were adjusted on these emails, so this result is optimistic. Use the unseen set to judge the engine." : data.holdout_meaning} {data.caution}</p>
    </Card>
  );
}

export default function AnalyticsPage() {
  const [task, setTask] = useState<EvaluationTask>("category"), analytics = useAnalytics(), confusion = useConfusion(task), errors = useMisclassifications(task), prefs = useDatePreferences();
  const header = <PageHeader title="Model Analytics" description="Measured results from the backend's saved evaluation reports." />;
  if (analytics.isPending) return <>{header}<Card><RowsSkeleton rows={10} /></Card></>;
  if (analytics.isError) return <>{header}<Card><ErrorState error={analytics.error} title="Evaluation reports are not available" onRetry={() => void analytics.refetch()} /></Card></>;
  const d = analytics.data, report = task === "category" ? d.classification : d.priority.source_labels_public_test, compared = d.comparison[task], scenarios = d.priority.operational_levels_synthetic_scenarios;
  return (
    <>
      {header}
      <div className="space-y-3">
        <Card className="overflow-clip">
          <CardHeader title={task === "category" ? "Category classifier" : "Source-priority classifier"} description={<>Tested on {formatNumber(report.samples)} public support tickets kept apart from training. Model <span className="font-mono">{report.model_version}</span>, evaluated {formatDateTime(report.generated_at, prefs)}.</>} action={<Segmented label="Model" value={task} onChange={setTask} options={[{ value: "category", label: "Category" }, { value: "priority", label: "Source priority" }]} />} />
          <StatRow>
            <Stat label="Accuracy" value={formatPercent(report.accuracy)} note={`${formatPercent(report.accuracy_95pct_interval[0], 0)} to ${formatPercent(report.accuracy_95pct_interval[1], 0)} (95% interval)`} help={`Always choosing the largest class would score ${formatPercent(report.majority_class_accuracy)}.`} />
            <Stat label="Macro F1" value={formatPercent(report.macro_f1)} note={`${formatPercent(report.weighted_f1)} weighted`} /><Stat label="Macro precision" value={formatPercent(report.macro_precision)} /><Stat label="Macro recall" value={formatPercent(report.macro_recall)} />
            <Stat label="Routing accuracy" value={formatPercent(report.routing_accuracy?.value)} note={report.routing_accuracy ? "Correct department" : "Not measured for this model"} help={report.routing_accuracy?.definition} />
            <Stat label="Inference time" value={`${formatNumber(report.latency.single_email_ms_median, 2)} ms`} note="Median, classifier only" />
          </StatRow>
          <p className="border-t px-5 py-3 text-xs text-muted">Always choosing the largest class would score {formatPercent(report.majority_class_accuracy)}. {report.note}</p>
        </Card>
        <div className="grid items-start gap-3 xl:grid-cols-2">
          <Card><CardHeader title="Model comparison" description={task === "category" ? "Predicting one of ten categories" : "Predicting low, medium or high source labels"} /><div className="px-5 pb-4"><ModelComparison baseline={compared.model_a_keyword_baseline} model={compared.model_b_trained} name="Trained classifier" records={`${formatNumber(compared.model_b_trained.samples)} public test tickets`} /></div></Card>
          <Card><CardHeader title="Per-class performance" /><PerClass report={report} /></Card>
        </div>
        <div className="grid items-start gap-3 xl:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
          <Card><CardHeader title="Confusion matrix" /><div className="px-5 pb-5">{confusion.isPending ? <Skeleton className="h-80" /> : confusion.isError ? <ErrorState error={confusion.error} onRetry={() => void confusion.refetch()} /> : <ConfusionMatrix data={confusion.data} />}</div></Card>
          <Card><CardHeader title="Common misclassifications" description={errors.data ? `${formatNumber(errors.data.errors)} of ${formatNumber(errors.data.samples)} test tickets were wrong` : undefined} />
            {errors.isPending ? <RowsSkeleton rows={5} className="h-7" /> : errors.isError ? <p role="alert" className="px-5 pb-4 text-[13px] text-critical-ink">{errorMessage(errors.error)}</p> : <div className="overflow-x-auto"><table className="w-full text-left text-[13px]"><thead className="text-xs text-muted"><tr className="border-b [&>th]:px-3 [&>th]:pb-2 [&>th]:font-medium [&>th:first-child]:pl-5 [&>th:last-child]:pr-5"><th>Actual</th><th>Predicted as</th><th className="text-right">Errors</th><th className="text-right">Share of actual</th></tr></thead>
              <tbody>{errors.data.most_frequent.slice(0, 8).map((e) => <tr key={`${e.true}-${e.predicted}`} className="border-b last:border-0 [&>td]:px-3 [&>td]:py-2 [&>td:first-child]:pl-5 [&>td:last-child]:pr-5"><td>{e.true}</td><td>{e.predicted}</td><td className="tnum text-right font-medium">{e.count}</td><td className="tnum text-right text-muted">{formatPercent(e.share_of_true_class, 0)}</td></tr>)}</tbody></table></div>}</Card>
        </div>
        {scenarios && <ScenarioSection data={scenarios} />}
        <Card><CardHeader title="Data leakage audit" /><DataLeakageAuditPanel audit={d.leakage_audit} /></Card>
        <Card><CardHeader title="Where these numbers come from" /><dl className="grid gap-x-8 gap-y-3 px-5 pb-4 text-[13px] md:grid-cols-3">
              <div><dt className="font-medium">Public labelled data</dt><dd className="text-muted">Both classifiers. {d.classification.trained_on_real_dataset ? "Trained and tested on the public support-ticket dataset, whose tickets are themselves synthetic." : "Trained on a small test fixture, not the public dataset."}</dd></div>
              {scenarios && <div><dt className="font-medium">Synthetic scenarios with provisional labels</dt><dd className="text-muted">Hybrid engine. {scenarios.ground_truth_status}.</dd></div>}
              <div><dt className="font-medium">Human-reviewed labels</dt><dd className="text-muted">None yet, so no result here shows real-world accuracy.</dd></div></dl></Card>
      </div>
    </>
  );
}
