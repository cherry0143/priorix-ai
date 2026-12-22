import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { emails, failure, openApp, stubBackend } from "./harness";

const user = userEvent.setup();
const SESSION = "/api/v1/auth/session", asha = { id: 1, email: "asha@example.com", is_admin: true };
const out = (signup_open = false) => ({ body: { user: null, signup_open } });

describe("signing in", () => {
  it("asks for a sign-in, then returns to the requested page", async () => {
    let signedIn = false;
    const calls = stubBackend(({ path }) => {
      if (path === "/api/v1/auth/login") { signedIn = true; return { body: { user: asha, signup_open: false } }; }
      return path === SESSION && !signedIn ? out() : undefined;
    });
    const router = openApp("/inbox?priority=HIGH");
    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeInTheDocument();
    expect(calls.map((c) => c.path)).toEqual([SESSION]); // nothing personal is requested first
    expect(screen.queryByRole("link", { name: "Create an account" })).not.toBeInTheDocument();
    await user.type(screen.getByLabelText("Email"), "asha@example.com"); await user.type(screen.getByLabelText("Password"), "a long password{Enter}");
    expect((await screen.findAllByText(emails.items[0]!.subject)).length).toBeGreaterThan(0);
    expect(router.state.location.pathname + router.state.location.search).toBe("/inbox?priority=HIGH");
    expect(calls.find((c) => c.path.endsWith("/login"))?.body).toEqual({ email: "asha@example.com", password: "a long password" });
  });
  it("shows why a sign-in was refused", async () => {
    stubBackend(({ path }) => (path === SESSION ? out() : path.endsWith("/login") ? failure(401, "invalid_credentials", "The email address or password is not correct") : undefined));
    openApp("/login"); await user.type(await screen.findByLabelText("Email"), "asha@example.com"); await user.type(screen.getByLabelText("Password"), "wrong{Enter}");
    expect(await screen.findByRole("alert")).toHaveTextContent("not correct"); expect(screen.getByLabelText("Email")).toHaveValue("asha@example.com");
  });
  it("creates the first account after checking the password", async () => {
    const calls = stubBackend(({ path }) => (path === SESSION ? out(true) : path.endsWith("/signup") ? { status: 201, body: { user: asha, signup_open: false } } : undefined));
    openApp("/"); expect(await screen.findByRole("heading", { name: "Create your account" })).toBeInTheDocument();
    await user.type(screen.getByLabelText("Email"), "asha@example.com"); await user.type(screen.getByLabelText("Password"), "short"); await user.type(screen.getByLabelText("Repeat password"), "other{Enter}");
    expect(await screen.findByText("Use at least 10 characters")).toBeInTheDocument(); expect(calls.some((c) => c.path.endsWith("/signup"))).toBe(false);
    for (const label of ["Password", "Repeat password"]) { await user.clear(screen.getByLabelText(label)); await user.type(screen.getByLabelText(label), "a long password"); }
    await user.click(screen.getByRole("button", { name: "Create account" })); expect(await screen.findByRole("link", { name: /Total emails/ })).toBeInTheDocument();
  });
  it("closes sign-up when an account exists", async () => { stubBackend(({ path }) => (path === SESSION ? out() : undefined)); const router = openApp("/signup"); await waitFor(() => expect(router.state.location.pathname).toBe("/login")); });
});

describe("while signed in", () => {
  it("signs out and forgets the loaded emails", async () => {
    let signedIn = true;
    stubBackend(({ path }) => {
      if (path.endsWith("/logout")) { signedIn = false; return out(); }
      return path === SESSION && !signedIn ? out() : undefined;
    });
    openApp("/inbox"); await screen.findAllByText(emails.items[0]!.subject);
    await user.click(screen.getByRole("button", { name: "Account: asha@example.com" })); await user.click(await screen.findByRole("button", { name: "Sign out" }));
    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeInTheDocument(); expect(screen.queryByText(emails.items[0]!.subject)).not.toBeInTheDocument();
  });
  it("returns to the sign-in page when the session expires", async () => {
    let expired = false;
    stubBackend(({ path }) => (!expired ? undefined : path === SESSION ? out() : failure(401, "not_signed_in", "Sign in to continue")));
    const router = openApp("/inbox"); await screen.findAllByText(emails.items[0]!.subject);
    expired = true; await user.click(screen.getByRole("button", { name: "High" }));
    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeInTheDocument(); expect(router.state.location.pathname).toBe("/login");
  });
  it("lets only the administrator change categories", async () => {
    stubBackend(({ path }) => (path === SESSION ? { body: { user: { ...asha, is_admin: false }, signup_open: false } } : undefined)); openApp("/categories");
    expect(await screen.findByText(/Only the administrator can change them/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Create category" })).not.toBeInTheDocument(); for (const control of screen.getAllByRole("switch")) expect(control).toBeDisabled();
  });
});
