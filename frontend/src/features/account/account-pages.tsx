import { DEMO } from "@/demo/config";
import { zodResolver } from "@hookform/resolvers/zod";
import { Check, Eye, EyeOff } from "lucide-react";
import { motion, useReducedMotion } from "motion/react";
import { useCallback, useEffect, useMemo, useState, type ComponentProps, type FocusEvent, type FormEvent, type ReactNode } from "react";
import { useForm } from "react-hook-form";
import { Link, Navigate, useLocation, useSearchParams } from "react-router";
import { errorMessage } from "@/components/common/states";
import { Logo, LogoMark } from "@/components/layout/logo";
import { Button, describe, Field, Input } from "@/components/ui/core";
import { useEnterDemo, useLogin, useLogout, useSecondStep, useSession, useSignup } from "@/hooks/session";
import { useApplyTheme } from "@/hooks/use-preferences";
import { loginSchema, signupSchema, type SignupForm } from "@/lib/validation";
import { ApiError } from "@/services/api-client";
import { EnvelopeStage, type Mood } from "./envelope-stage";
import { GoogleButton, googleProblem, GoogleUnavailable } from "./google-button";
import { LiveDemoOffline, SAVED_DEMO, WakingUp } from "./live-demo";
import { QuickLoginButton } from "./quick-login-button";

/** What the envelopes react to. The forms report, the stage shows. */
interface Reactions { feel: (mood: Mood, typed?: number) => void; refuse: () => void; celebrate: () => Promise<void>; celebrating: boolean; watch: { onFocusCapture: (e: FocusEvent) => void; onBlurCapture: () => void; onInput: (e: FormEvent) => void } }

/** Parts of the form arrive one after another. */
const Rise = ({ order, children, className }: { order: number; children: ReactNode; className?: string }) => (
  <motion.div className={className} initial={{ opacity: 0, y: 18 }} animate={{ opacity: 1, y: 0 }} transition={{ type: "spring", stiffness: 210, damping: 24, delay: 0.08 + order * 0.055 }}>{children}</motion.div>
);
const control = "h-11 text-[15px]";

function PasswordInput({ shown, onToggle, ...props }: ComponentProps<"input"> & { shown: boolean; onToggle?: () => void }) {
  return (
    <div className="relative"><Input {...props} type={shown ? "text" : "password"} className={`${control} ${onToggle ? "pr-11" : ""}`} />
      {onToggle && <button type="button" aria-label={shown ? "Hide password" : "Show password"} aria-pressed={shown} onMouseDown={(e) => e.preventDefault()} onClick={onToggle} className="absolute inset-y-0 right-0 flex w-11 items-center justify-center rounded-r-lg text-muted hover:text-foreground">
        <motion.span key={String(shown)} initial={{ scale: 0.5, rotate: -30 }} animate={{ scale: 1, rotate: 0 }} transition={{ type: "spring", stiffness: 500, damping: 18 }}>{shown ? <EyeOff className="size-4" /> : <Eye className="size-4" />}</motion.span></button>}
    </div>
  );
}
function SubmitButton({ children, pending, done, doneLabel = "Signed in", disabled }: { children: ReactNode; pending: boolean; done: boolean; doneLabel?: string; disabled?: boolean }) {
  return (
    <motion.div whileTap={{ scale: 0.98 }}><Button type="submit" variant="primary" className={`h-11 w-full text-sm ${done ? "disabled:opacity-100" : ""}`} loading={pending && !done} disabled={done || disabled}>
      {done ? <motion.span initial={{ scale: 0 }} animate={{ scale: 1 }} transition={{ type: "spring", stiffness: 420, damping: 14 }} className="flex items-center gap-2"><Check />{doneLabel}</motion.span> : children}</Button></motion.div>
  );
}

