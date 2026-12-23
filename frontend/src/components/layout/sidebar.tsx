import { DEMO } from "@/demo/config";
import { ChartNoAxesColumn, FastForward, Inbox, LayoutDashboard, ListChecks, MessagesSquare, PanelLeftClose, PanelLeftOpen, ScanText, Settings, Tags, type LucideIcon } from "lucide-react";
import { NavLink } from "react-router";
import { useDashboard, useReadiness } from "@/hooks/queries";
import { usePreferences } from "@/hooks/use-preferences";
import { formatNumber } from "@/lib/formatters";
import { cn } from "@/lib/utils";
import { Button } from "../ui/core";
import { Tooltip } from "../ui/overlays";
import { Logo, LogoMark } from "./logo";
import { ThemeToggle } from "./theme-toggle";
import { UserMenu } from "./user-menu";

export interface NavItem { to: string; label: string; icon: LucideIcon; end?: boolean }
export const NAVIGATION: { heading?: string; items: NavItem[] }[] = [
  { items: [
    { to: "/", label: "Overview", icon: LayoutDashboard, end: true }, { to: "/inbox", label: "Smart Inbox", icon: Inbox },
    { to: "/conversations", label: "Conversations", icon: MessagesSquare }, { to: "/workflows", label: "Workflows", icon: ListChecks }] },
  { heading: "Intelligence", items: [
    { to: "/analyze", label: "Analyze Email", icon: ScanText }, { to: "/analytics", label: "Model Analytics", icon: ChartNoAxesColumn }, { to: "/simulator", label: "Time Simulator", icon: FastForward }] },
  { heading: "Configuration", items: [{ to: "/categories", label: "Categories", icon: Tags }, { to: "/settings", label: "Settings", icon: Settings }] },
];

export function BackendStatus({ collapsed }: { collapsed?: boolean }) {
  const { data, isError, isPending } = useReadiness();
  const state = DEMO ? { label: "Saved version", tone: "bg-primary" } : isPending ? { label: "Connecting", tone: "bg-none" } : isError ? { label: "Backend offline", tone: "bg-critical" }
    : data.status === "ready" ? { label: "Backend ready", tone: "bg-low" } : data.status === "degraded" ? { label: "Backend degraded", tone: "bg-medium" } : { label: "Backend not ready", tone: "bg-critical" };
  return (
    <Tooltip content={collapsed ? state.label : DEMO ? "About this version" : "Open system health"} side="right">
      <NavLink to="/settings" aria-label={DEMO ? "Saved version. About this version" : `${state.label}. Open system health`} className={cn("flex h-8 items-center gap-2 rounded-lg px-2.5 text-xs text-muted hover:bg-surface-2 hover:text-foreground", collapsed && "justify-center px-0")}>
        <span className={cn("size-2 rounded-full", state.tone)} aria-hidden />{!collapsed && <span role="status">{state.label}</span>}
      </NavLink>
    </Tooltip>
  );
}

export function SidebarContent({ collapsed, onNavigate, mobile }: { collapsed: boolean; onNavigate?: () => void; mobile?: boolean }) {
  const critical = useDashboard().data?.by_priority.find((p) => p.name === "CRITICAL")?.count;
  const set = usePreferences((s) => s.set);
  return (
    <div className="flex h-full flex-col">
      <div className={cn("flex h-14 shrink-0 items-center px-5", collapsed && "justify-center px-0")}>
        <NavLink to="/" onClick={onNavigate} aria-label="PRIORIX AI, go to overview">{collapsed ? <LogoMark /> : <Logo />}</NavLink>
      </div>
      <nav aria-label="Main" className="thin-scroll flex-1 overflow-y-auto px-3 pb-4">
        {NAVIGATION.map((group, index) => (
          <div key={group.heading ?? "main"} className={index ? "mt-4" : "mt-1"}>
            {group.heading && (collapsed ? <hr className="mx-2 mb-3" /> : <h2 className="mb-1 px-2.5 text-xs font-medium text-muted">{group.heading}</h2>)}
            <ul className="space-y-0.5">
              {group.items.map(({ to, label, icon: Icon, end }) => (
                <li key={to}>
                  <Tooltip content={collapsed ? label : null} side="right">
                    <NavLink to={to} end={end} onClick={onNavigate} aria-label={collapsed ? label : undefined}
                      className={({ isActive }) => cn("relative flex h-8.5 items-center gap-2.5 rounded-lg px-2.5 text-[13px] font-medium transition-colors", collapsed && "justify-center px-0",
                        isActive ? "bg-primary-subtle text-primary-ink" : "text-muted hover:bg-surface-2 hover:text-foreground")}>
                      <Icon className="size-4 shrink-0" aria-hidden />
                      {!collapsed && <span className="flex-1">{label}</span>}
                      {to === "/inbox" && !!critical && !collapsed && <span className="tnum rounded bg-critical-solid px-1.5 text-[11px] font-semibold text-white" title={`${critical} critical emails`}>{formatNumber(critical)}<span className="sr-only"> critical</span></span>}
                    </NavLink>
                  </Tooltip>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </nav>
      <div className={cn("shrink-0 space-y-1 border-t p-3", collapsed && "flex flex-col items-center")}>
        <UserMenu collapsed={collapsed} />
        <BackendStatus collapsed={collapsed} />
        <div className={cn("flex items-center justify-between", collapsed && "flex-col gap-1")}>
          <ThemeToggle />
          {!mobile && <Tooltip content={collapsed ? "Expand sidebar" : "Collapse sidebar"} side="right">
            <Button variant="ghost" size="icon" aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"} onClick={() => set({ sidebarCollapsed: !collapsed })}>{collapsed ? <PanelLeftOpen /> : <PanelLeftClose />}</Button>
          </Tooltip>}
        </div>
      </div>
    </div>
  );
}
