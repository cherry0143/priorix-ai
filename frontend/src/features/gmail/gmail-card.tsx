import { Mail, RefreshCw } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Link, useSearchParams } from "react-router";
import { toast } from "sonner";
import { errorMessage, ErrorState, RowsSkeleton, Timestamp } from "@/components/common/states";
import { Button, Card, CardHeader } from "@/components/ui/core";
import { Dialog, Switch } from "@/components/ui/overlays";
import { useGmail, useGmailConnect, useGmailDisconnect, useGmailSync } from "@/hooks/gmail";
import { useSession } from "@/hooks/session";

/** Codes the backend adds to the address when Google sends the browser back. */
const PROBLEMS: Record<string, string> = {
  wrong_account: "That is a different Google account. Choose the one with the address you signed in with.",
  no_permission: "Gmail was not connected, because permission to read it was not given.",
  expired: "That connection attempt expired. Connect again.", signed_out: "You were signed out meanwhile. Connect again.",
  client_setup: "Google did not accept the client ID or secret in backend/.env.", api_disabled: "The Gmail API is not enabled in the Google Cloud project.",
  unreachable: "Google could not be reached. Check the internet connection.",
};

const Notice = ({ children }: { children: ReactNode }) => <p role="alert" className="border-t bg-medium-bg px-5 py-2.5 text-[13px] text-medium-ink">{children}</p>;
const Body = ({ children }: { children: ReactNode }) => <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3 border-t px-5 py-3 text-[13px]">{children}</div>;

export function ConnectGmailButton({ label = "Connect Gmail" }: { label?: string }) {
  const connect = useGmailConnect();
  return <Button variant="primary" loading={connect.isPending || connect.isSuccess} onClick={() => connect.mutate(undefined, { onError: (e) => toast.error(errorMessage(e)) })}>{!connect.isPending && !connect.isSuccess && <Mail />}{label}</Button>;
}
/** For empty screens: only where connecting is possible and has not happened yet. */
export function ConnectGmailOffer() {
  const { data } = useGmail();
  return data?.available && data.configured && !data.address ? <ConnectGmailButton /> : null;
}

function DisconnectDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const action = useGmailDisconnect(), [remove, setRemove] = useState(false);
  const confirm = () => action.disconnect(remove, { onSuccess: () => { toast.success("Gmail disconnected"); onClose(); }, onError: (e) => toast.error(errorMessage(e)) });
  return (
    <Dialog open={open} onOpenChange={(o) => { if (!o) onClose(); }} title="Disconnect Gmail?" description="No new mail will be imported. Nothing changes in Gmail itself."
      footer={<><Button onClick={onClose}>Cancel</Button><Button variant={remove ? "danger" : "primary"} loading={action.isPending} onClick={confirm}>{remove ? "Disconnect and delete" : "Disconnect"}</Button></>}>
      <div className="flex items-center justify-between gap-4 text-[13px]"><span><span className="font-medium">Also delete imported emails here</span><span className="block text-muted">Their scores, tasks and corrections are deleted too. This cannot be undone.</span></span>
        <Switch aria-label="Also delete imported emails here" checked={remove} onCheckedChange={setRemove} /></div>
    </Dialog>
  );
}

export function GmailCard() {
  const status = useGmail(), sync = useGmailSync(), user = useSession().data?.user, [disconnecting, setDisconnecting] = useState(false);
  const [params, setParams] = useSearchParams(), problem = params.get("gmail_error"), g = status.data;
  const clear = () => setParams((p) => { p.delete("gmail_error"); p.delete("gmail"); return p; }, { replace: true });
  return (
    <Card><CardHeader title="Gmail" description="Imports your inbox. PRIORIX can only read: it never sends, changes or deletes mail." />
      {problem && <Notice>{PROBLEMS[problem] ?? "Gmail could not be connected. Try again."} <button type="button" className="font-medium underline" onClick={clear}>Dismiss</button></Notice>}
      {status.isPending ? <RowsSkeleton rows={1} /> : !g ? <div className="border-t"><ErrorState error={status.error} onRetry={() => void status.refetch()} /></div>
        : !g.available ? <Body><p className="text-muted">This shared account keeps its fictional emails. Sign in with your own account to connect Gmail.</p></Body>
          : !g.address ? <Body>{g.configured ? <><p className="min-w-0 text-muted">Choose <span className="font-medium break-all text-foreground">{user?.email}</span> on Google's page. The last 30 days are imported first.</p><ConnectGmailButton /></>
            : <p className="text-muted">Gmail is not set up on this server yet. It needs a Google client ID and secret, as described under "Connect Gmail" in backend/README.md.</p>}</Body>
            : <>
              {g.last_error && !g.syncing && <Notice>{g.last_error}</Notice>}
              <Body>
                <div className="min-w-0"><p className="font-medium break-all">{g.address}</p>
                  <p role="status" className="text-xs text-muted">{g.syncing ? g.total ? `Importing: ${g.done} of ${g.total} emails` : "Checking for new mail" : g.last_synced_at ? <>Last checked <Timestamp value={g.last_synced_at} />. New mail arrives every few minutes.</> : g.on_demand && !g.last_error ? "Importing your emails. Keep this page open." : "Not imported yet"}</p></div>
                <div className="flex gap-2">{g.needs_reconnect ? <ConnectGmailButton label="Connect again" /> : <Button loading={g.syncing || sync.isPending} onClick={() => sync.mutate(undefined, { onError: (e) => toast.error(errorMessage(e)) })}>{!g.syncing && !sync.isPending && <RefreshCw />}Sync now</Button>}
                  <Button variant="ghost" onClick={() => setDisconnecting(true)}>Disconnect</Button></div>
              </Body>
            </>}
      {g?.address && <div className="border-t px-5 py-3"><Link to="/inbox" className="text-[13px] font-medium text-primary-ink">Open Smart Inbox</Link></div>}
      {disconnecting && <DisconnectDialog open onClose={() => setDisconnecting(false)} />}
    </Card>
  );
}