function SecondStep({ reactions }: { reactions: Reactions }) {
  const finish = useSecondStep(reactions.celebrate), restart = useLogout(), [code, setCode] = useState("");
  return (
    <>
      <Rise order={0}><h1 className="text-[28px] leading-tight font-semibold tracking-tight">Enter your code</h1></Rise>
      <Rise order={1}><p className="mt-2 text-muted">Open the authenticator app on your phone. Without it, use one of your recovery codes.</p></Rise>
      <form className="mt-7 space-y-5" {...reactions.watch} onSubmit={(e) => { e.preventDefault(); finish.mutate(code, { onError: reactions.refuse }); }}>
        <Rise order={2}><Field id="code" label="Code"><Input {...describe("code")} autoComplete="one-time-code" autoCapitalize="none" spellCheck={false} maxLength={30} value={code} onChange={(e) => setCode(e.target.value)} className={`${control} tnum`} /></Field></Rise>
        {finish.isError && <p role="alert" className="text-[13px] text-critical-ink">{errorMessage(finish.error)}</p>}
        <Rise order={3}><SubmitButton pending={finish.isPending} done={reactions.celebrating} disabled={code.trim().length < 6}>Continue</SubmitButton></Rise>
      </form>
      <Rise order={4}><p className="mt-6 text-center text-[13px]"><button type="button" className="font-medium text-primary-ink underline-offset-4 hover:underline" onClick={() => restart.mutate()}>Sign in as someone else</button></p></Rise>
    </>
  );
}

/** The public website has no passwords: a private account through Google, or the shared guest account. */
function PublicSignIn({ reactions }: { reactions: Reactions }) {
  const session = useSession(), enter = useEnterDemo(reactions.celebrate), still = useReducedMotion(), [noGoogle, setNoGoogle] = useState(false);
  const refused = googleProblem(useSearchParams()[0].get("error")), google = session.data?.google ?? false, busy = enter.isPending || reactions.celebrating;
  const quickLogin = () => { setNoGoogle(false); enter.mutate(undefined, { onError: reactions.refuse }); };
  return (
    <div className="flex flex-col items-stretch text-center">
      <Rise order={0}><h1 className="text-[28px] leading-tight font-semibold tracking-tight">Sign in</h1></Rise>
      <Rise order={1}><p className="mt-2 text-muted">Use your own Gmail, or look around as a guest.</p></Rise>
      {refused && <p role="alert" className="mt-5 rounded-lg bg-medium-bg px-3 py-2 text-[13px] text-medium-ink">{refused}</p>}
      <Rise order={2} className="mt-8">
        <motion.div whileHover={still ? undefined : { scaleX: 1.02, scaleY: 1.04 }} whileTap={still ? undefined : { scaleX: 1.02, scaleY: 0.94 }} transition={{ type: "spring", stiffness: 420, damping: 12 }}>
          <GoogleButton className="h-13 w-full rounded-xl text-base font-semibold [&_svg]:size-5" disabled={busy} onUnavailable={google ? undefined : () => setNoGoogle(true)} /></motion.div>
        <p className="mt-3 text-xs text-balance text-muted">Your own private inbox. Only invited Google accounts for now.</p>
      </Rise>
      <Rise order={3}><p className="mt-7 flex items-center gap-3 text-xs text-muted before:h-px before:flex-1 before:bg-border after:h-px after:flex-1 after:bg-border">or</p></Rise>
      <Rise order={4}>
        <QuickLoginButton disabled={busy} pending={enter.isPending} onClick={quickLogin} />
        {enter.isError && <p role="alert" className="mt-3 text-[13px] text-critical-ink">{errorMessage(enter.error)}</p>}
        <p role="note" className="mt-4 text-xs text-balance text-muted">{DEMO ? "Opens a guest account with real saved results for 300 fictional emails. New emails are not scored in this version." : "Opens a shared guest account with 300 fictional emails. Please do not enter real emails there."}</p>
      </Rise>
      <GoogleUnavailable open={noGoogle} onClose={() => setNoGoogle(false)} onQuickLogin={quickLogin} />
    </div>
  );
}

