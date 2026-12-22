import { zodResolver } from "@hookform/resolvers/zod";
import { useEffect } from "react";
import { useForm } from "react-hook-form";
import { Link, Navigate, useLocation } from "react-router";
import { errorMessage } from "@/components/common/states";
import { Logo, PageLoader } from "@/components/layout/logo";
import { Button, Card, describe, Field, Input } from "@/components/ui/core";
import { useLogin, useSession, useSignup } from "@/hooks/session";
import { useApplyTheme } from "@/hooks/use-preferences";
import { loginSchema, signupSchema, type SignupForm } from "@/lib/validation";
import { ApiError } from "@/services/api-client";

function AccountPage({ creating }: { creating: boolean }) {
  useApplyTheme();
  const session = useSession(), login = useLogin(), signup = useSignup(), action = creating ? signup : login;
  const location = useLocation(), from = (location.state as { from?: string } | null)?.from ?? "/";
  const { register, handleSubmit, setError, formState: { errors: e } } = useForm<SignupForm>({ resolver: zodResolver(creating ? signupSchema : loginSchema), defaultValues: { email: "", password: "", repeat: "" } });
  const title = creating ? "Create your account" : "Sign in";
  useEffect(() => { document.title = `${title} · PRIORIX AI`; }, [title]);
  if (session.isPending && !session.errorUpdateCount) return <PageLoader />;
  if (session.data?.user) return <Navigate to={from} replace />;
  if (creating && session.data && !session.data.signup_open) return <Navigate to="/login" replace state={location.state} />;
  const submit = handleSubmit(({ email, password }) => action.mutate({ email, password }, {
    onError: (error) => { if (error instanceof ApiError) for (const name of ["email", "password"] as const) if (error.fields[name]) setError(name, { message: error.fields[name] }); },
  }));
  return (
    <main className="flex min-h-dvh items-center justify-center px-4 py-10">
      <div className="w-full max-w-sm">
        <div className="mb-6 flex justify-center"><Logo /></div>
        <Card className="p-6">
          <h1 className="text-lg font-semibold tracking-tight">{title}</h1>
          <p className="mt-1 text-[13px] text-muted">{creating ? "Your emails and tasks are visible only to you." : "Use your PRIORIX email and password."}</p>
          <form noValidate className="mt-5 space-y-4" onSubmit={(event) => void submit(event)}>
            <Field id="email" label="Email" error={e.email?.message}><Input {...describe("email", e.email?.message)} type="email" autoComplete="username" {...register("email")} /></Field>
            <Field id="password" label="Password" error={e.password?.message} hint={creating ? "At least 10 characters." : undefined}>
              <Input {...describe("password", e.password?.message, creating ? "x" : undefined)} type="password" autoComplete={creating ? "new-password" : "current-password"} {...register("password")} /></Field>
            {creating && <Field id="repeat" label="Repeat password" error={e.repeat?.message}><Input {...describe("repeat", e.repeat?.message)} type="password" autoComplete="new-password" {...register("repeat")} /></Field>}
            {action.isError && !Object.keys(e).length && <p role="alert" className="text-[13px] text-critical-ink">{errorMessage(action.error)}</p>}
            <Button type="submit" variant="primary" className="h-10 w-full" loading={action.isPending}>{creating ? "Create account" : "Sign in"}</Button>
          </form>
        </Card>
        {(creating || session.data?.signup_open) && <p className="mt-4 text-center text-[13px] text-muted">{creating ? "Already have an account?" : "New here?"}{" "}
          <Link to={creating ? "/login" : "/signup"} state={location.state} className="font-medium text-primary-ink underline-offset-4 hover:underline">{creating ? "Sign in" : "Create an account"}</Link></p>}
      </div>
    </main>
  );
}
export const LoginPage = () => <AccountPage key="login" creating={false} />;
export const SignupPage = () => <AccountPage key="signup" creating />;
