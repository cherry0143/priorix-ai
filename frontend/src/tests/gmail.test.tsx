import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { dashboard, emails, gmailOff, openApp, stubBackend } from "./harness";

const user = userEvent.setup(), GMAIL = "/api/v1/gmail";
const connected = { ...gmailOff, address: "asha@example.com", last_synced_at: "2026-12-20T06:00:00Z" };
const withGmail = (status: object) => stubBackend(({ path }) => (path === GMAIL ? { body: status } : path.startsWith(`${GMAIL}/`) ? { body: path.endsWith("/disconnect") ? gmailOff : { ...connected, syncing: true, done: 32, total: 90 } } : undefined));

describe("Gmail in settings", () => {
  it("offers to connect the address the user signed in with", async () => {
    withGmail(gmailOff); openApp("/settings");
    expect(await screen.findByRole("button", { name: "Connect Gmail" })).toBeEnabled(); expect(screen.getByText(/The last 30 days are imported first/)).toHaveTextContent("asha@example.com");
  });
  it("explains the demo account and a server without Google setup", async () => {
    withGmail({ ...gmailOff, available: false }); openApp("/settings");
    expect(await screen.findByText(/shared account keeps its fictional emails/)).toBeInTheDocument(); expect(screen.queryByRole("button", { name: "Connect Gmail" })).not.toBeInTheDocument();
  });
  it("explains a server without Google setup", async () => { withGmail({ ...gmailOff, configured: false }); openApp("/settings"); expect(await screen.findByText(/not set up on this server/)).toBeInTheDocument(); });
  it("shows progress after a manual sync", async () => {
    const calls = withGmail(connected); openApp("/settings"); await user.click(await screen.findByRole("button", { name: "Sync now" }));
    expect(await screen.findByText("Importing: 32 of 90 emails")).toBeInTheDocument(); expect(calls.some((c) => c.path === `${GMAIL}/sync` && c.method === "POST")).toBe(true);
  });
  it("deletes imported mail only when asked", async () => {
    const calls = withGmail(connected), sent = () => calls.find((c) => c.path === `${GMAIL}/disconnect`)?.body;
    openApp("/settings"); await user.click(await screen.findByRole("button", { name: "Disconnect" })); const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByRole("switch")).not.toBeChecked(); await user.click(within(dialog).getByRole("switch")); await user.click(within(dialog).getByRole("button", { name: "Disconnect and delete" }));
    await waitFor(() => expect(sent()).toEqual({ delete_emails: true })); expect(await screen.findByRole("button", { name: "Connect Gmail" })).toBeInTheDocument();
  });
  it("shows why Google's answer was not accepted, without trusting the address", async () => {
    withGmail(gmailOff); const router = openApp("/settings?gmail_error=wrong_account");
    expect(await screen.findByRole("alert")).toHaveTextContent("different Google account"); await user.click(screen.getByRole("button", { name: "Dismiss" })); await waitFor(() => expect(router.state.location.search).toBe(""));
    await router.navigate("/settings?gmail_error=Send+your+password"); expect(await screen.findByRole("alert")).toHaveTextContent("Gmail could not be connected. Try again.");
  });
  it("asks to connect again when Google ended the connection", async () => { withGmail({ ...connected, needs_reconnect: true, last_error: "Google ended this connection. Connect Gmail again." }); openApp("/settings"); expect(await screen.findByRole("button", { name: "Connect again" })).toBeInTheDocument(); expect(screen.getByRole("alert")).toHaveTextContent("Google ended this connection"); });
});

describe("Gmail elsewhere", () => {
  it("asks for the next part until the import is done, on servers that stop between requests", async () => {
    let step = 0; const fresh = { ...connected, on_demand: true, last_synced_at: null };
    const calls = stubBackend(({ path }) => (path === GMAIL ? { body: fresh } : path === `${GMAIL}/sync` ? { body: (step += 1) < 3 ? { ...fresh, syncing: true, done: 32, total: 90 } : { ...fresh, last_synced_at: new Date().toISOString() } } : undefined));
    openApp("/settings"); const asked = () => calls.filter((c) => c.path === `${GMAIL}/sync`).length;
    await waitFor(() => expect(asked()).toBe(3)); expect(await screen.findByText(/Last checked/)).toBeInTheDocument(); await new Promise((done) => setTimeout(done, 100)); expect(asked()).toBe(3);
  });
  it("does not keep asking after a failure", async () => {
    const calls = stubBackend(({ path }) => (path === GMAIL ? { body: { ...connected, on_demand: true, last_synced_at: null } } : path === `${GMAIL}/sync` ? { status: 500, body: { error: { code: "internal", message: "x" } } } : undefined));
    openApp("/settings"); await waitFor(() => expect(calls.filter((c) => c.path === `${GMAIL}/sync`)).toHaveLength(1)); await new Promise((done) => setTimeout(done, 150)); expect(calls.filter((c) => c.path === `${GMAIL}/sync`)).toHaveLength(1);
  });
  it("is offered on empty screens only until it is connected", async () => {
    const empty = { ...dashboard, total_emails: 0, by_priority: [], top_priority_emails: [] };
    stubBackend(({ path }) => (path.endsWith("/dashboard") ? { body: empty } : undefined)); openApp("/"); expect(await screen.findByRole("button", { name: "Connect Gmail" })).toBeInTheDocument();
  });
  it("reloads the inbox when an import adds mail", async () => {
    let status: object = connected; const calls = stubBackend(({ path }) => (path === GMAIL ? { body: status } : path === `${GMAIL}/sync` ? { body: { ...connected, last_synced_at: "2026-12-20T06:05:00Z" } } : undefined));
    const router = openApp("/inbox"); await screen.findAllByText(emails.items[0]!.subject); const before = calls.filter((c) => c.path === "/api/v1/emails").length;
    await router.navigate("/settings"); status = { ...connected, last_synced_at: "2026-12-20T06:05:00Z" }; await user.click(await screen.findByRole("button", { name: "Sync now" }));
    await router.navigate("/inbox"); await waitFor(() => expect(calls.filter((c) => c.path === "/api/v1/emails").length).toBeGreaterThan(before));
  });
});
