import { useQueryClient } from "@tanstack/react-query";
import { CircleCheck, FileSpreadsheet, LoaderCircle, TriangleAlert, UploadCloud } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Button, Meter } from "@/components/ui/core";
import { Dialog } from "@/components/ui/overlays";
import { errorMessage } from "@/components/common/states";
import { refreshAfterImport, useUpload, useUploadJob } from "@/hooks/queries";
import { fileProblem, OPTIONAL_COLUMNS, previewCsv, REQUIRED_COLUMNS, type CsvPreview } from "@/lib/csv";
import { formatNumber, plural } from "@/lib/formatters";
import { cn } from "@/lib/utils";
import type { UploadResult } from "@/types/api";

function Result({ job }: { job: UploadResult }) {
  const counts = [["Processed", job.processed], ["Imported", job.created], ["Already present", job.skipped_existing], ["Failed", job.failed]] as const;
  const failed = job.status === "FAILED";
  return (
    <div className="space-y-4" role="status">
      <p className="flex items-center gap-2 text-sm font-medium">{failed ? <TriangleAlert className="size-4 text-critical-ink" /> : <CircleCheck className="size-4 text-low-ink" />}{failed ? "The import stopped before finishing" : `Import finished: ${plural(job.created, "new email")}`}</p>
      <dl className="grid grid-cols-2 gap-px overflow-hidden rounded-lg border bg-border sm:grid-cols-4">{counts.map(([label, value]) => <div key={label} className="bg-surface px-3 py-2.5"><dt className="text-xs text-muted">{label}</dt><dd className="text-lg font-semibold">{formatNumber(value)}</dd></div>)}</dl>
      {!!job.ignored_columns.length && <p className="text-[13px] text-muted">Columns not used: {job.ignored_columns.join(", ")}</p>}
      {!!job.errors.length && <div><h3 className="text-[13px] font-medium">Rows with problems</h3>
        <ul className="thin-scroll mt-1.5 max-h-40 divide-y overflow-y-auto rounded-lg border text-[13px]">{job.errors.map((e, i) => { const error = e as { row?: number; record?: number; field?: string | null; error?: string }; return <li key={i} className="px-3 py-1.5"><span className="tnum font-medium">Row {error.row ?? error.record ?? "?"}</span>{error.field ? `, ${error.field}` : ""}: {error.error}</li>; })}</ul></div>}
    </div>
  );
}

