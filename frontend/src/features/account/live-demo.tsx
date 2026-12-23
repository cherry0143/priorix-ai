import { Info } from "lucide-react";
import { useEffect, useState } from "react";
import { LogoMark } from "@/components/layout/logo";
import { Button } from "@/components/ui/core";
import { useSession } from "@/hooks/session";

/** Address of the saved demo that is published beside the live one, or undefined on your own computer. */
export const SAVED_DEMO = import.meta.env.VITE_SAVED_DEMO_URL as string | undefined;

/** The public server starts on demand, which takes a while after a quiet period. */
export function WakingUp() {
  const [slow, setSlow] = useState(false);
  useEffect(() => { const timer = setTimeout(() => setSlow(true), 2500); return () => clearTimeout(timer); }, []);
  return (
    <div role="status" aria-label="Loading page" className="flex min-h-[70vh] flex-col items-center justify-center gap-5 px-6 text-center">
      <LogoMark className="size-11" animated />
      {slow && <div className="max-w-sm"><p className="text-base font-semibold">Waking up the AI engine</p><p className="mt-1 text-[13px] text-muted">The first visit after a quiet period can take up to a minute. After that it is quick.</p>
        {SAVED_DEMO && <a href={SAVED_DEMO} className="mt-4 inline-block text-[13px] font-medium text-primary-ink underline-offset-4 hover:underline">Open the saved version instead</a>}</div>}
    </div>
  );
}
export function LiveDemoOffline({ onRetry }: { onRetry: () => void }) {
  return (
    <main className="flex min-h-dvh flex-col items-center justify-center gap-4 px-6 text-center"><LogoMark className="size-11" />
      <div className="max-w-sm"><h1 className="text-lg font-semibold">The live engine is not available right now</h1><p className="mt-1 text-[13px] text-muted">The saved version shows its real results for 300 fictional emails and always works.</p></div>
      <div className="flex gap-2"><Button onClick={onRetry}>Try again</Button><Button asChild variant="primary"><a href={SAVED_DEMO}>Open the saved version</a></Button></div></main>
  );
}
export function LiveDemoBanner() {
  if (!useSession().data?.demo) return null;
  return (
    <p role="note" className="flex flex-wrap items-center gap-x-2 gap-y-0.5 border-b bg-primary-subtle px-4 py-1.5 text-[13px] text-primary-ink md:px-6">
      <Info className="size-4 shrink-0" aria-hidden /><strong className="font-semibold">Shared guest account.</strong> <span>Everyone sees what you add, so do not enter real emails. It is reset every night.</span></p>
  );
}
