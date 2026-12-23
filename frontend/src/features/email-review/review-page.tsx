import { DEMO } from "@/demo/config";
import { ArrowLeft, ChevronLeft, ChevronRight, MailX, UserPen } from "lucide-react";
import { useMemo, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router";
import { EmptyState, ErrorState, PageHeader } from "@/components/common/states";
import { Button, Card, Skeleton } from "@/components/ui/core";
import { Switch } from "@/components/ui/overlays";
import { useEmail, useEmailList } from "@/hooks/queries";
import { useDatePreferences } from "@/hooks/use-preferences";
import { factorQuotes, quoteMarks } from "@/lib/evidence";
import { humanize } from "@/lib/formatters";
import { ApiError } from "@/services/api-client";
import type { EmailReview, FactorName } from "@/types/api";
import { PAGE_SIZE, reviewLink, toListQuery, withParams } from "../inbox/inbox-params";
import { DecisionStrip } from "./decision-strip";
import { EmailReader, KIND_STYLE } from "./email-reader";
import { EntityDetails } from "./entity-panel";
import { ClassificationContent, FeedbackContent, HumanFeedbackDialog, RelatedEmails, ReviewFlags, WorkflowContent } from "./intelligence-panels";
import { ScoreBuild } from "./score-build";
import { ThreadContext } from "./thread-context";

/** Previous and next follow the inbox list this email was opened from, across page edges. */
function useNeighbours(id: number, context: string) {
  const { timeZone } = useDatePreferences();
  const params = new URLSearchParams(context), query = toListQuery(params, timeZone);
  const list = useEmailList(query).data, ids = list?.items.map((i) => i.id) ?? [], index = ids.indexOf(id);
  const needBefore = index === 0 && query.page > 1, needAfter = index === ids.length - 1 && index >= 0 && !!list && query.page < list.pages;
  const before = useEmailList({ ...query, page: query.page - 1 }, needBefore), after = useEmailList({ ...query, page: query.page + 1 }, needAfter);
  const at = (target: number | undefined, page = query.page) => (target === undefined ? null : reviewLink(target, withParams(params, { page: page > 1 ? String(page) : null })));
  return {
    previous: needBefore ? at(before.data?.items.at(-1)?.id, query.page - 1) : index > 0 ? at(ids[index - 1]) : null,
    next: needAfter ? at(after.data?.items[0]?.id, query.page + 1) : index >= 0 ? at(ids[index + 1]) : null,
    position: index >= 0 && list ? `${(query.page - 1) * PAGE_SIZE + index + 1} of ${list.total}` : null,
  };
}
const NavButton = ({ to, label, children }: { to: string | null; label: string; children: React.ReactNode }) => (to ? <Button asChild size="icon"><Link to={to} aria-label={label}>{children}</Link></Button> : <Button size="icon" disabled aria-label={label}>{children}</Button>);

const Section = ({ title, children }: { title: string; children: React.ReactNode }) => <div className="border-t px-5 py-4"><h2 className="mb-2.5 text-sm font-semibold tracking-tight">{title}</h2>{children}</div>;

function Review({ review, id, correct }: { review: EmailReview; id: number; correct: () => void }) {
  const [highlight, setHighlight] = useState(true), [factor, setFactor] = useState<FactorName | null>(null), [off, setOff] = useState<FactorName[]>([]);
  const p = review.prediction.priority;
  const quotes = useMemo(() => (factor ? factorQuotes(p.factors[factor].evidence, p.source_priority_model.model_evidence, factor) : []), [factor, p]);
  const focus = useMemo(() => quoteMarks(review.email.body, quotes, "focus", factor ?? ""), [review, quotes, factor]), subjectFocus = useMemo(() => quoteMarks(review.email.subject, quotes, "focus", factor ?? ""), [review, quotes, factor]);
  return (
    <div className="space-y-3">
      <DecisionStrip review={review} />
      <div className="grid items-start gap-3 lg:grid-cols-[minmax(0,58fr)_minmax(0,42fr)]">
        <div className="contents min-w-0 lg:block lg:space-y-3">
          <Card className="order-1">
            <div className="flex items-center justify-end gap-3 px-5 pt-3 sm:justify-between">
              <ul className="hidden flex-wrap gap-x-3 text-xs text-muted sm:flex" aria-label="Highlight colours">{highlight && (["person", "date", "money", "reference", "action"] as const).map((k) => <li key={k} className="flex items-center gap-1.5"><span className={`size-2.5 rounded-sm ${KIND_STYLE[k].mark} ring-1 ring-current/30`} aria-hidden />{KIND_STYLE[k].label}</li>)}</ul>
              <label htmlFor="highlight" className="flex cursor-pointer items-center gap-1.5 text-xs whitespace-nowrap text-muted">Highlight evidence<Switch id="highlight" checked={highlight} onCheckedChange={setHighlight} className="scale-85" /></label>
            </div>
            <div className="px-5 pt-3 pb-5"><EmailReader review={review} highlight={highlight} focus={focus} subjectFocus={subjectFocus} />
              {factor && quotes.length > 0 && !focus.length && !subjectFocus.length && <p className="mt-3 text-xs text-muted">The evidence for {humanize(factor).toLowerCase()} is not a direct quotation from this email.</p>}</div>
            <Section title="Extracted information"><EntityDetails review={review} /></Section>
          </Card>
          <Card className="order-4"><div className="-mt-px"><Section title="Conversation"><ThreadContext review={review} /></Section><Section title="Related emails"><RelatedEmails id={id} /></Section></div></Card>
        </div>
        <div className="contents min-w-0 lg:block lg:space-y-3">
          <Card className="order-2 px-5 py-4"><ScoreBuild id={id} original={{ ...p, rules: p.applied_rules }} off={off} setOff={setOff} selected={factor} onSelect={setFactor} /></Card>
          <Card className="order-3">
            <div className="-mt-px">
              {review.prediction.review_reasons.length > 0 && <div className="p-3"><ReviewFlags reasons={review.prediction.review_reasons} /></div>}
              {review.workflows.length > 1 && <Section title="Recommended workflow"><WorkflowContent review={review} /></Section>}
              <Section title="Classification"><ClassificationContent review={review} /></Section>
              {!DEMO && <Section title="Human feedback"><FeedbackContent review={review} id={id} onCorrect={correct} /></Section>}
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
}

const LoadingReview = () => (
  <div role="status" aria-label="Loading email" className="space-y-3">
    <Card className="flex items-center gap-8 px-5 py-4"><Skeleton className="size-19 rounded-full" />{[1, 2, 3].map((i) => <div key={i} className="flex-1 space-y-2"><Skeleton className="h-3 w-20" /><Skeleton className="h-4 w-4/5" /></div>)}</Card>
    <div className="grid gap-3 lg:grid-cols-[58fr_42fr]"><Card className="space-y-3 p-5"><Skeleton className="h-5 w-1/2" />{["w-full", "w-11/12", "w-4/5", "w-full", "w-2/3"].map((w, i) => <Skeleton key={i} className={`h-3.5 ${w}`} />)}</Card><Card className="space-y-4 p-5"><Skeleton className="h-7" />{[1, 2, 3, 4].map((i) => <Skeleton key={i} className="h-4" />)}</Card></div>
  </div>
);

export default function ReviewPage() {
  const id = Number(useParams().id), context = useSearchParams()[0].get("list") ?? "", valid = Number.isInteger(id) && id > 0, [correcting, setCorrecting] = useState(false);
  const { data, error, isPending, refetch } = useEmail(valid ? id : null), { previous, next, position } = useNeighbours(id, context);
  if (!valid || (error instanceof ApiError && error.status === 404)) return <><PageHeader title="Email review" /><Card><EmptyState icon={MailX} title="Email not found" action={<Button asChild><Link to="/inbox">Back to inbox</Link></Button>}>It may have been removed, or the address is wrong.</EmptyState></Card></>;
  return (
    <>
      <PageHeader title={data ? data.email.subject || "(no subject)" : "Loading email"} description={data?.duplicate.is_duplicate ? <Link to={`/inbox/${data.duplicate.duplicate_of}`} className="hover:underline">Duplicate of email {data.duplicate.duplicate_of}</Link> : undefined}
        leading={<Button asChild variant="ghost" size="sm" className="-ml-2"><Link to={`/inbox${context ? `?${context}` : ""}`}><ArrowLeft />Inbox</Link></Button>}
        actions={<>{position && <span className="tnum text-xs text-muted">{position}</span>}<NavButton to={previous} label="Previous email"><ChevronLeft /></NavButton><NavButton to={next} label="Next email"><ChevronRight /></NavButton>{!DEMO && <Button disabled={!data} onClick={() => setCorrecting(true)}><UserPen />Correct</Button>}</>} />
      {isPending ? <LoadingReview /> : error ? <Card><ErrorState error={error} onRetry={() => void refetch()} /></Card> : <><Review key={id} review={data} id={id} correct={() => setCorrecting(true)} /><HumanFeedbackDialog review={data} id={id} open={correcting} onOpenChange={setCorrecting} /></>}
    </>
  );
}