function CredentialsForm({ creating, reactions }: { creating: boolean; reactions: Reactions }) {
  const login = useLogin(reactions.celebrate), signup = useSignup(reactions.celebrate), action = creating ? signup : login;
  const session = useSession(), location = useLocation(), refused = googleProblem(useSearchParams()[0].get("error")), [shown, setShown] = useState(false);
  const { register, handleSubmit, setError, formState: { errors: e } } = useForm<SignupForm>({ resolver: zodResolver(creating ? signupSchema : loginSchema), defaultValues: { email: "", password: "", repeat: "" } });
  const submit = handleSubmit(({ email, password }) => action.mutate({ email, password }, {
    onError: (error) => { reactions.refuse(); if (error instanceof ApiError) for (const name of ["email", "password"] as const) if (error.fields[name]) setError(name, { message: error.fields[name] }); },
  }), reactions.refuse);
  const toggle = () => { setShown(!shown); reactions.feel(shown ? "hiding" : "away"); };
  return (
    <>
      <Rise order={0}><h1 className="text-[28px] leading-tight font-semibold tracking-tight">{creating ? "Create your account" : "Sign in"}</h1></Rise>
      <Rise order={1}><p className="mt-2 text-muted">{creating ? "Your emails and tasks are visible only to you." : "Use your PRIORIX email and password."}</p></Rise>
      {refused && <p role="alert" className="mt-5 rounded-lg bg-medium-bg px-3 py-2 text-[13px] text-medium-ink">{refused}</p>}
      {session.data?.google && <Rise order={2}><GoogleButton className="mt-7 h-11 w-full text-sm" /><p className="mt-5 flex items-center gap-3 text-xs text-muted before:h-px before:flex-1 before:bg-border after:h-px after:flex-1 after:bg-border">or</p></Rise>}
      <form noValidate className="mt-5 space-y-4" {...reactions.watch} onSubmit={(event) => void submit(event)}>
        <Rise order={3}><Field id="email" label="Email" error={e.email?.message} hint={creating ? "Use your Gmail address if you want to connect Gmail." : undefined}><Input {...describe("email", e.email?.message, creating ? "x" : undefined)} type="email" autoComplete="username" className={control} {...register("email")} /></Field></Rise>
        <Rise order={4}><Field id="password" label="Password" error={e.password?.message} hint={creating ? "At least 10 characters." : undefined}>
          <PasswordInput {...describe("password", e.password?.message, creating ? "x" : undefined)} shown={shown} onToggle={toggle} autoComplete={creating ? "new-password" : "current-password"} {...register("password")} /></Field></Rise>
        {creating && <Rise order={5}><Field id="repeat" label="Repeat password" error={e.repeat?.message}><PasswordInput {...describe("repeat", e.repeat?.message)} shown={shown} autoComplete="new-password" {...register("repeat")} /></Field></Rise>}
        {action.isError && !Object.keys(e).length && <p role="alert" className="text-[13px] text-critical-ink">{errorMessage(action.error)}</p>}
        <Rise order={6} className="pt-1"><SubmitButton pending={action.isPending} done={reactions.celebrating}>{creating ? "Create account" : "Sign in"}</SubmitButton></Rise>
      </form>
      {(creating || session.data?.signup_open) && <Rise order={7}><p className="mt-6 text-center text-[13px] text-muted">{creating ? "Already have an account?" : "New here?"}{" "}
        <Link to={creating ? "/login" : "/signup"} state={location.state} className="font-medium text-primary-ink underline-offset-4 hover:underline">{creating ? "Sign in" : "Create an account"}</Link></p></Rise>}
    </>
  );
}

