import { ArrowRight, Check, Eye, UserPen } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";
import { toast } from "sonner";
import { Badge, PRIORITY_STYLE, StatusBadge, StatusSelect } from "@/components/common/badges";
import { errorMessage, ErrorState, RowsSkeleton, Timestamp } from "@/components/common/states";
import { Button, Field, Input, Meter, Select, Textarea } from "@/components/ui/core";
import { Dialog } from "@/components/ui/overlays";
import { useCategories, useCreateFeedback, useFeedback, useSimilar, useUpdateWorkflow } from "@/hooks/queries";
import { useDatePreferences } from "@/hooks/use-preferences";
import { formatDateTime } from "@/lib/date-utils";
import { classificationScore, ENGINE_LABEL, PRIORITIES } from "@/lib/domain";
import { formatHours, formatPercent, humanize } from "@/lib/formatters";
import type { EmailReview, PriorityLevel, WorkflowState } from "@/types/api";

export function ClassificationContent({ review }: { review: EmailReview }) {
  const p = review.prediction, score = classificationScore(p), corrected = review.effective.category.source === "human_override";
  const sla = useCategories().data?.find((c) => c.name === review.effective.category.value)?.sla_hours;
  return (
    <div className="space-y-3 text-[13px]">
      <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-[15px]">
        <span className="font-semibold">{review.effective.category.value ?? "Unclassified"}</span>{corrected && <Badge className="bg-primary-subtle text-primary-ink"><UserPen />Corrected</Badge>}
        <ArrowRight className="size-3.5 text-muted" aria-label="routed to" /><span>{review.effective.department.value ?? "No department"}</span>
      </div>
      {corrected && <p className="text-xs text-muted">The model predicted {p.category ?? "no category"}.</p>}
      {score && <div><div className="flex justify-between gap-2"><span className="text-muted">{score.label}</span><span className="tnum font-medium">{score.value}</span></div><Meter value={score.fraction} label={`${score.label} ${score.value}`} className="mt-1" /><p className="mt-1 text-xs text-muted">{score.note}</p></div>}
      <dl className="grid grid-cols-[7.5rem_1fr] gap-x-3 gap-y-1"><dt className="text-muted">Method</dt><dd>{ENGINE_LABEL[p.category_engine]}</dd><dt className="text-muted">Category SLA</dt><dd>{formatHours(sla)}</dd>
        {!!p.category_details.alternatives.length && <><dt className="text-muted">Alternatives</dt><dd>{p.category_details.alternatives.map((a) => <span key={a.category} className="block">{a.category}{a.probability !== null && <span className="tnum text-muted"> {formatPercent(a.probability, 0)} probability</span>}</span>)}</dd></>}</dl>
      <p className="text-xs text-muted">{p.category_details.policy}</p>
      {!!p.category_details.model_evidence.length && <p className="text-xs text-muted">Words that supported it most: {p.category_details.model_evidence.slice(0, 5).map((t) => t.original_phrase ?? t.term).join(", ")}</p>}
    </div>
  );
}

export function ReviewFlags({ reasons }: { reasons: string[] }) {
  if (!reasons.length) return null;
  return <div className="rounded-lg bg-medium-bg px-3 py-2.5 text-[13px] text-medium-ink"><p className="flex items-center gap-2 font-medium"><Eye className="size-4" aria-hidden />A person should check this email</p><ul className="mt-1 list-disc space-y-0.5 pl-10">{reasons.map((r) => <li key={r}>{r}</li>)}</ul></div>;
}

export function WorkflowContent({ review, readOnly }: { review: EmailReview; readOnly?: boolean }) {
  const update = useUpdateWorkflow();
  if (!review.workflows.length) return <p className="text-[13px] text-muted">No task is recommended for this email.</p>;
  const change = (id: number, state: WorkflowState) => update.mutate({ id, body: { state, actor: "Dashboard user", note: "" } }, { onSuccess: () => toast.success(`Task moved to ${humanize(state).toLowerCase()}`), onError: (e) => toast.error(errorMessage(e)) });
  return (
    <div>
      <ul className="divide-y">{review.workflows.map((w, i) => (
        <li key={w.id ?? i} className="flex items-center justify-between gap-3 py-1.5 first:pt-0"><div className="min-w-0"><p className="text-[13px] font-medium">{w.recommended_action}</p><p className="text-xs text-muted">{w.department}{w.assignee ? `, ${w.assignee}` : ""}</p></div>
          {readOnly || w.id === null ? <StatusBadge state={w.state} /> : <StatusSelect state={w.state} label={w.recommended_action} disabled={update.isPending} onChange={(state) => change(w.id!, state)} />}</li>))}</ul>
      <p className="mt-1.5 text-xs text-muted">Recommendations only. Nothing is sent, refunded or reset by this app.</p>
    </div>
  );
}

