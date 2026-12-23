import { zodResolver } from "@hookform/resolvers/zod";
import { ArrowRight, RotateCcw, ScanText } from "lucide-react";
import { motion } from "motion/react";
import { useEffect, useRef, useState } from "react";
import { useForm, useWatch } from "react-hook-form";
import { Link, useLocation } from "react-router";
import { PRIORITY_STYLE } from "@/components/common/badges";
import { ErrorState, PageHeader } from "@/components/common/states";
import { Button, Card, describe, Input, Skeleton, Textarea } from "@/components/ui/core";
import { Switch } from "@/components/ui/overlays";
import { useAnalyze } from "@/hooks/queries";
import { useDatePreferences } from "@/hooks/use-preferences";
import { isoToWallTime, wallTimeToIso } from "@/lib/date-utils";
import { formatNumber } from "@/lib/formatters";
import { analyzeSchema, type AnalyzeForm } from "@/lib/validation";
import { ApiError } from "@/services/api-client";
import type { AnalyzeResponse } from "@/types/api";
import { mainReason } from "../email-review/decision-strip";
import { EmailReader } from "../email-review/email-reader";
import { EntityDetails } from "../email-review/entity-panel";
import { ClassificationContent, ReviewFlags, WorkflowContent } from "../email-review/intelligence-panels";
import { PriorityGauge } from "../email-review/priority-panel";
import { earning, FactorRows, RuleSteps, ScoreTrack } from "../email-review/score-build";
import { ThreadContext } from "../email-review/thread-context";
import { DEMO, presentTime } from "@/demo/config";
import { EXAMPLES } from "./examples";

const API_FIELDS: Record<string, keyof AnalyzeForm> = { sender: "sender", recipients: "recipients", subject: "subject", body: "body", received_at: "receivedAt", in_reply_to: "inReplyTo" };
export interface FollowUpState { sender: string; recipients: string; subject: string; inReplyTo: string }

const Block = ({ title, children }: { title: string; children: React.ReactNode }) => <section><h3 className="mb-2 text-sm font-semibold tracking-tight">{title}</h3>{children}</section>;
function Results({ data, onAgain }: { data: AnalyzeResponse; onAgain: () => void }) {
  const p = data.prediction.priority, calculation = { ...p, rules: p.applied_rules }, order = earning(p.factors), reason = mainReason(data);
  const sections = [
    <div key="score" className="flex items-center gap-4"><PriorityGauge score={p.score} level={p.level} size={84} />
      <div className="min-w-0 text-[13px]"><p className="text-lg leading-6 font-semibold tracking-tight">{PRIORITY_STYLE[p.level].label}<span className="text-[13px] font-medium">{p.hidden_critical ? " without any urgent wording" : p.fake_urgency ? " despite urgent wording" : ""}</span></p><p>{reason.text}</p>{reason.quote && <p className="line-clamp-2 text-xs text-muted">“{reason.quote}”</p>}
        <p className="mt-0.5 text-xs text-muted">{data.already_existed ? "This email was already stored, so its saved analysis is shown." : data.processing_ms !== undefined ? `Analyzed by the backend in ${formatNumber(data.processing_ms)} ms.` : DEMO ? "Saved result from the real engine." : "Analyzed without saving."}</p></div></div>,
    <Block key="flow" title="Recommended workflow"><WorkflowContent review={data} readOnly /></Block>,
    <Block key="why" title="Why this priority?"><ScoreTrack calculation={calculation} order={order} /><div className="mt-2"><FactorRows factors={p.factors} order={order} /></div>{!!p.applied_rules.length && <div className="mt-3 border-t pt-3"><RuleSteps rules={p.applied_rules} /></div>}</Block>,
    data.prediction.review_reasons.length ? <ReviewFlags key="flags" reasons={data.prediction.review_reasons} /> : null,
    <Block key="class" title="Classification"><ClassificationContent review={data} /></Block>,
    <Block key="text" title="Evidence in the email"><EmailReader review={data} highlight showSubject={false} /><div className="mt-4 border-t pt-3"><EntityDetails review={data} /></div></Block>,
    data.stored ? <Block key="conv" title="Conversation"><ThreadContext review={data} /></Block> : null,
  ];
  return (
    <div aria-live="polite">
      <div className="divide-y">{sections.filter(Boolean).map((section, i) => <motion.div key={i} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.22, delay: i * 0.05 }} className="px-5 py-3.5">{section}</motion.div>)}</div>
      <div className="sticky bottom-0 flex flex-wrap justify-end gap-2 rounded-b-card border-t bg-surface px-5 py-2.5"><Button onClick={onAgain}><RotateCcw />Analyze another email</Button>{data.stored && data.id !== null && <Button asChild variant="primary"><Link to={`/inbox/${data.id}`}>Open full review<ArrowRight /></Link></Button>}</div>
    </div>
  );
}

