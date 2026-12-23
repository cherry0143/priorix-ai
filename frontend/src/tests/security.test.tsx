import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { failure, openApp, security, stubBackend } from "./harness";

const user = userEvent.setup(), SESSION = "/api/v1/auth/session", asha = { id: 1, email: "asha@example.com", is_admin: true };
const session = (part: object) => ({ body: { user: null, second_step: false, signup_open: false, google: true, ...part } });
const codes = Array.from({ length: 10 }, (_, i) => `aaaaaa-bbbbbb-00000${i}`);

describe("signing in with a second step", () => {
  it("asks for a code after the password", async () => {
    let step = 0;
    const calls = stubBackend(({ path }) => {
      if (path.endsWith("/login")) { step = 1; return session({ second_step: true }); }
      if (path.endsWith("/second-step")) { if (step === 1) { step = 2; return failure(401, "invalid_credentials", "That code is not correct, or was already used"); } step = 3; return session({ user: asha }); }
      return path === SESSION && step < 3 ? session({ second_step: step > 0 }) : undefined;
    });
    openApp("/"); await user.type(await screen.findByLabelText("Email"), "asha@example.com"); await user.type(screen.getByLabelText("Password"), "a long password{Enter}");
    await user.type(await screen.findByLabelText("Code"), "111111{Enter}"); expect(await screen.findByRole("alert")).toHaveTextContent("not correct");
    await user.clear(screen.getByLabelText("Code")); await user.type(screen.getByLabelText("Code"), "222222{Enter}"); expect(await screen.findByRole("link", { name: /Total emails/ })).toBeInTheDocument();
    expect(calls.filter((c) => c.path.endsWith("/second-step")).map((c) => c.body)).toEqual([{ code: "111111" }, { code: "222222" }]);
  });
  it("offers Google only when the server has it, and explains a refusal", async () => {
    stubBackend(({ path }) => (path === SESSION ? session({}) : undefined)); openApp("/login?error=link_first");
    expect(await screen.findByRole("button", { name: "Continue with Google" })).toBeInTheDocument(); expect(screen.getByRole("alert")).toHaveTextContent("Sign in with its password");
  });
  it("hides Google without a setup", async () => { stubBackend(({ path }) => (path === SESSION ? session({ google: false }) : undefined)); openApp("/login"); await screen.findByLabelText("Email"); expect(screen.queryByRole("button", { name: /Google/ })).not.toBeInTheDocument(); });
});

describe("account security", () => {
  it("turns on two-step verification and shows the recovery codes once", async () => {
    const calls = stubBackend(({ path }) => (path.endsWith("/two-step/setup") ? { body: { secret: "ABCDEF", qr: "data:image/svg+xml,x" } } : path.endsWith("/two-step/enable") ? { body: { codes } } : undefined));
    openApp("/account"); await user.click(await screen.findByRole("button", { name: "Turn on" })); await user.type(await screen.findByLabelText("Current password"), "my password{Enter}");
    expect(await screen.findByRole("img", { name: /QR code/ })).toBeInTheDocument(); expect(screen.getByText("ABCDEF")).toBeInTheDocument();
    await user.type(screen.getByLabelText("Code from the app"), "123 456{Enter}"); expect(within(await screen.findByRole("list", { name: "Recovery codes" })).getAllByRole("listitem")).toHaveLength(10);
    expect(calls.find((c) => c.path.endsWith("/setup"))?.body).toEqual({ current_password: "my password" });
    await user.click(screen.getByRole("button", { name: "I saved the codes" })); await waitFor(() => expect(screen.queryByText(codes[0]!)).not.toBeInTheDocument());
  });
  it("checks a new password before sending it, and shows a refusal", async () => {
    const calls = stubBackend(({ path }) => (path.endsWith("/auth/password") ? failure(422, "invalid_input", "This password is easy to guess", [{ field: "body.password", message: "This password is easy to guess" }]) : undefined)), sent = () => calls.filter((c) => c.path.endsWith("/auth/password"));
    openApp("/account"); await user.click(await screen.findByRole("button", { name: "Change" })); await user.type(await screen.findByLabelText("New password"), "short"); await user.click(screen.getByRole("button", { name: "Save password" }));
    expect(await screen.findByText("Use at least 10 characters")).toBeInTheDocument(); expect(screen.getByText("The passwords do not match")).toBeInTheDocument(); expect(sent()).toHaveLength(0);
    for (const label of ["New password", "Repeat new password"]) { await user.clear(screen.getByLabelText(label)); await user.type(screen.getByLabelText(label), "password1234"); }
    await user.click(screen.getByRole("button", { name: "Save password" })); expect(await screen.findByText("This password is easy to guess")).toBeInTheDocument();
  });
  it("signs out another browser, never this one", async () => {
    const calls = stubBackend(({ path }) => (path.endsWith("/revoke") ? { body: { ...security, sessions: security.sessions.slice(0, 1) } } : undefined)); openApp("/account");
    expect(await screen.findByText("Safari on iPhone")).toBeInTheDocument(); expect(screen.queryByRole("button", { name: "Sign out Chrome on macOS" })).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Sign out Safari on iPhone" })); await waitFor(() => expect(screen.queryByText("Safari on iPhone")).not.toBeInTheDocument()); expect(calls.find((c) => c.path.endsWith("/revoke"))?.body).toEqual({ id: "b2" });
  });
  it("leaves the demo account unchanged", async () => {
    stubBackend(({ path }) => (path.endsWith("/auth/security") ? { body: { ...security, editable: false } } : undefined)); openApp("/account");
    expect(await screen.findByText("This shared account cannot be changed here.")).toBeInTheDocument(); for (const name of ["Change", "Turn on", "Link Google"]) expect(screen.queryByRole("button", { name })).not.toBeInTheDocument();
  });
});
