import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { failure, openApp, stubBackend } from "./harness";

const user = userEvent.setup(), SESSION = "/api/v1/auth/session", shared = (signedIn: boolean) => ({ body: { user: signedIn ? { id: 1, email: "guest@priorix.local", is_admin: false } : null, second_step: false, signup_open: false, google: false, demo: true } });
const site = (enter?: () => ReturnType<typeof failure>) => { let inside = false; return stubBackend(({ path }) => { if (path.endsWith("/demo/enter")) { const refused = enter?.(); if (refused) return refused; inside = true; return shared(true); } if (path.endsWith("/auth/login")) return failure(401, "invalid_credentials", "The email address or password is not correct"); return path === SESSION ? shared(inside) : undefined; }); };

describe("public website", () => {
  it("has the full sign-in page with a quick login that fills the fields and opens the home page", async () => {
    const calls = site(), router = openApp("/"); expect(await screen.findByRole("heading", { name: "Sign in" })).toBeInTheDocument(); expect(screen.getByLabelText("Password")).toBeInTheDocument(); expect(screen.getByRole("note")).toHaveTextContent("do not enter real emails");
    const email = screen.getByLabelText<HTMLInputElement>("Email"), password = screen.getByLabelText<HTMLInputElement>("Password"); await user.click(screen.getByRole("button", { name: "Quick login" }));
    await waitFor(() => expect(email).toHaveValue("guest@priorix.local")); await waitFor(() => expect(password.value.length).toBeGreaterThan(5)); expect(await screen.findByRole("link", { name: /Total emails/ })).toBeInTheDocument(); expect(router.state.location.pathname).toBe("/");
    expect(calls.filter((c) => c.path === "/api/v1/auth/login")).toHaveLength(0); expect(screen.getByText("Shared guest account.")).toBeInTheDocument();
  });
  it("explains that Google is not set up and offers quick login there", async () => {
    const calls = site(); openApp("/login"); await user.click(await screen.findByRole("button", { name: "Continue with Google" })); const popup = await screen.findByRole("dialog"); expect(popup).toHaveTextContent("Gmail API has not been set up"); expect(calls.some((c) => c.path.includes("google"))).toBe(false);
    await user.click(within(popup).getByRole("button", { name: "Quick login" })); expect(await screen.findByRole("link", { name: /Total emails/ })).toBeInTheDocument();
  });
  it("goes to Google once that is set up, and keeps quick login", async () => {
    const calls = stubBackend(({ path }) => (path === SESSION ? { body: { ...shared(false).body, google: true } } : path.endsWith("/google/start") ? failure(503, "service_unavailable", "Google is busy") : undefined));
    openApp("/login"); await user.click(await screen.findByRole("button", { name: "Continue with Google" })); await waitFor(() => expect(calls.some((c) => c.path.endsWith("/google/start"))).toBe(true));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument(); expect(screen.getByText(/Only invited Google accounts/)).toBeInTheDocument(); expect(screen.getByRole("button", { name: "Quick login" })).toBeInTheDocument();
  });
  it("says so when quick login fails, and still refuses a wrong password", async () => {
    site(() => failure(503, "service_unavailable", "The emails have not been loaded yet")); openApp("/login"); await user.click(await screen.findByRole("button", { name: "Quick login" })); expect(await screen.findByRole("alert")).toHaveTextContent("not been loaded yet"); expect(screen.getByRole("button", { name: "Quick login" })).toBeEnabled();
    await user.clear(screen.getByLabelText("Email")); await user.type(screen.getByLabelText("Email"), "a@example.com"); await user.type(screen.getByLabelText("Password"), "wrong password{Enter}"); await waitFor(() => expect(screen.getAllByRole("alert").some((a) => a.textContent?.includes("not correct"))).toBe(true));
  });
  it("does not offer account changes or Gmail in the shared account", async () => { stubBackend(({ path }) => (path === SESSION ? shared(true) : undefined)); openApp("/settings"); await screen.findByText("Display"); expect(screen.queryByText("Account security")).not.toBeInTheDocument(); expect(screen.queryByRole("heading", { name: "Gmail" })).not.toBeInTheDocument(); });
});