export function RelatedEmails({ id }: { id: number }) {
  const { data, error, isPending, refetch } = useSimilar(id);
  if (isPending) return <RowsSkeleton rows={2} className="h-9" />;
  if (error) return <ErrorState error={error} title="Similar emails are unavailable" onRetry={() => void refetch()} className="py-6" />;
  if (!data.items.length) return <p className="text-[13px] text-muted">No earlier email reaches the similarity threshold of {data.minimum_cosine.toFixed(2)}.</p>;
  return (
    <ul className="-mx-2">{data.items.map((s) => {
      const thread = s.relationship === "SAME_CONVERSATION";
      return <li key={s.email_id}><Link to={`/inbox/${s.email_id}`} className="block rounded-lg px-2 py-1.5 hover:bg-surface-2"><span className="flex items-center justify-between gap-2 text-[13px]"><span className="truncate font-medium">{s.subject || "(no subject)"}</span><span className="tnum shrink-0 text-xs text-muted">cosine {s.score.toFixed(2)}</span></span>
        <span className="mt-0.5 flex items-center gap-2 text-xs text-muted"><Badge className={thread ? "bg-low-bg text-low-ink" : undefined}>{thread ? "Same conversation" : "Similar wording only"}</Badge><span className="truncate">{s.sender}</span><Timestamp value={s.received_at} className="ml-auto" /></span></Link></li>; })}</ul>
  );
}

export function HumanFeedbackDialog({ review, id, open, onOpenChange }: { review: EmailReview; id: number; open: boolean; onOpenChange: (open: boolean) => void }) {
  const categories = useCategories().data, create = useCreateFeedback();
  const [category, setCategory] = useState(""), [priority, setPriority] = useState(""), [comment, setComment] = useState(""), [reviewer, setReviewer] = useState("");
  const close = () => { onOpenChange(false); setCategory(""); setPriority(""); setComment(""); create.reset(); };
  const save = () => create.mutate({ email_id: id, corrected_category: category || null, corrected_priority: (priority || null) as PriorityLevel | null, comment: comment.trim(), reviewer: reviewer.trim() || "anonymous" },
    { onSuccess: () => { toast.success("Correction saved. The original prediction is kept."); close(); } });
  return (
    <Dialog open={open} onOpenChange={(o) => (o ? onOpenChange(o) : close())} title="Correct this prediction" description="Your correction is stored beside the original prediction. It does not retrain the models."
      footer={<><Button onClick={close}>Cancel</Button><Button variant="primary" disabled={!category && !priority} loading={create.isPending} onClick={save}>Save correction</Button></>}>
      <div className="space-y-4">
        <Field id="fb-category" label="Category" hint={`Predicted: ${review.prediction.category ?? "none"}`}><Select id="fb-category" className="block h-10" value={category} onChange={(e) => setCategory(e.target.value)}><option value="">Keep as predicted</option>{categories?.filter((c) => c.name !== review.prediction.category).map((c) => <option key={c.id}>{c.name}</option>)}</Select></Field>
        <Field id="fb-priority" label="Priority" hint={`Predicted: ${PRIORITY_STYLE[review.prediction.priority.level].label}`}><Select id="fb-priority" className="block h-10" value={priority} onChange={(e) => setPriority(e.target.value)}><option value="">Keep as predicted</option>{PRIORITIES.filter((p) => p !== review.prediction.priority.level).map((p) => <option key={p} value={p}>{PRIORITY_STYLE[p].label}</option>)}</Select></Field>
        <Field id="fb-comment" label="Reason (optional)"><Textarea id="fb-comment" rows={3} maxLength={2000} value={comment} onChange={(e) => setComment(e.target.value)} /></Field>
        <Field id="fb-reviewer" label="Your name (optional)" hint="The backend has no sign-in, so this is stored as typed."><Input id="fb-reviewer" maxLength={200} value={reviewer} onChange={(e) => setReviewer(e.target.value)} /></Field>
        {create.isError && <p role="alert" className="text-[13px] text-critical-ink">{errorMessage(create.error)}</p>}
      </div>
    </Dialog>
  );
}
export function FeedbackContent({ review, id, onCorrect }: { review: EmailReview; id: number; onCorrect: () => void }) {
  const history = useFeedback(id, review.feedback_count > 0).data, create = useCreateFeedback(), prefs = useDatePreferences();
  return (
    <div className="space-y-3 text-[13px]">
      <div className="flex flex-wrap gap-2"><Button size="sm" loading={create.isPending} onClick={() => create.mutate({ email_id: id, is_prediction_correct: true, comment: "", reviewer: "anonymous" }, { onSuccess: () => toast.success("Prediction confirmed"), onError: (e) => toast.error(errorMessage(e)) })}>{!create.isPending && <Check />}Confirm prediction</Button><Button size="sm" onClick={onCorrect}><UserPen />Correct prediction</Button></div>
      {history?.length ? <ul className="space-y-2">{[...history].reverse().map((f) => {
        const original = f.original as { category?: string; priority?: PriorityLevel };
        return <li key={f.id} className="border-l-2 border-primary/50 pl-3"><p>{f.is_prediction_correct ? "Confirmed as correct" : <>{f.corrected_category && <>Category: <s className="text-muted">{original.category ?? "none"}</s> {f.corrected_category}. </>}{f.corrected_priority && <>Priority: <s className="text-muted">{humanize(original.priority)}</s> {humanize(f.corrected_priority)}.</>}</>}</p>{f.comment && <p className="text-muted">“{f.comment}”</p>}<p className="text-xs text-muted">{f.reviewer}, {formatDateTime(f.created_at, prefs)}</p></li>; })}</ul>
        : <p className="text-xs text-muted">{review.feedback_count ? "Loading corrections" : "No human feedback yet."}</p>}
    </div>
  );
}

