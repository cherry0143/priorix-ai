import { DEMO } from "@/demo/config";
import { useSession } from "@/hooks/session";
import { AboutDemo } from "@/demo/parts";
import { Link } from "react-router";
import { CircleCheck, CircleX, ExternalLink, RefreshCw } from "lucide-react";
import type { ReactNode } from "react";
import { ErrorState, PageHeader, RowsSkeleton } from "@/components/common/states";
import { Button, Card, CardHeader, Select } from "@/components/ui/core";
import { Segmented, Switch } from "@/components/ui/overlays";
import { useNow, useReadiness } from "@/hooks/queries";
import { useDatePreferences, usePreferences, type Density, type Theme } from "@/hooks/use-preferences";
import { formatDateTime } from "@/lib/date-utils";
import { API_BASE_URL, API_DOCS_URL } from "@/services/api-client";
import type { Readiness } from "@/types/api";
import { GmailCard } from "../gmail/gmail-card";

const COMPONENTS: [keyof Readiness["components"], string, string][] = [["database", "Database", "Stores emails, predictions and tasks"], ["classification_model", "Classification model", "Predicts the category"], ["priority_model", "Priority model", "Supplies the ML part of the score"], ["nlp_model", "NLP model", "Finds names, organizations and places"], ["embedding_model", "Embedding model", "Similarity, custom categories and incident detection"]];
const ZONES = ["Asia/Kolkata", "UTC", "Asia/Dubai", "Asia/Singapore", "Europe/London", "Europe/Berlin", "America/New_York", "America/Los_Angeles"];
const Row = ({ label, note, children }: { label: string; note?: ReactNode; children: ReactNode }) => <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 border-t px-5 py-3"><div className="min-w-0"><p className="text-[13px] font-medium">{label}</p>{note && <p className="text-xs text-muted">{note}</p>}</div>{children}</div>;

export default function SettingsPage() {
  const shared = useSession().data?.demo;
  const p = usePreferences(), prefs = useDatePreferences(), ready = useReadiness(), now = useNow(), zone = Intl.DateTimeFormat().resolvedOptions().timeZone;
  return (
    <>
      <PageHeader title="Settings" description="Display choices are saved in this browser only." />
      <div className="grid items-start gap-3 lg:grid-cols-2">
        <div className="grid min-w-0 gap-3">{!DEMO && !shared && <><GmailCard />
        <Card><CardHeader title="Account" description="Password, Google sign-in, two-step verification and signed-in browsers." action={<Button asChild size="sm"><Link to="/account">Account security</Link></Button>} /></Card></>}
        <Card><CardHeader title="Display" />
          <Row label="Theme"><Segmented<Theme> label="Theme" value={p.theme} onChange={(theme) => p.set({ theme })} options={[{ value: "light", label: "Light" }, { value: "dark", label: "Dark" }, { value: "system", label: "System" }]} /></Row>
          <Row label="Timezone" note={<span className="tnum">Now {formatDateTime(now, prefs)}</span>}><Select aria-label="Timezone" className="h-9 w-52" value={p.timeZone} onChange={(e) => p.set({ timeZone: e.target.value })}>{[...new Set([...ZONES, zone, p.timeZone])].map((z) => <option key={z}>{z}</option>)}</Select></Row>
          <Row label="12-hour clock"><Switch aria-label="12-hour clock" checked={p.hour12} onCheckedChange={(hour12) => p.set({ hour12 })} /></Row>
          <Row label="Inbox density"><Segmented<Density> label="Inbox density" value={p.density} onChange={(density) => p.set({ density })} options={[{ value: "comfortable", label: "Comfortable" }, { value: "compact", label: "Compact" }]} /></Row>
        </Card></div>
        {DEMO ? <AboutDemo /> : <Card><CardHeader title="System health" description={<span className="font-mono">{API_BASE_URL}</span>} action={<Button size="sm" loading={ready.isFetching} onClick={() => void ready.refetch()}>{!ready.isFetching && <RefreshCw />}Check again</Button>} />
          {ready.isPending ? <RowsSkeleton rows={5} /> : ready.isError ? <div className="border-t"><ErrorState error={ready.error} onRetry={() => void ready.refetch()} /></div>
            : <>{ready.data.status !== "ready" && <p role="status" className="border-t bg-medium-bg px-5 py-2.5 text-[13px] text-medium-ink">{ready.data.status === "degraded" ? "The backend works, but some features are limited. See the components below." : "The database is not usable, so the backend cannot serve requests."}</p>}
              {COMPONENTS.map(([key, label, purpose]) => { const c = ready.data.components[key]; return <Row key={key} label={label} note={c.ready ? <>{purpose}{(c.version ?? c.model) && <span className="block font-mono break-all">{c.version ?? c.model}</span>}{c.trained_on_real_dataset === false && <span className="block text-medium-ink">Trained on a test fixture, not the real dataset</span>}</> : (c.error ?? purpose)}>
                <span className={`flex items-center gap-1.5 text-[13px] font-medium ${c.ready ? "text-low-ink" : "text-critical-ink"}`}>{c.ready ? <CircleCheck className="size-4" aria-hidden /> : <CircleX className="size-4" aria-hidden />}{c.ready ? "Ready" : "Unavailable"}</span></Row>; })}</>}
          <Row label="API documentation" note="Interactive reference served by the backend"><Button asChild size="sm"><a href={API_DOCS_URL} target="_blank" rel="noreferrer noopener">Open<ExternalLink /></a></Button></Row>
        </Card>}
      </div>
    </>
  );
}
