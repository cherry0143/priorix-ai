import { ArrowRight, Info } from "lucide-react";
import { Card, CardHeader } from "@/components/ui/core";
import { DEMO_USER } from "./config";

export const REPOSITORY = "https://github.com/cherry0143/priorix-ai";
/** On every screen of the demo website, so nobody takes saved results for live scoring. */
export const DemoBanner = () => (
  <p role="note" className="flex flex-wrap items-center gap-x-2 gap-y-0.5 border-b bg-primary-subtle px-4 py-1.5 text-[13px] text-primary-ink md:px-6">
    <Info className="size-4 shrink-0" aria-hidden /><strong className="font-semibold">Saved demo.</strong> <span>Real results from PRIORIX for 300 fictional emails, as of 16 December 2026. New emails are not scored here.</span>
  </p>
);
export function AboutDemo() {
  const facts = [["Emails", "300 fictional emails, written for this project"], ["Scores and reasons", "Saved from the real engine, unchanged"], ["What-if and time simulator", "Saved answers for every combination offered here"],
    ["Tasks", "You can move them. Changes disappear when you reload the page"], ["Not included", "Scoring new emails, Gmail import, corrections, accounts"]] as const;
  return (
    <Card><CardHeader title="About this demo" description="This website has no server. Everything you see was saved from the full version." action={<a href={REPOSITORY} target="_blank" rel="noreferrer noopener" className="flex shrink-0 items-center gap-1 whitespace-nowrap text-[13px] font-medium text-primary-ink hover:underline">Source code<ArrowRight className="size-3.5" aria-hidden /></a>} />
      <dl>{facts.map(([name, text]) => <div key={name} className="border-t px-5 py-3 text-[13px]"><dt className="font-medium">{name}</dt><dd className="text-muted">{text}</dd></div>)}</dl></Card>
  );
}
/** The demo has no password: a field here would invite people to type a real one. */
export const DEMO_LOGIN = { email: DEMO_USER, password: "" };
