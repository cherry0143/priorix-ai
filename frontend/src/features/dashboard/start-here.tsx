import { ArrowRight, X } from "lucide-react";
import { Link } from "react-router";
import { Button, Card } from "@/components/ui/core";
import { formatNumber } from "@/lib/formatters";
import type { Dashboard } from "@/types/api";

const STEPS = [
  { title: "See what is urgent", text: "Every email gets a score from 0 to 100. Higher means more urgent.", link: "See all emails by score", to: "/inbox?sort=priority" },
  { title: "Open one to see why", text: "Each point is explained with words from the email itself.", link: "See urgent emails", to: "/inbox?priority=CRITICAL&case=open&sort=priority" },
  { title: "Try your own email", text: "Write any message and watch it being scored.", link: "Score an email", to: "/analyze" },
];

/** One sentence that says how things stand and where to begin. */
export function Summary({ data }: { data: Dashboard }) {
  const open = data.critical_unresolved, first = data.top_priority_emails[0] as { id: number; subject: string } | undefined;
  return (
    <Card className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3 px-5 py-4">
      <div className="min-w-0"><h2 className="text-lg leading-6 font-semibold tracking-tight">{open ? `${formatNumber(open)} urgent ${open === 1 ? "email needs" : "emails need"} someone now` : "Nothing urgent is waiting"}</h2>
        <p className="mt-0.5 text-[13px] text-muted">PRIORIX read {formatNumber(data.total_emails)} emails and put the most important ones first.</p></div>
      {first && <Button asChild variant="primary"><Link to={`/inbox/${first.id}`}>Open the top email<ArrowRight /></Link></Button>}
    </Card>
  );
}

export function HowItWorks({ onClose }: { onClose: () => void }) {
  return (
    <Card aria-labelledby="how-it-works" role="region" className="px-5 py-4">
      <div className="flex items-center justify-between"><h2 id="how-it-works" className="text-sm font-semibold tracking-tight">New here? Start with these three steps</h2><Button variant="ghost" size="sm" aria-label="Hide the three steps" onClick={onClose}><X />Hide</Button></div>
      <ol className="mt-2 grid gap-x-6 gap-y-4 md:grid-cols-3">
        {STEPS.map((step, n) => <li key={step.title} className="flex gap-3 text-[13px]"><span aria-hidden className="flex size-6 shrink-0 items-center justify-center rounded-full bg-primary text-xs font-semibold text-on-primary">{n + 1}</span>
          <span><span className="block leading-6 font-medium">{step.title}</span><span className="block text-muted">{step.text}</span><Link to={step.to} className="mt-1 inline-block font-medium text-primary-ink underline-offset-4 hover:underline">{step.link}</Link></span></li>)}
      </ol>
    </Card>
  );
}
