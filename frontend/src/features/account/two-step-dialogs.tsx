import { Check, Copy, Download } from "lucide-react";
import { useState } from "react";
import { errorMessage } from "@/components/common/states";
import { Button, describe, Field, Input } from "@/components/ui/core";
import { Dialog } from "@/components/ui/overlays";
import { useRecoveryCodes, useTwoStepEnable, useTwoStepSetup } from "@/hooks/session";
import type { Security } from "@/types/api";

const Problem = ({ error }: { error: unknown }) => (error ? <p role="alert" className="text-[13px] text-critical-ink">{errorMessage(error)}</p> : null);

/** The person proves again who they are before a sensitive change. */
export function ConfirmPassword({ security, value, onChange }: { security: Security; value: string; onChange: (value: string) => void }) {
  if (!security.has_password) return <p className="text-[13px] text-muted">You sign in with Google only. This works for 10 minutes after signing in; if it is refused, sign out and in again.</p>;
  const hint = security.google_linked ? "Forgotten? Sign out, sign in with Google, and leave this empty within 10 minutes." : undefined;
  return <Field id="current-password" label="Current password" hint={hint}><Input {...describe("current-password", undefined, hint)} type="password" autoComplete="current-password" value={value} onChange={(e) => onChange(e.target.value)} /></Field>;
}

export function RecoveryCodeList({ codes }: { codes: string[] }) {
  const [copied, setCopied] = useState(false), text = codes.join("\n");
  const save = () => {
    const url = URL.createObjectURL(new Blob([`PRIORIX AI recovery codes. Each works once.\n\n${text}\n`], { type: "text/plain" }));
    Object.assign(document.createElement("a"), { href: url, download: "priorix-recovery-codes.txt" }).click(); URL.revokeObjectURL(url);
  };
  return (
    <div className="space-y-3 text-[13px]">
      <p><strong className="font-semibold">Save these now: they are shown only once.</strong> If you lose your phone, each code signs you in one time.</p>
      <ul aria-label="Recovery codes" className="grid grid-cols-2 gap-x-4 gap-y-1 rounded-lg border bg-surface-2 p-3 font-mono text-xs">{codes.map((c) => <li key={c}>{c}</li>)}</ul>
      <div className="flex gap-2"><Button size="sm" onClick={() => void navigator.clipboard.writeText(text).then(() => setCopied(true))}>{copied ? <Check /> : <Copy />}{copied ? "Copied" : "Copy"}</Button><Button size="sm" onClick={save}><Download />Download</Button></div>
    </div>
  );
}

export function TwoStepSetup({ security, onClose }: { security: Security; onClose: () => void }) {
  const setup = useTwoStepSetup(), enable = useTwoStepEnable(), [password, setPassword] = useState(""), [code, setCode] = useState("");
  const start = () => setup.mutate(password), finish = () => enable.mutate(code);
  if (enable.data) return <Dialog open onOpenChange={onClose} title="Two-step verification is on" footer={<Button variant="primary" onClick={onClose}>I saved the codes</Button>}><RecoveryCodeList codes={enable.data.codes} /></Dialog>;
  if (!setup.data) return (
    <Dialog open onOpenChange={onClose} title="Turn on two-step verification" description="Signing in will then also need a code from an app on your phone." footer={<><Button onClick={onClose}>Cancel</Button><Button variant="primary" loading={setup.isPending} onClick={start}>Continue</Button></>}>
      <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); start(); }}><ConfirmPassword security={security} value={password} onChange={setPassword} /><Problem error={setup.error} /></form>
    </Dialog>
  );
  return (
    <Dialog open onOpenChange={onClose} title="Scan this with your phone" description="Use Google Authenticator, Microsoft Authenticator or a similar app." footer={<><Button onClick={onClose}>Cancel</Button><Button variant="primary" loading={enable.isPending} disabled={code.replace(/\s/g, "").length < 6} onClick={finish}>Turn on</Button></>}>
      <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); finish(); }}>
        <img src={setup.data.qr} alt="QR code for the authenticator app" className="mx-auto size-48 rounded-lg bg-white" />
        <p className="text-center text-xs text-muted">No camera? Enter this key: <span className="font-mono break-all text-foreground">{setup.data.secret}</span></p>
        <Field id="app-code" label="Code from the app" hint="Six digits, new every 30 seconds."><Input {...describe("app-code", undefined, "x")} inputMode="numeric" autoComplete="one-time-code" maxLength={7} value={code} onChange={(e) => setCode(e.target.value)} /></Field>
        <Problem error={enable.error} />
      </form>
    </Dialog>
  );
}

export function NewRecoveryCodes({ security, onClose }: { security: Security; onClose: () => void }) {
  const codes = useRecoveryCodes(), [password, setPassword] = useState("");
  return codes.data ? <Dialog open onOpenChange={onClose} title="New recovery codes" footer={<Button variant="primary" onClick={onClose}>I saved the codes</Button>}><RecoveryCodeList codes={codes.data.codes} /></Dialog>
    : <Dialog open onOpenChange={onClose} title="Replace recovery codes?" description="The old codes stop working." footer={<><Button onClick={onClose}>Cancel</Button><Button variant="primary" loading={codes.isPending} onClick={() => codes.mutate(password)}>Replace codes</Button></>}>
      <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); codes.mutate(password); }}><ConfirmPassword security={security} value={password} onChange={setPassword} /><Problem error={codes.error} /></form></Dialog>;
}
