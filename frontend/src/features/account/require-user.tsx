import { Navigate, useLocation } from "react-router";
import { AppShell } from "@/components/layout/app-shell";
import { PageLoader } from "@/components/layout/logo";
import { useSession } from "@/hooks/session";

/** Shows the workspace to a signed-in user. The backend enforces access; this only picks the right screen. */
export function RequireUser() {
  const session = useSession(), location = useLocation();
  // After a failure, retries count as pending again; the pages must stay in place meanwhile.
  if (session.isPending && !session.errorUpdateCount) return <PageLoader />;
  if (session.data && !session.data.user) return <Navigate to={session.data.signup_open && !session.data.second_step ? "/signup" : "/login"} replace state={{ from: location.pathname + location.search }} />;
  // Without an answer the backend is unreachable, and the pages explain that themselves.
  return <AppShell key={session.data?.user?.id ?? "unknown"} />;
}