/** Serves /login and /signup, so the envelopes stay in place when changing between them. */
export function AccountPage() {
  useApplyTheme();
  const session = useSession(), still = useReducedMotion(), location = useLocation(), from = (location.state as { from?: string } | null)?.from ?? "/", creating = location.pathname === "/signup";
  const [mood, setMood] = useState<Mood>("watching"), [typed, setTyped] = useState(0), [shakes, setShakes] = useState(0);
  const refuse = useCallback(() => { setMood("error"); setShakes((n) => n + 1); }, []);
  const celebrate = useCallback(async () => { setMood("success"); if (!still) await new Promise((done) => setTimeout(done, 850)); }, [still]);
  const reactions = useMemo<Reactions>(() => {
    const react = (field: HTMLInputElement) => {
      if (!(field instanceof HTMLInputElement)) return;
      const secret = field.id === "password" || field.id === "repeat";
      setTyped(field.value.length); setMood(secret ? (field.type === "password" ? "hiding" : "away") : "reading");
    };
    return { feel: (next, length) => { setMood(next); if (length !== undefined) setTyped(length); }, refuse, celebrate, celebrating: mood === "success", watch: { onFocusCapture: (e) => react(e.target as HTMLInputElement), onInput: (e) => react(e.target as HTMLInputElement), onBlurCapture: () => setMood((m) => (m === "success" || m === "error" ? m : "watching")) } };
  }, [mood, refuse, celebrate]);
  const passwordless = (DEMO || (session.data?.demo ?? false)) && !session.data?.second_step;
  const step = session.data?.second_step ? "code" : creating ? "signup" : "login", title = step === "code" ? "Enter your code" : creating ? "Create your account" : "Sign in";
  useEffect(() => { document.title = `${title} · PRIORIX AI`; }, [title]);
  // The mistake is over once the person has seen it.
  useEffect(() => { if (mood !== "error") return; const timer = setTimeout(() => setMood("watching"), 1600); return () => clearTimeout(timer); }, [mood, shakes]);
  if (session.isPending && !session.errorUpdateCount) return <WakingUp />;
  if (!session.data && SAVED_DEMO) return <LiveDemoOffline onRetry={() => void session.refetch()} />;
  if (session.data?.user) return <Navigate to={from} replace />;
  if (creating && step !== "code" && session.data && !session.data.signup_open) return <Navigate to="/login" replace state={location.state} />;
  return (
    <div className="grid min-h-dvh grid-rows-[8.5rem_1fr] bg-surface lg:grid-cols-[1.15fr_1fr] lg:grid-rows-1">
      <div className="relative overflow-hidden bg-[#3b32c4] text-white lg:sticky lg:top-0 lg:h-dvh">
        <div aria-hidden className="absolute -top-1/4 -left-1/4 size-[90%] rounded-full bg-[#4a41d8]" /><div aria-hidden className="absolute -right-1/4 -bottom-1/3 size-[80%] rounded-full bg-[#3129a8]" />
        <div className="relative z-10 hidden p-10 lg:block xl:p-12"><span className="flex items-center gap-2.5 text-[15px] font-bold tracking-[0.06em]"><LogoMark />PRIORIX</span>
          <motion.p initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.25, duration: 0.5 }} className="mt-8 text-3xl leading-[1.1] font-semibold tracking-tight xl:text-[42px]"><span className="block">Every email understood.</span> <span className="block">Every commitment tracked.</span></motion.p></div>
        <div className="absolute inset-x-0 bottom-0 h-[88%] px-4 lg:h-[62%] lg:px-10"><div className="relative h-full"><EnvelopeStage mood={mood} typed={typed} shakes={shakes} /></div></div>
      </div>
      <main className="flex items-start justify-center px-5 py-5 sm:items-center sm:py-8 lg:py-12"><div className="w-full max-w-sm">
        <div className={`mb-5 hidden max-lg:flex ${passwordless ? "justify-center" : "justify-start"}`}><Logo /></div>
        <div key={step}>{step === "code" ? <SecondStep reactions={reactions} /> : passwordless ? <PublicSignIn reactions={reactions} /> : <CredentialsForm creating={creating} reactions={reactions} />}</div>
      </div></main>
    </div>
  );
}
