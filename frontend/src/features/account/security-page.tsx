import { KeyRound, Monitor, ShieldCheck, Smartphone } from "lucide-react";
import { useState, type ReactNode } from "react";
import { useSearchParams } from "react-router";
import { toast } from "sonner";
import { errorMessage, ErrorState, PageHeader, RowsSkeleton, Timestamp } from "@/components/common/states";
import { Button, Card, CardHeader, describe, Field, Input } from "@/components/ui/core";
import { Dialog } from "@/components/ui/overlays";
import { useChangePassword, useGoogleUnlink, useRevokeSessions, useSecurity, useSession, useTwoStepDisable } from "@/hooks/session";
import { ApiError } from "@/services/api-client";
import type { Security } from "@/types/api";
import { GoogleButton, googleProblem } from "./google-button";
import { ConfirmPassword, NewRecoveryCodes, TwoStepSetup } from "./two-step-dialogs";

const Row = ({ title, note, children }: { title: ReactNode; note: ReactNode; children?: ReactNode }) => <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 border-t px-5 py-3"><div className="min-w-0"><p className="text-[13px] font-medium">{title}</p><p className="text-xs text-muted">{note}</p></div>{children && <div className="flex flex-wrap gap-2">{children}</div>}</div>;
type Open = "password" | "setup" | "codes" | "off" | "unlink" | null;

function PasswordDialog({ security, onClose }: { security: Security; onClose: () => void }) {
  const change = useChangePassword(), [current, setCurrent] = useState(""), [next, setNext] = useState(""), [repeat, setRepeat] = useState(""), [tried, setTried] = useState(false);
  const refused = change.error instanceof ApiError ? change.error.fields.password : undefined;
  const short = tried && next.length < 10 ? "Use at least 10 characters" : refused, differs = tried && next !== repeat ? "The passwords do not match" : undefined;
  const submit = () => { setTried(true); if (next.length >= 10 && next === repeat) change.mutate({ password: next, current_password: current }, { onSuccess: () => { toast.success("Password saved. Other browsers were signed out."); onClose(); } }); };
  return (
    <Dialog open onOpenChange={onClose} title={security.has_password ? "Change password" : "Set a password"} description="Every other browser is signed out." footer={<><Button onClick={onClose}>Cancel</Button><Button variant="primary" loading={change.isPending} onClick={submit}>Save password</Button></>}>
      <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); submit(); }}>
        <ConfirmPassword security={security} value={current} onChange={setCurrent} />
        <Field id="new-password" label="New password" error={short} hint="At least 10 characters. A few unrelated words work well."><Input {...describe("new-password", short, "x")} type="password" autoComplete="new-password" value={next} onChange={(e) => setNext(e.target.value)} /></Field>
        <Field id="repeat-password" label="Repeat new password" error={differs}><Input {...describe("repeat-password", differs)} type="password" autoComplete="new-password" value={repeat} onChange={(e) => setRepeat(e.target.value)} /></Field>
        {change.isError && !refused && <p role="alert" className="text-[13px] text-critical-ink">{errorMessage(change.error)}</p>}
        <button type="submit" className="hidden" aria-hidden tabIndex={-1} />
      </form>
    </Dialog>
  );
}

/** Turning a protection off needs the password as well. */
function TurnOffDialog({ kind, security, onClose }: { kind: "off" | "unlink"; security: Security; onClose: () => void }) {
  const off = useTwoStepDisable(), unlink = useGoogleUnlink(), action = kind === "off" ? off : unlink, [password, setPassword] = useState("");
  const text = kind === "off" ? { title: "Turn off two-step verification?", note: "Your password or Google account alone will be enough to sign in.", button: "Turn off" } : { title: "Unlink Google?", note: "You will sign in with your password only. The Gmail import is not affected.", button: "Unlink" };
  const submit = () => action.mutate(password, { onSuccess: onClose });
  return (
    <Dialog open onOpenChange={onClose} title={text.title} description={text.note} footer={<><Button onClick={onClose}>Cancel</Button><Button variant="danger" loading={action.isPending} onClick={submit}>{text.button}</Button></>}>
      <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); submit(); }}><ConfirmPassword security={security} value={password} onChange={setPassword} />{action.isError && <p role="alert" className="text-[13px] text-critical-ink">{errorMessage(action.error)}</p>}</form>
    </Dialog>
  );
}