export function CsvUploadDialog({ open, onOpenChange }: { open: boolean; onOpenChange: (open: boolean) => void }) {
  const [file, setFile] = useState<File | null>(null), [preview, setPreview] = useState<CsvPreview | null>(null), [problem, setProblem] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false), [jobId, setJobId] = useState<string | null>(null);
  const input = useRef<HTMLInputElement>(null), client = useQueryClient();
  const upload = useUpload(), job = useUploadJob(jobId);
  const running = upload.isPending || (jobId !== null && (!job.data || job.data.status === "RUNNING") && !job.isError), finished = job.data && job.data.status !== "RUNNING";
  useEffect(() => { if (finished) void refreshAfterImport(client); }, [finished, client]);

  const clear = () => { setFile(null); setPreview(null); setProblem(null); setJobId(null); upload.reset(); if (input.current) input.current.value = ""; };
  const choose = async (next: File | undefined) => {
    if (!next) return;
    clear();
    const reason = fileProblem(next);
    if (reason) return setProblem(reason);
    const result = previewCsv(await next.text());
    if (result.missing.length) setProblem(`Missing required ${result.missing.length === 1 ? "column" : "columns"}: ${result.missing.join(", ")}`);
    else if (!result.rowCount) setProblem("The file has a header but no rows");
    setFile(next); setPreview(result);
  };
  const start = () => { if (file && !problem && !running) upload.mutate(file, { onSuccess: (created) => setJobId(created.id) }); };
  const close = (next: boolean) => { if (running) return; onOpenChange(next); if (!next) clear(); };

  return (
    <Dialog open={open} onOpenChange={close} title="Import emails from CSV" description="Emails are analyzed as they are imported. Emails already stored are skipped." className="max-w-2xl"
      footer={finished ? <><Button onClick={clear}>Import another file</Button><Button variant="primary" onClick={() => close(false)}>Done</Button></>
        : <>{file && <Button onClick={clear} disabled={running}>Clear</Button>}<Button variant="primary" onClick={start} disabled={!file || !!problem} loading={running}>{running ? "Importing" : preview && !problem ? `Import ${plural(preview.rowCount, "email")}` : "Import"}</Button></>}>
      {finished ? <Result job={job.data} /> : (
        <div className="space-y-4">
          <button type="button" disabled={running} onClick={() => input.current?.click()} onDragOver={(e) => { e.preventDefault(); setDragging(true); }} onDragLeave={() => setDragging(false)} onDrop={(e) => { e.preventDefault(); setDragging(false); void choose(e.dataTransfer.files[0]); }}
            className={cn("flex w-full flex-col items-center rounded-xl border border-dashed border-border-strong px-6 py-7 text-center transition-colors hover:border-primary hover:bg-primary-subtle/40 disabled:opacity-60", dragging && "border-primary bg-primary-subtle")}>
            {file ? <FileSpreadsheet className="size-6 text-primary-ink" aria-hidden /> : <UploadCloud className="size-6 text-muted" aria-hidden />}
            <span className="mt-2 text-sm font-medium">{file ? file.name : "Drop a CSV file here, or choose one"}</span>
            <span className="mt-0.5 text-xs text-muted">{file && preview ? `${plural(preview.rowCount, "row")}, ${plural(preview.columns.length, "column")}. Choose a different file` : "UTF-8, up to 10 MB and 5,000 rows"}</span>
          </button>
          <input ref={input} type="file" accept=".csv,text/csv" aria-label="CSV file" className="sr-only" tabIndex={-1} onChange={(e) => void choose(e.target.files?.[0])} />
          {(problem || upload.isError || job.isError) && <p role="alert" className="flex gap-2 rounded-lg bg-critical-bg px-3 py-2 text-[13px] text-critical-ink"><TriangleAlert className="mt-0.5 size-4 shrink-0" aria-hidden />{problem ?? errorMessage(upload.error ?? job.error)}</p>}
          {running && <div className="space-y-2" role="status"><p className="flex items-center gap-2 text-[13px]"><LoaderCircle className="size-4 animate-spin" aria-hidden />{job.data ? `${formatNumber(job.data.processed)} of ${formatNumber(job.data.total)} processed` : "Uploading"}</p>{job.data && <Meter value={job.data.processed / Math.max(job.data.total, 1)} label="Import progress" />}</div>}
          {preview && !running ? (
            <>
              <ul className="flex flex-wrap gap-1.5 text-xs" aria-label="Columns">
                {REQUIRED_COLUMNS.map((c) => <li key={c} className={cn("rounded-md px-2 py-0.5 font-mono", preview.missing.includes(c) ? "bg-critical-bg text-critical-ink" : "bg-low-bg text-low-ink")}>{c}{preview.missing.includes(c) ? " (missing)" : ""}</li>)}
                {OPTIONAL_COLUMNS.filter((c) => preview.columns.includes(c)).map((c) => <li key={c} className="rounded-md bg-none-bg px-2 py-0.5 font-mono text-none-ink">{c}</li>)}
                {preview.ignored.map((c) => <li key={c} className="rounded-md border border-dashed px-2 py-0.5 font-mono text-muted">{c} (ignored)</li>)}
              </ul>
              {!!preview.sample.length && <div className="thin-scroll overflow-x-auto rounded-lg border"><table className="w-full text-left text-xs"><caption className="border-b bg-surface-2 px-3 py-1.5 text-left font-medium">First {preview.sample.length} rows</caption>
                <thead><tr className="border-b text-muted">{REQUIRED_COLUMNS.map((c) => <th key={c} className="px-3 py-1.5 font-medium">{c}</th>)}</tr></thead>
                <tbody>{preview.sample.map((r, i) => <tr key={i} className="border-b last:border-0">{REQUIRED_COLUMNS.map((c) => <td key={c} className="max-w-44 truncate px-3 py-1.5">{r[c] ?? ""}</td>)}</tr>)}</tbody></table></div>}
            </>
          ) : !running && <p className="text-[13px] text-muted">Required columns: <span className="font-mono text-xs">{REQUIRED_COLUMNS.join(", ")}</span>. Times without a timezone are read as Asia/Kolkata.</p>}
        </div>
      )}
    </Dialog>
  );
}
