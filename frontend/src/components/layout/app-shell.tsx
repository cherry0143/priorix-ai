import { DEMO } from "@/demo/config";
import { LiveDemoBanner } from "@/features/account/live-demo";
import { DemoBanner } from "@/demo/parts";
import { FastForward, Menu, RotateCcw, ScanText, Search } from "lucide-react";
import { Dialog as RDialog } from "radix-ui";
import { lazy, Suspense, useEffect, useMemo, useState } from "react";
import { Link, Outlet, ScrollRestoration, useLocation, useMatches } from "react-router";
import { toast } from "sonner";
import { useResetSimulation, useSimulationStatus } from "@/hooks/queries";
import { useGmailOnDemand, useGmailRefresh } from "@/hooks/gmail";
import { useApplyTheme, useDatePreferences, usePreferences } from "@/hooks/use-preferences";
import { formatDateTime } from "@/lib/date-utils";
import { formatHours } from "@/lib/formatters";
import { cn } from "@/lib/utils";
import { Button, Kbd } from "../ui/core";
import { errorMessage } from "../common/states";
import { PageLoader } from "./logo";
import { PageSlotsContext } from "./page-slots";
import { SidebarContent } from "./sidebar";

const CommandPalette = lazy(() => import("./command-palette").then((m) => ({ default: m.CommandPalette })));

export interface RouteHandle { title: string; parent?: { title: string; to: string } }

function SimulationBanner() {
  const status = useSimulationStatus().data, reset = useResetSimulation(), prefs = useDatePreferences();
  if (!status?.active) return null;
  return (
    <div role="status" className="flex flex-wrap items-center gap-x-4 gap-y-1 border-b border-medium/40 bg-medium-bg px-4 py-1.5 text-[13px] text-medium-ink md:px-6">
      <FastForward className="size-4" aria-hidden />
      <p><strong className="font-semibold">Simulated time is active.</strong> <span className="tnum">Now: {formatDateTime(status.current_time, prefs)} (+{formatHours(status.advanced_hours)})</span>. Stored emails and priorities are unchanged.</p>
      <Button size="sm" variant="ghost" className="ml-auto h-7 text-medium-ink hover:bg-medium/15 hover:text-medium-ink" loading={reset.isPending} onClick={() => reset.mutate(undefined, { onError: (e) => toast.error(errorMessage(e)), onSuccess: () => toast.success("Back to real time") })}><RotateCcw />Return to real time</Button>
    </div>
  );
}

/** The browser tab title follows the route; the visible title comes from each page. */
function DocumentTitle() {
  const handle = useMatches().map((m) => m.handle as RouteHandle | undefined).filter(Boolean).at(-1);
  useEffect(() => { document.title = handle ? `${handle.title} · PRIORIX AI` : "PRIORIX AI"; }, [handle]);
  return null;
}

export function AppShell() {
  useApplyTheme(); useGmailRefresh(); useGmailOnDemand();
  const [title, setTitle] = useState<HTMLElement | null>(null), [actions, setActions] = useState<HTMLElement | null>(null);
  const slots = useMemo(() => ({ title, actions }), [title, actions]);
  const collapsed = usePreferences((s) => s.sidebarCollapsed); const [palette, setPalette] = useState(false), [drawer, setDrawer] = useState(false);
  const { pathname } = useLocation();
  useEffect(() => {
    const listen = (e: KeyboardEvent) => { if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") { e.preventDefault(); setPalette((o) => !o); } };
    window.addEventListener("keydown", listen);
    return () => window.removeEventListener("keydown", listen);
  }, []);
  return (
    <div className="min-h-dvh">
      <a href="#main" className="sr-only z-60 rounded-lg bg-primary px-4 py-2 text-on-primary focus:not-sr-only focus:fixed focus:top-3 focus:left-3">Skip to content</a>
      <aside className={cn("fixed inset-y-0 left-0 z-30 hidden border-r bg-surface transition-[width] duration-200 lg:block", collapsed ? "w-16" : "w-58")}><SidebarContent collapsed={collapsed} /></aside>
      <RDialog.Root open={drawer} onOpenChange={setDrawer}>
        <RDialog.Portal>
          <RDialog.Overlay className="anim-overlay fixed inset-0 z-40 bg-black/40 lg:hidden" />
          <RDialog.Content aria-describedby={undefined} className="fixed inset-y-0 left-0 z-50 w-64 border-r bg-surface shadow-pop outline-none lg:hidden">
            <RDialog.Title className="sr-only">Navigation</RDialog.Title><SidebarContent collapsed={false} mobile onNavigate={() => setDrawer(false)} />
          </RDialog.Content>
        </RDialog.Portal>
      </RDialog.Root>
      <div className={cn("transition-[padding] duration-200", collapsed ? "lg:pl-16" : "lg:pl-58")}>
        <header className="sticky top-0 z-20 border-b bg-background/95 backdrop-blur-sm">
          <div className="flex h-14 items-center gap-2 px-4 md:px-6">
            <Button variant="ghost" size="icon" className="-ml-2 lg:hidden" aria-label="Open navigation" onClick={() => setDrawer(true)}><Menu /></Button>
            <div ref={setTitle} className="min-w-0 flex-1" />
            <div ref={setActions} className="hidden shrink-0 items-center gap-2 lg:flex" />
            <Button size="icon" variant="ghost" className="md:hidden" aria-label="Search" onClick={() => setPalette(true)}><Search /></Button>
            <Button className="hidden text-muted md:inline-flex" aria-label="Search emails and pages" onClick={() => setPalette(true)}><Search />Search<Kbd>{/Mac|iPhone/.test(navigator.userAgent) ? "⌘K" : "Ctrl K"}</Kbd></Button>
            {pathname !== "/analyze" && <Button asChild variant="primary"><Link to="/analyze" aria-label="Analyze Email"><ScanText /><span className="hidden sm:inline">Analyze Email</span></Link></Button>}
          </div>
          {DEMO && <DemoBanner />}
          <LiveDemoBanner />
          {pathname !== "/simulator" && <SimulationBanner />}
        </header>
        <main id="main" tabIndex={-1} className="mx-auto max-w-[1600px] px-4 py-4 outline-none md:px-6"><DocumentTitle /><PageSlotsContext value={slots}><Suspense fallback={<PageLoader />}><Outlet /></Suspense></PageSlotsContext></main>
      </div>
      {palette && <Suspense fallback={null}><CommandPalette open onOpenChange={setPalette} /></Suspense>}
      <ScrollRestoration getKey={(location) => location.pathname + location.search} />
    </div>
  );
}
