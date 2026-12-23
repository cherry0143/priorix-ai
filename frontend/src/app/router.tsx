import { FileQuestion, RefreshCw } from "lucide-react";
import type { ComponentType } from "react";
import { createBrowserRouter, Link, type RouteObject } from "react-router";
import { EmptyState } from "@/components/common/states";
import type { RouteHandle } from "@/components/layout/app-shell";
import { PageLoader } from "@/components/layout/logo";
import { Button } from "@/components/ui/core";
import { RequireUser } from "@/features/account/require-user";

const RouteError = () => (
  <div role="alert"><EmptyState icon={RefreshCw} title="This page stopped working" action={<Button onClick={() => window.location.reload()}>Reload page</Button>}>Your data is safe on the backend. Reloading usually fixes it.</EmptyState></div>
);
const NotFound = () => <EmptyState icon={FileQuestion} title="Page not found" action={<Button asChild><Link to="/">Go to overview</Link></Button>}>The address may be mistyped or out of date.</EmptyState>;

const page = (path: string, handle: RouteHandle, load: () => Promise<{ default: ComponentType }>): RouteObject => ({
  path, handle, errorElement: <RouteError />, hydrateFallbackElement: <PageLoader />, lazy: async () => ({ Component: (await load()).default }),
});
const accountPage = (path: string): RouteObject => ({
  path, errorElement: <RouteError />, hydrateFallbackElement: <PageLoader />, lazy: async () => ({ Component: (await import("@/features/account/account-pages")).AccountPage }),
});
export const routes: RouteObject[] = [accountPage("/login"), accountPage("/signup"), {
  element: <RequireUser />, hydrateFallbackElement: <PageLoader />,
  children: [
    page("/", { title: "Overview" }, () => import("@/features/dashboard/dashboard-page")),
    page("/inbox", { title: "Smart Inbox" }, () => import("@/features/inbox/inbox-page")),
    page("/inbox/:id", { title: "Email review", parent: { title: "Smart Inbox", to: "/inbox" } }, () => import("@/features/email-review/review-page")),
    page("/conversations/:id?", { title: "Conversations" }, () => import("@/features/conversations/conversations-page")),
    page("/workflows", { title: "Workflows" }, () => import("@/features/workflows/workflows-page")),
    page("/analyze", { title: "Analyze Email" }, () => import("@/features/analyze/analyze-page")),
    page("/analytics", { title: "Model Analytics" }, () => import("@/features/analytics/analytics-page")),
    page("/simulator", { title: "Time Simulator" }, () => import("@/features/simulation/simulation-page")),
    page("/categories", { title: "Categories" }, () => import("@/features/categories/categories-page")),
    page("/account", { title: "Account security" }, () => import("@/features/account/security-page")),
    page("/settings", { title: "Settings" }, () => import("@/features/settings/settings-page")),
    { path: "*", handle: { title: "Not found" }, element: <NotFound /> },
  ],
}];
export const createRouter = () => createBrowserRouter(routes, { basename: import.meta.env.BASE_URL });