export default function SecurityPage() {
  const query = useSecurity(), email = useSession().data?.user?.email, revoke = useRevokeSessions(), [open, setOpen] = useState<Open>(null), [params, setParams] = useSearchParams();
  const s = query.data, close = () => setOpen(null), problem = googleProblem(params.get("error"));
  const signOut = (id: string | null) => revoke.mutate(id, { onSuccess: () => toast.success(id ? "Browser signed out" : "All other browsers signed out"), onError: (e) => toast.error(errorMessage(e)) });
  return (
    <>
      <PageHeader title="Account security" description={email ?? "Loading account"} />
      {problem && <p role="alert" className="mb-3 rounded-lg border border-medium/40 bg-medium-bg px-4 py-2.5 text-[13px] text-medium-ink">{problem} <button type="button" className="font-medium underline" onClick={() => setParams({}, { replace: true })}>Dismiss</button></p>}
      {query.isPending ? <Card><RowsSkeleton rows={6} /></Card> : !s ? <Card><ErrorState error={query.error} onRetry={() => void query.refetch()} /></Card> : (
        <div className="grid items-start gap-3 lg:grid-cols-2">
          <div className="grid min-w-0 gap-3">
            <Card><CardHeader title="Ways to sign in" description={s.editable ? undefined : "This shared account cannot be changed here."} />
              <Row title="Password" note={s.has_password ? "Set" : "Not set. Add one so you are not locked out if Google is unavailable."}>{s.editable && <Button size="sm" onClick={() => setOpen("password")}><KeyRound />{s.has_password ? "Change" : "Set password"}</Button>}</Row>
              <Row title="Google" note={s.google_linked ? "Linked. It also lets you replace a forgotten password." : s.google_available ? "Not linked" : "Not set up on this server"}>
                {s.editable && (s.google_linked ? s.has_password && <Button size="sm" onClick={() => setOpen("unlink")}>Unlink</Button> : s.google_available && <GoogleButton link />)}</Row>
            </Card>
            <Card><CardHeader title="Two-step verification" description="Protects the account even if someone learns your password." />
              <Row title={<span className="flex items-center gap-1.5">{s.two_step && <ShieldCheck className="size-4 text-low-ink" aria-hidden />}{s.two_step ? "On" : "Off"}</span>} note={s.two_step ? "A code from your phone is needed to sign in." : "Signing in needs only your password or Google."}>
                {s.editable && (s.two_step ? <Button size="sm" onClick={() => setOpen("off")}>Turn off</Button> : <Button size="sm" variant="primary" onClick={() => setOpen("setup")}><Smartphone />Turn on</Button>)}</Row>
              {s.two_step && <Row title="Recovery codes" note={<span className={s.recovery_codes_left < 3 ? "text-medium-ink" : undefined}>{s.recovery_codes_left} of 10 left{s.recovery_codes_left < 3 ? ". Replace them soon." : ""}</span>}><Button size="sm" onClick={() => setOpen("codes")}>Replace</Button></Row>}
            </Card>
          </div>
          <Card><CardHeader title="Signed-in browsers" description="Sign out any you do not recognize, then change your password." action={s.sessions.length > 1 && <Button size="sm" loading={revoke.isPending} onClick={() => signOut(null)}>Sign out all others</Button>} />
            <ul>{s.sessions.map((b) => <li key={b.id}><Row title={<span className="flex items-center gap-2"><Monitor className="size-4 text-muted" aria-hidden />{b.browser}</span>}
              note={<>{b.current ? "This browser" : <>Last active <Timestamp value={b.last_seen_at ?? b.created_at} /></>}. Signed in with {b.method === "google" ? "Google" : "password"} <Timestamp value={b.created_at} /></>}>
              {!b.current && <Button size="sm" aria-label={`Sign out ${b.browser}`} disabled={revoke.isPending} onClick={() => signOut(b.id)}>Sign out</Button>}</Row></li>)}</ul>
          </Card>
        </div>)}
      {s && open === "password" && <PasswordDialog security={s} onClose={close} />}
      {s && open === "setup" && <TwoStepSetup security={s} onClose={close} />}
      {s && open === "codes" && <NewRecoveryCodes security={s} onClose={close} />}
      {s && (open === "off" || open === "unlink") && <TurnOffDialog kind={open} security={s} onClose={close} />}
    </>
  );
}