function Examples({ onPick }: { onPick: (index: number) => void }) {
  return (
    <div className="p-5"><h2 className="text-sm font-semibold tracking-tight">Try an example</h2><p className="mt-0.5 text-[13px] text-muted">One click fills the form and shows the score. {DEMO ? "The answers were saved from the real engine." : "The answer always comes from the backend."}</p>
      <ul className="-mx-2 mt-3">{EXAMPLES.map((x, i) => <li key={x.label} className="border-b last:border-0"><button type="button" aria-label={x.label} onClick={() => onPick(i)} className="group flex w-full items-center gap-3 rounded-lg px-2 py-2.5 text-left hover:bg-surface-2"><span className="min-w-0 flex-1"><span className="block text-[13px] font-medium">{x.label}</span><span className="block truncate text-xs text-muted">{x.subject}</span></span><ArrowRight className="size-4 text-muted opacity-0 transition-opacity group-hover:opacity-100 group-focus-visible:opacity-100" aria-hidden /></button></li>)}</ul></div>
  );
}
const LoadingResults = () => <div role="status" aria-label="Analyzing this email" className="space-y-5 p-5"><div className="flex items-center gap-4"><Skeleton className="size-21 rounded-full" /><div className="flex-1 space-y-2"><Skeleton className="h-5 w-28" /><Skeleton className="h-3.5 w-3/4" /></div></div><Skeleton className="h-7" />{[1, 2, 3].map((i) => <Skeleton key={i} className="h-4" />)}<p className="text-center text-[13px] text-muted">Analyzing this email</p></div>;

/** One row of the composer: label on the left, field on the right, error underneath. */
function Line({ id, label, error, children }: { id: string; label: string; error?: string; children: React.ReactNode }) {
  return <div className="border-b focus-within:border-primary"><div className="flex items-center gap-3 px-5"><label htmlFor={id} className="w-20 shrink-0 text-[13px] text-muted">{label}</label>{children}</div>{error && <p id={`${id}-error`} role="alert" className="px-5 pb-2 pl-28 text-xs text-critical-ink">{error}</p>}</div>;
}

