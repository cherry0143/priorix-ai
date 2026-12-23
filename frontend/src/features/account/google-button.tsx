import { Zap } from "lucide-react";
import { toast } from "sonner";
import { errorMessage } from "@/components/common/states";
import { Button } from "@/components/ui/core";
import { Dialog } from "@/components/ui/overlays";
import { useGoogleSignIn } from "@/hooks/session";

const GoogleMark = () => (
  <svg viewBox="0 0 18 18" aria-hidden><path fill="#4285F4" d="M17.64 9.2c0-.64-.06-1.25-.16-1.84H9v3.48h4.84a4.14 4.14 0 0 1-1.8 2.72v2.26h2.92c1.7-1.57 2.68-3.88 2.68-6.62z" /><path fill="#34A853" d="M9 18c2.43 0 4.47-.8 5.96-2.18l-2.92-2.26c-.8.54-1.84.86-3.04.86-2.34 0-4.33-1.58-5.04-3.71H.96v2.33A9 9 0 0 0 9 18z" /><path fill="#FBBC05" d="M3.96 10.71a5.4 5.4 0 0 1 0-3.42V4.96H.96a9 9 0 0 0 0 8.08l3-2.33z" /><path fill="#EA4335" d="M9 3.58c1.32 0 2.5.45 3.44 1.35l2.58-2.58A9 9 0 0 0 .96 4.96l3 2.33C4.67 5.16 6.66 3.58 9 3.58z" /></svg>
);
/** `onUnavailable` is used where Google sign-in is not set up: the button then explains instead of leaving the page. */
export function GoogleButton({ link = false, className, disabled, onUnavailable }: { link?: boolean; className?: string; disabled?: boolean; onUnavailable?: () => void }) {
  const start = useGoogleSignIn();
  return <Button className={className} disabled={disabled} loading={start.isPending || start.isSuccess} onClick={() => onUnavailable ? onUnavailable() : start.mutate(link, { onError: (e) => toast.error(errorMessage(e)) })}>{!start.isPending && !start.isSuccess && <GoogleMark />}{link ? "Link Google" : "Continue with Google"}</Button>;
}
export const GoogleUnavailable = ({ open, onClose, onQuickLogin }: { open: boolean; onClose: () => void; onQuickLogin: () => void }) => (
  <Dialog open={open} onOpenChange={(o) => { if (!o) onClose(); }} title="Google sign-in is not available yet" footer={<><Button onClick={onClose}>Close</Button><Button variant="primary" onClick={onQuickLogin}><Zap />Quick login</Button></>}>
    <p className="text-sm">The Gmail API has not been set up for this website yet. Please use Quick login instead: it opens a guest account in one click.</p>
  </Dialog>
);
/** Codes the backend adds to the address when Google sends the browser back. */
const PROBLEMS: Record<string, string> = {
  link_first: "An account with this address already exists. Sign in with its password, then link Google under Account security.",
  signup_closed: "There is no account for that Google address, and sign-up is closed.", wrong_account: "Choose the Google account with the same address as this account.",
  no_permission: "Google did not confirm who you are. Try again and allow it.", expired: "That attempt expired. Try again.",
  client_setup: "Google did not accept the client ID or secret in backend/.env.", unreachable: "Google could not be reached. Check the internet connection.",
};
export const googleProblem = (code: string | null) => (code ? (PROBLEMS[code] ?? "Signing in with Google did not work. Try again.") : null);