export default function AnalyzePage() {
  const { timeZone } = useDatePreferences(), analyze = useAnalyze(), followUp = useLocation().state as FollowUpState | null, results = useRef<HTMLDivElement>(null);
  const blank = (): AnalyzeForm => ({ sender: "", recipients: "", subject: "", body: "", receivedAt: isoToWallTime(presentTime(), timeZone), inReplyTo: "", persist: true });
  const [defaults] = useState(() => ({ ...blank(), ...(followUp ?? {}) }));
  const form = useForm<AnalyzeForm>({ resolver: zodResolver(analyzeSchema), defaultValues: defaults });
  const { register, handleSubmit, reset, setError, setFocus, setValue, control, formState: { errors } } = form;
  const persist = useWatch({ control, name: "persist" });
  useEffect(() => { if (followUp) setFocus("body"); }, [followUp, setFocus]);

  const submit = () => handleSubmit((v) => {
    if (analyze.isPending) return;
    analyze.mutate({ sender: v.sender, recipients: v.recipients.split(/[;,]/).map((r) => r.trim()).filter(Boolean), subject: v.subject, body: v.body, received_at: wallTimeToIso(v.receivedAt, timeZone), in_reply_to: v.inReplyTo || null, persist: v.persist }, {
      onSuccess: () => { if (!matchMedia("(min-width: 1024px)").matches) results.current?.scrollIntoView({ behavior: "smooth" }); },
      onError: (error) => { if (error instanceof ApiError) for (const [name, message] of Object.entries(error.fields)) { const target = API_FIELDS[name.split(".")[0] ?? ""]; if (target) setError(target, { message }); } },
    });
  })();
  const clear = () => { reset(blank()); analyze.reset(); setFocus("sender"); };
  const load = (index: number) => { const example = EXAMPLES[index]; if (!example) return; const { sender, recipients, subject, body } = example; reset({ ...blank(), sender, recipients, subject, body, persist: false }); submit(); };
  const plain = "h-10 rounded-none border-0 bg-transparent px-0 hover:border-0 focus:outline-none";
  return (
    <>
      <PageHeader title="Analyze Email" description={DEMO ? "Saved results for six example emails. Live scoring needs the full version." : "Run one email through the live engine."} />
      <div className="grid items-start gap-3 lg:grid-cols-2">
        <Card className="lg:sticky lg:top-18">
          <form noValidate onSubmit={(e) => { e.preventDefault(); void submit(); }}>
            <Line id="sender" label="Sender" error={errors.sender?.message}><Input {...describe("sender", errors.sender?.message)} type="email" autoComplete="off" placeholder="name@example.com" className={plain} {...register("sender")} /></Line>
            <Line id="recipients" label="Recipient" error={errors.recipients?.message}><Input {...describe("recipients", errors.recipients?.message)} autoComplete="off" placeholder="Optional" className={plain} {...register("recipients")} /></Line>
            <Line id="subject" label="Subject" error={errors.subject?.message}><Input {...describe("subject", errors.subject?.message)} autoComplete="off" className={`${plain} font-medium`} {...register("subject")} /></Line>
            <div className="px-5 pt-3"><label htmlFor="body" className="sr-only">Message</label><Textarea {...describe("body", errors.body?.message)} placeholder="Write or paste the email" className="h-[clamp(9rem,34vh,22rem)] resize-none rounded-none border-0 bg-transparent px-0 py-0 text-[15px] focus:outline-none" {...register("body")} />{errors.body && <p id="body-error" role="alert" className="pb-2 text-xs text-critical-ink">{errors.body.message}</p>}</div>
            <Line id="receivedAt" label="Received" error={errors.receivedAt?.message}><Input {...describe("receivedAt", errors.receivedAt?.message)} type="datetime-local" className={`${plain} w-52 flex-none text-[13px]`} {...register("receivedAt")} /><span className="hidden truncate text-xs text-muted sm:block" title={`“Tomorrow” in the email is counted from this time, in ${timeZone}`}>“Tomorrow” counts from here</span></Line>
            <Line id="inReplyTo" label="In reply to" error={errors.inReplyTo?.message}><Input {...describe("inReplyTo", errors.inReplyTo?.message)} autoComplete="off" placeholder="Message ID, optional" className={`${plain} font-mono text-xs`} {...register("inReplyTo")} /></Line>
            <div className="flex flex-wrap items-center gap-x-4 gap-y-2 px-5 py-3">{DEMO ? <span className="mr-auto" /> : <label htmlFor="persist" className="mr-auto flex cursor-pointer items-center gap-2 text-[13px]"><Switch id="persist" aria-label="Save to inbox" checked={persist} onCheckedChange={(v) => setValue("persist", v)} />Save to inbox</label>}<Button variant="ghost" onClick={clear} disabled={analyze.isPending}>Clear</Button><Button type="submit" variant="primary" loading={analyze.isPending}>{!analyze.isPending && <ScanText />}Analyze email</Button></div>
          </form>
        </Card>
        <Card className="scroll-mt-20" aria-label="Analysis results"><div ref={results} />
          {analyze.isPending ? <LoadingResults /> : analyze.isError ? <ErrorState error={analyze.error} title={analyze.error instanceof ApiError && analyze.error.status === 422 ? "Check the highlighted fields" : "The email was not analyzed"} onRetry={analyze.error instanceof ApiError && analyze.error.status === 422 ? undefined : () => void submit()} />
            : analyze.data ? <Results data={analyze.data} onAgain={clear} /> : <Examples onPick={load} />}
        </Card>
      </div>
    </>
  );
}
